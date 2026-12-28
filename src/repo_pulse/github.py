"""Talks to the GitHub REST API."""

import os
from collections.abc import Iterator

import httpx

API_URL = "https://api.github.com"
PAGE_SIZE = 100
MAX_DOWNLOAD_BYTES = 100_000_000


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
    # Renamed repos answer with a redirect, so follow it.
    return httpx.Client(
        base_url=API_URL, headers=headers, timeout=30, transport=transport, follow_redirects=True
    )


def _check(response: httpx.Response, what: str) -> None:
    if response.status_code == 404:
        raise GitHubError(f"Repo not found: {what}")
    if response.status_code == 401:
        raise GitHubError("GitHub rejected your GITHUB_TOKEN.")
    if response.status_code in (403, 429):
        raise GitHubError(
            "GitHub refused the request, probably because of its rate limit. "
            "Set GITHUB_TOKEN or try again later."
        )
    if response.is_error:
        raise GitHubError(f"GitHub returned an error: {response.status_code}")


def _get(client: httpx.Client, url: str, what: str, params: dict | None = None) -> httpx.Response:
    try:
        response = client.get(url, params=params)
    except httpx.HTTPError as error:
        raise GitHubError(f"Could not reach GitHub: {error}") from error
    if response.status_code != 409:  # 409 means the repo is empty; callers handle it
        _check(response, what)
    return response


def fetch_repo(client: httpx.Client, owner: str, name: str) -> dict:
    """Return GitHub's raw JSON for one repo."""
    return _get(client, f"/repos/{owner}/{name}", f"{owner}/{name}").json()


def _pages(client: httpx.Client, url: str, what: str, params: dict) -> Iterator[list[dict]]:
    """Yield pages, following the "next" link GitHub sends in the Link header."""
    next_url: str | None = url
    next_params: dict | None = params
    while next_url:
        response = _get(client, next_url, what, next_params)
        if response.status_code == 409:
            return
        yield response.json()
        next_url = response.links.get("next", {}).get("url")
        next_params = None  # the next link already contains them


def _collect(
    client: httpx.Client, url: str, what: str, params: dict, limit: int
) -> tuple[list[dict], bool]:
    """Return up to `limit` items, and whether more were left behind."""
    items: list[dict] = []
    for page in _pages(client, url, what, {**params, "per_page": PAGE_SIZE}):
        items.extend(page)
        if len(items) > limit:
            return items[:limit], True
    return items, False


def fetch_commits(
    client: httpx.Client, full_name: str, since: str, limit: int = 3000
) -> tuple[list[dict], bool]:
    """Commits on the default branch since a date, newest first."""
    return _collect(client, f"/repos/{full_name}/commits", full_name, {"since": since}, limit)


def fetch_open_issues(
    client: httpx.Client, full_name: str, limit: int = 3000
) -> tuple[list[dict], bool]:
    """Open issues and pull requests, least recently updated first."""
    params = {"state": "open", "sort": "updated", "direction": "asc"}
    return _collect(client, f"/repos/{full_name}/issues", full_name, params, limit)


def download_source(client: httpx.Client, full_name: str) -> bytes:
    """Download the default branch as a .tar.gz, held in memory."""
    data = bytearray()
    try:
        with client.stream("GET", f"/repos/{full_name}/tarball") as response:
            _check(response, full_name)
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_DOWNLOAD_BYTES:
                    raise GitHubError("This repo is too large to download (over 100 MB).")
    except httpx.HTTPError as error:
        raise GitHubError(f"Could not reach GitHub: {error}") from error
    return bytes(data)
