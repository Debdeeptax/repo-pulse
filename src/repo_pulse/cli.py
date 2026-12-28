"""Command line: repo-pulse info | report | cost"""

import argparse
import sys
from datetime import UTC, datetime

from repo_pulse import cost, db, github
from repo_pulse.core import parse_slug, summarize_repo
from repo_pulse.report import STALE_DAYS, Report, build_report

BAR_WIDTH = 30


def clean(text: str) -> str:
    """Remove control characters, because issue titles can be written by anyone."""
    return "".join(char for char in text if char.isprintable())


def show_info(slug: str) -> None:
    owner, name = parse_slug(slug)
    with github.make_client() as client:
        info = summarize_repo(github.fetch_repo(client, owner, name))
    print(info.full_name)
    print(f"  Language:             {info.language}")
    print(f"  Stars:                {info.stars:,}")
    print(f"  Open issues and PRs:  {info.open_issues:,}")


def sync(connection, slug: str, now: datetime) -> str:
    """Download a repo's history into the database and return its full name."""
    owner, name = parse_slug(slug)
    first_month = now.year * 12 + now.month - 1 - 11
    since = f"{first_month // 12}-{first_month % 12 + 1:02}-01T00:00:00Z"
    with github.make_client() as client:
        repo = github.fetch_repo(client, owner, name)
        commits, more_commits = github.fetch_commits(client, repo["full_name"], since)
        issues, more_issues = github.fetch_open_issues(client, repo["full_name"])
    db.save_snapshot(connection, repo, commits, issues, now, more_commits, more_issues)
    return repo["full_name"]


def show_report(slug: str, db_path: str, offline: bool) -> None:
    now = datetime.now(UTC)
    full_name = "/".join(parse_slug(slug))
    connection = db.connect(db_path)
    try:
        if not offline:
            full_name = sync(connection, slug, now)
        repo = db.find_repo(connection, full_name)
        if repo is None:
            raise ValueError(f"No saved data for {full_name}. Run it once without --offline.")
        print_report(build_report(connection, repo, now))
    finally:
        connection.close()


def print_report(report: Report) -> None:
    print(f"{report.full_name}: {report.status}")
    days = report.days_since_commit
    print(f"  Last human commit: {'over 11 months ago' if days is None else f'{days} days ago'}")
    print(f"  Data from: {report.synced_at}")

    print("\nCommits per month (with 3-month average)")
    busiest = max(row["commits"] for row in report.months) or 1
    for row in report.months:
        bar = "#" * round(row["commits"] / busiest * BAR_WIDTH)
        print(f"  {row['month']}  {row['commits']:>5}  {row['average']:>7.1f}  {bar}")

    print("\nTop contributors (bots excluded)")
    for row in report.contributors:
        print(f"  {clean(row['name']):<25} {row['commits']:>5}  {row['share']:>4.0%}")
    if not report.contributors:
        print("  none")

    print(f"\nOpen work (stale = no activity for {STALE_DAYS} days)")
    print(f"  Issues:         {report.issues.total:>5}  ({report.issues.stale} stale)")
    print(
        f"  Pull requests:  {report.pull_requests.total:>5}  ({report.pull_requests.stale} stale)"
    )
    for row in report.oldest:
        print(f"  #{row['number']} quiet for {row['days']} days: {clean(row['title'])[:60]}")

    if report.warnings:
        print("\nWatch out")
        for warning in report.warnings:
            print(f"  - {clean(warning)}")


def show_cost(slug: str) -> None:
    owner, name = parse_slug(slug)
    with github.make_client() as client:
        archive = github.download_source(client, f"{owner}/{name}")
    size = cost.measure(cost.read_text_files(archive), cost.tiktoken_counter())

    print(f"{owner}/{name}: {size.files:,} text files, {size.chars:,} characters")
    print("\nLargest file types")
    for suffix, tokens in size.by_type:
        print(f"  {clean(suffix):<10} {tokens:>10,} tokens")

    print("\nCost to read the whole repo once")
    print(f"  {'Model':<20} {'Tokens (est.)':>14} {'Cost':>9}  Fits in one request?")
    for model in cost.MODELS:
        result = cost.estimate(model, size)
        fits = "yes" if result.fits else "no, must be split"
        print(f"  {result.model:<20} {result.tokens:>14,} {f'${result.dollars:.2f}':>9}  {fits}")
    print(f"\n  Input only: the model's answer costs extra. Prices checked {cost.PRICES_CHECKED}.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repo-pulse", description="Check a GitHub repo's health.")
    commands = parser.add_subparsers(dest="command", required=True)

    info = commands.add_parser("info", help="show basic facts")
    report = commands.add_parser("report", help="show the health report")
    price = commands.add_parser("cost", help="estimate the cost of sending the repo to an AI model")
    for command in (info, report, price):
        command.add_argument("repo", help="for example: pallets/flask")

    report.add_argument(
        "--db", default="repo-pulse.db", help="database file (default: %(default)s)"
    )
    report.add_argument("--offline", action="store_true", help="use saved data only")
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # old Windows consoles cannot print emoji
    args = build_parser().parse_args(argv)
    try:
        if args.command == "info":
            show_info(args.repo)
        elif args.command == "report":
            show_report(args.repo, args.db, args.offline)
        else:
            show_cost(args.repo)
    except (ValueError, github.GitHubError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
