import pytest

from repo_pulse.core import RepoInfo, parse_slug, summarize_repo


def test_parse_slug():
    assert parse_slug(" pallets/flask ") == ("pallets", "flask")


@pytest.mark.parametrize("bad", ["", "flask", "pallets/", "/flask", "a/b/c"])
def test_parse_slug_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_slug(bad)


@pytest.mark.parametrize(("language", "expected"), [("Python", "Python"), (None, "Unknown")])
def test_summarize_repo(language, expected):
    data = {
        "full_name": "a/b",
        "language": language,
        "stargazers_count": 7,
        "open_issues_count": 2,
    }
    assert summarize_repo(data) == RepoInfo("a/b", expected, 7, 2)
