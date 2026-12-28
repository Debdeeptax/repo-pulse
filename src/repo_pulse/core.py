"""The core logic of repo-pulse."""

from dataclasses import dataclass


@dataclass
class RepoInfo:
    full_name: str
    language: str
    stars: int
    open_issues: int


def parse_slug(text: str) -> tuple[str, str]:
    """Split "owner/name" into ("owner", "name")."""
    parts = text.strip().split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("Use the format owner/name, for example pallets/flask")
    return parts[0], parts[1]


def summarize_repo(data: dict) -> RepoInfo:
    """Pick the fields we need out of GitHub's JSON."""
    return RepoInfo(
        full_name=data["full_name"],
        language=data["language"] or "Unknown",  # GitHub sends None for an empty repo
        stars=data["stargazers_count"],
        open_issues=data["open_issues_count"],
    )
