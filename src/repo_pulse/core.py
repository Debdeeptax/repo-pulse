"""The core logic of repo-pulse."""

from dataclasses import dataclass


@dataclass
class RepoInfo:
    full_name: str
    language: str
    stars: int
    open_issues: int


def parse_slug(text: str) -> tuple[str, str]:
    """Split "owner/name" into ("owner", "name").

    TODO(you):
    1. Remove spaces from both ends of the text.
    2. Split it on "/".
    3. If there are not exactly two non-empty parts, raise ValueError with a helpful message.
    4. Return the two parts.
    """
    raise NotImplementedError("Day 1: write parse_slug in src/repo_pulse/core.py")


def summarize_repo(data: dict) -> RepoInfo:
    """Pick the fields we need out of GitHub's JSON.

    TODO(you):
    Use the keys "full_name", "language", "stargazers_count" and "open_issues_count".
    GitHub sends None as the language of an empty repo. Use "Unknown" in that case.
    """
    raise NotImplementedError("Day 1: write summarize_repo in src/repo_pulse/core.py")
