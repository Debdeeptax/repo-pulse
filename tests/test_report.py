from datetime import UTC, datetime

import pytest

from repo_pulse.db import connect, find_repo, save_snapshot
from repo_pulse.report import build_report, get_status

NOW = datetime(2026, 12, 28, 12, tzinfo=UTC)
REPO = {"full_name": "a/b", "archived": False}


def commit(sha, login, date):
    author = {"login": login, "type": "Bot" if login == "robot" else "User"} if login else None
    return {
        "sha": sha,
        "author": author,
        "commit": {"author": {"name": "No Account"}, "committer": {"date": date}},
    }


def issue(number, updated_at, is_pr=False):
    data = {"number": number, "title": f"Issue {number}", "updated_at": updated_at}
    return {**data, "pull_request": {}} if is_pr else data


@pytest.fixture
def db():
    connection = connect(":memory:")
    yield connection
    connection.close()


def report_for(db, commits=(), issues=()):
    save_snapshot(db, REPO, list(commits), list(issues), NOW)
    return build_report(db, find_repo(db, "a/b"), NOW)


def test_months_include_gaps_and_average(db):
    report = report_for(
        db,
        [
            commit("1", "ann", "2026-12-01T00:00:00Z"),
            commit("2", "ann", "2026-10-31T23:59:59Z"),
            commit("3", "ann", "2026-10-02T00:00:00Z"),
        ],
    )
    months = {row["month"]: (row["commits"], row["average"]) for row in report.months}
    assert len(months) == 12
    assert next(iter(months)) == "2026-01"
    assert months["2026-11"][0] == 0
    assert months["2026-12"] == (1, 1.0)  # (2 + 0 + 1) / 3


def test_incomplete_months_are_hidden(db):
    commits = [
        commit("1", "ann", "2026-12-01T00:00:00Z"),
        commit("2", "ann", "2026-10-20T00:00:00Z"),
    ]
    save_snapshot(db, REPO, commits, [], NOW, commits_truncated=True)
    report = build_report(db, find_repo(db, "a/b"), NOW)
    assert [row["month"] for row in report.months] == ["2026-11", "2026-12"]


def test_truncated_inside_current_month_still_shows_it(db):
    save_snapshot(
        db, REPO, [commit("1", "ann", "2026-12-20T00:00:00Z")], [], NOW, commits_truncated=True
    )
    report = build_report(db, find_repo(db, "a/b"), NOW)
    assert [row["month"] for row in report.months] == ["2026-12"]


def test_contributor_share_ignores_bots(db):
    report = report_for(
        db,
        [
            commit("1", "ann", "2026-12-01T00:00:00Z"),
            commit("2", "ann", "2026-12-02T00:00:00Z"),
            commit("3", None, "2026-12-03T00:00:00Z"),
            commit("4", "robot", "2026-12-27T00:00:00Z"),
        ],
    )
    shares = [(row["name"], round(row["share"], 2)) for row in report.contributors]
    assert shares == [("ann", 0.67), ("No Account", 0.33)]
    assert report.days_since_commit == 25
    assert any("ann" in warning for warning in report.warnings)


def test_open_work_separates_issues_from_pull_requests(db):
    report = report_for(
        db,
        issues=[
            issue(1, "2025-01-01T00:00:00Z"),
            issue(2, "2026-12-20T00:00:00Z"),
            issue(3, "2026-01-01T00:00:00Z", is_pr=True),
        ],
    )
    assert (report.issues.total, report.issues.stale) == (2, 1)
    assert (report.pull_requests.total, report.pull_requests.stale) == (1, 1)
    assert [row["number"] for row in report.oldest] == [1, 2]


def test_syncing_again_replaces_old_data(db):
    report_for(db, [commit("1", "ann", "2026-12-01T00:00:00Z")], [issue(1, "2026-12-01T00:00:00Z")])
    report = report_for(db, [commit("2", "bob", "2026-12-02T00:00:00Z")])
    assert [row["name"] for row in report.contributors] == ["bob"]
    assert report.issues.total == 0


def test_repo_name_ignores_case(db):
    report_for(db)
    assert find_repo(db, "A/B")["full_name"] == "a/b"


@pytest.mark.parametrize(
    ("archived", "days", "status"),
    [
        (False, 30, "ACTIVE"),
        (False, 31, "SLOWING"),
        (False, 181, "QUIET"),
        (False, None, "QUIET"),
        (True, 1, "ARCHIVED"),
    ],
)
def test_status(archived, days, status):
    assert get_status(archived, days) == status
