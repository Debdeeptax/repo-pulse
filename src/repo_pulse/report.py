"""Turns stored history into a health report, using SQL."""

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime

STALE_DAYS = 90
ACTIVE_DAYS = 30
SLOWING_DAYS = 180

# Builds the list of months first, so months with no commits show as 0.
# AVG() OVER is a window function: it averages each month with the two before it.
MONTHLY_SQL = """
WITH RECURSIVE months(month) AS (
    SELECT :first_month
    UNION ALL
    SELECT date(month, '+1 month') FROM months
    WHERE month < date(:now, 'start of month')
),
counts AS (
    SELECT strftime('%Y-%m', m.month) AS month, COUNT(c.sha) AS commits
    FROM months m
    LEFT JOIN commits c
        ON c.repo_id = :repo_id AND date(c.committed_at, 'start of month') = m.month
    GROUP BY m.month
)
SELECT month, commits,
       AVG(commits) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS average
FROM counts
ORDER BY month
"""

# If the download stopped early, the oldest month is incomplete and earlier ones are missing.
# Start at the first complete month instead of showing false zeros.
FIRST_MONTH_SQL = """
SELECT CASE WHEN :truncated
    THEN MIN(date(MIN(committed_at), 'start of month', '+1 month'), date(:now, 'start of month'))
    ELSE date(:now, 'start of month', '-11 months')
END AS month
FROM commits
WHERE repo_id = :repo_id
"""

# SUM(COUNT(*)) OVER () is the total of all groups, which gives each person's share.
CONTRIBUTORS_SQL = """
SELECT a.name, COUNT(*) AS commits, 1.0 * COUNT(*) / SUM(COUNT(*)) OVER () AS share
FROM commits c
JOIN authors a ON a.id = c.author_id
WHERE c.repo_id = :repo_id AND a.is_bot = 0
GROUP BY a.id
ORDER BY commits DESC, a.name
LIMIT 5
"""

OPEN_SQL = """
SELECT is_pr, COUNT(*) AS total,
       SUM(julianday(:now) - julianday(updated_at) > :stale_days) AS stale
FROM open_issues
WHERE repo_id = :repo_id
GROUP BY is_pr
"""

LAST_COMMIT_SQL = """
SELECT CAST(julianday(:now) - julianday(MAX(c.committed_at)) AS INTEGER) AS days
FROM commits c
JOIN authors a ON a.id = c.author_id
WHERE c.repo_id = :repo_id AND a.is_bot = 0
"""

OLDEST_SQL = """
SELECT number, title, CAST(julianday(:now) - julianday(updated_at) AS INTEGER) AS days
FROM open_issues
WHERE repo_id = :repo_id AND is_pr = 0
ORDER BY updated_at
LIMIT 3
"""


@dataclass
class OpenCount:
    total: int = 0
    stale: int = 0


@dataclass
class Report:
    full_name: str
    synced_at: str
    status: str
    days_since_commit: int | None
    months: list[sqlite3.Row]
    contributors: list[sqlite3.Row]
    issues: OpenCount
    pull_requests: OpenCount
    oldest: list[sqlite3.Row]
    warnings: list[str]


def get_status(archived: bool, days_since_commit: int | None) -> str:
    if archived:
        return "ARCHIVED"
    if days_since_commit is None or days_since_commit > SLOWING_DAYS:
        return "QUIET"
    return "ACTIVE" if days_since_commit <= ACTIVE_DAYS else "SLOWING"


def build_report(db: sqlite3.Connection, repo: sqlite3.Row, now: datetime) -> Report:
    values = {
        "repo_id": repo["id"],
        "now": now.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"),
        "stale_days": STALE_DAYS,
        "truncated": repo["commits_truncated"],
    }
    values["first_month"] = db.execute(FIRST_MONTH_SQL, values).fetchone()["month"]
    contributors = db.execute(CONTRIBUTORS_SQL, values).fetchall()
    counts = {
        row["is_pr"]: OpenCount(row["total"], row["stale"]) for row in db.execute(OPEN_SQL, values)
    }
    issues = counts.get(0, OpenCount())
    days = db.execute(LAST_COMMIT_SQL, values).fetchone()["days"]

    warnings = []
    if contributors and contributors[0]["share"] > 0.5:
        top = contributors[0]
        warnings.append(f"{top['name']} made {top['share']:.0%} of the commits counted.")
    if issues.stale * 2 > issues.total:
        warnings.append(f"Most open issues have had no activity for {STALE_DAYS} days.")
    if repo["commits_truncated"]:
        warnings.append(
            "Very active repo: only the newest commits were counted, so older months are hidden."
        )
    if repo["issues_truncated"]:
        warnings.append("Too many open issues: only the least recently updated were counted.")

    return Report(
        full_name=repo["full_name"],
        synced_at=repo["synced_at"],
        status=get_status(bool(repo["archived"]), days),
        days_since_commit=days,
        months=db.execute(MONTHLY_SQL, values).fetchall(),
        contributors=contributors,
        issues=issues,
        pull_requests=counts.get(1, OpenCount()),
        oldest=db.execute(OLDEST_SQL, values).fetchall(),
        warnings=warnings,
    )
