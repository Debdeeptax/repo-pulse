import httpx
import pytest

from repo_pulse import github
from repo_pulse.cli import clean, main


@pytest.fixture
def fake_github(monkeypatch):
    def reply(request):
        if request.url.path == "/repos/a/b":
            body = {
                "full_name": "a/b",
                "archived": False,
                "language": None,
                "stargazers_count": 1500,
                "open_issues_count": 0,
            }
            return httpx.Response(200, json=body)
        if request.url.path in ("/repos/a/b/commits", "/repos/a/b/issues"):
            return httpx.Response(200, json=[])
        return httpx.Response(404, json={})

    real = github.make_client
    monkeypatch.setattr(github, "make_client", lambda: real(httpx.MockTransport(reply)))


def test_info(fake_github, capsys):
    assert main(["info", "a/b"]) == 0
    output = capsys.readouterr().out
    assert "Unknown" in output
    assert "1,500" in output


def test_report_then_offline(fake_github, capsys, tmp_path):
    path = str(tmp_path / "test.db")
    assert main(["report", "a/b", "--db", path, "--offline"]) == 1
    assert "without --offline" in capsys.readouterr().err
    assert main(["report", "a/b", "--db", path]) == 0
    assert main(["report", "A/B", "--db", path, "--offline"]) == 0
    assert "a/b: QUIET" in capsys.readouterr().out


@pytest.mark.parametrize("slug", ["flask", "x/missing"])
def test_errors_exit_with_1(fake_github, capsys, slug):
    assert main(["info", slug]) == 1
    assert capsys.readouterr().err.startswith("Error:")


def test_clean_removes_terminal_codes():
    assert clean("bad\x1b[31m title\n") == "bad[31m title"
