import httpx
import pytest

from repo_pulse.github import GitHubError, fetch_commits, fetch_repo, make_client


def client_returning(status: int, body: dict) -> httpx.Client:
    return make_client(httpx.MockTransport(lambda request: httpx.Response(status, json=body)))


def test_returns_the_json():
    with client_returning(200, {"full_name": "a/b"}) as client:
        assert fetch_repo(client, "a", "b") == {"full_name": "a/b"}


@pytest.mark.parametrize(
    ("status", "message"), [(404, "not found"), (403, "rate limit"), (500, "500")]
)
def test_errors_are_readable(status, message):
    with client_returning(status, {}) as client, pytest.raises(GitHubError, match=message):
        fetch_repo(client, "a", "b")


def test_network_failure_is_readable():
    def fail(request):
        raise httpx.ConnectError("offline")

    client = make_client(httpx.MockTransport(fail))
    with client, pytest.raises(GitHubError, match="Could not reach GitHub"):
        fetch_repo(client, "a", "b")


def test_follows_pages_and_reports_leftovers():
    def pages(request):
        page = int(request.url.params.get("page", 1))
        headers = {}
        if page < 3:
            headers["Link"] = (
                f'<https://api.github.com/repos/a/b/commits?page={page + 1}>; rel="next"'
            )
        return httpx.Response(200, json=[{"sha": f"{page}-{n}"} for n in range(2)], headers=headers)

    with make_client(httpx.MockTransport(pages)) as client:
        everything, more = fetch_commits(client, "a/b", "2026-01-01T00:00:00Z")
        assert (len(everything), more) == (6, False)
        some, more = fetch_commits(client, "a/b", "2026-01-01T00:00:00Z", limit=3)
        assert (len(some), more) == (3, True)


def test_empty_repo_has_no_commits():
    with client_returning(409, {"message": "Git Repository is empty."}) as client:
        assert fetch_commits(client, "a/b", "2026-01-01T00:00:00Z") == ([], False)
