import httpx
import pytest

from repo_pulse.github import GitHubError, fetch_repo, make_client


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
