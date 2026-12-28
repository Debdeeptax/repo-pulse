"""Talks to the GitHub REST API."""

import os

import httpx

API_URL = "https://api.github.com"


class GitHubError(Exception):
    """A GitHub request failed, with a message that is safe to show the user."""


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "repo-pulse",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(base_url=API_URL, headers=headers, timeout=20, transport=transport)


def fetch_repo(client: httpx.Client, owner: str, name: str) -> dict:
    """Return GitHub's raw JSON for one repo."""
    try:
        response = client.get(f"/repos/{owner}/{name}")
    except httpx.HTTPError as error:
        raise GitHubError(f"Could not reach GitHub: {error}") from error

    if response.status_code == 404:
        raise GitHubError(f"Repo not found: {owner}/{name}")
    if response.status_code in (403, 429):
        raise GitHubError("GitHub refused the request, probably because of its rate limit.")
    if response.is_error:
        raise GitHubError(f"GitHub returned an error: {response.status_code}")
    return response.json()
