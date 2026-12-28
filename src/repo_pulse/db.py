"""Stores repo history in SQLite."""

import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS repos (
    id                INTEGER PRIMARY KEY,
    full_name         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    archived          INTEGER NOT NULL,
    synced_at         TEXT NOT NULL,
    commits_truncated INTEGER NOT NULL,
    issues_truncated  INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS authors (
    id     INTEGER PRIMARY KEY,
    name   TEXT NOT NULL UNIQUE,
    is_bot INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS commits (
    repo_id      INTEGER NOT NULL REFERENCES repos(id),
    sha          TEXT NOT NULL,
    author_id    INTEGER NOT NULL REFERENCES authors(id),
    committed_at TEXT NOT NULL,
    PRIMARY KEY (repo_id, sha)
);
CREATE TABLE IF NOT EXISTS open_issues (
    repo_id    INTEGER NOT NULL REFERENCES repos(id),
    number     INTEGER NOT NULL,
    title      TEXT NOT NULL,
    is_pr      INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (repo_id, number)
);
"""


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def _author(commit: dict) -> tuple[str, bool]:
    # "author" is None when the commit's email has no GitHub account.
    account = commit.get("author") or {}
    name = account.get("login") or commit["commit"]["author"]["name"] or "unknown"
    return name, account.get("type") == "Bot" or name.endswith("[bot]")


def save_snapshot(
    db: sqlite3.Connection,
    repo: dict,
    commits: list[dict],
    issues: list[dict],
    now: datetime,
    commits_truncated: bool = False,
    issues_truncated: bool = False,
) -> None:
    """Replace everything stored for one repo. All or nothing."""
    with db:  # one transaction: a crash leaves the old data in place
        db.execute(
            """
            INSERT INTO repos
                (full_name, archived, synced_at, commits_truncated, issues_truncated)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(full_name) DO UPDATE SET
                archived = excluded.archived,
                synced_at = excluded.synced_at,
                commits_truncated = excluded.commits_truncated,
                issues_truncated = excluded.issues_truncated
            """,
            (
                repo["full_name"],
                repo["archived"],
                now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                commits_truncated,
                issues_truncated,
            ),
        )
        repo_id = find_repo(db, repo["full_name"])["id"]
        db.execute("DELETE FROM commits WHERE repo_id = ?", (repo_id,))
        db.execute("DELETE FROM open_issues WHERE repo_id = ?", (repo_id,))

        authors = {_author(commit) for commit in commits}
        db.executemany("INSERT OR IGNORE INTO authors (name, is_bot) VALUES (?, ?)", authors)
        db.executemany(
            """
            INSERT OR IGNORE INTO commits (repo_id, sha, author_id, committed_at)
            SELECT ?, ?, id, ? FROM authors WHERE name = ?
            """,
            [(repo_id, c["sha"], c["commit"]["committer"]["date"], _author(c)[0]) for c in commits],
        )
        db.executemany(
            "INSERT OR IGNORE INTO open_issues VALUES (?, ?, ?, ?, ?)",
            [
                (repo_id, i["number"], i["title"], "pull_request" in i, i["updated_at"])
                for i in issues
            ],
        )


def find_repo(db: sqlite3.Connection, full_name: str) -> sqlite3.Row | None:
    return db.execute("SELECT * FROM repos WHERE full_name = ?", (full_name,)).fetchone()
