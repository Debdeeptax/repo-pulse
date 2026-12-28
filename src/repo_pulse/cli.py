"""Command line: repo-pulse owner/name"""

import argparse
import sys

from repo_pulse.core import parse_slug, summarize_repo
from repo_pulse.github import GitHubError, fetch_repo, make_client


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="repo-pulse", description="Check a GitHub repo.")
    parser.add_argument("repo", help="for example: pallets/flask")
    args = parser.parse_args(argv)

    try:
        owner, name = parse_slug(args.repo)
        with make_client() as client:
            info = summarize_repo(fetch_repo(client, owner, name))
    except (ValueError, GitHubError, NotImplementedError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(info.full_name)
    print(f"  Language:             {info.language}")
    print(f"  Stars:                {info.stars}")
    print(f"  Open issues and PRs:  {info.open_issues}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
