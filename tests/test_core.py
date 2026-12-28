import pytest

from repo_pulse.core import RepoInfo, parse_slug, summarize_repo


@pytest.mark.skip(reason="Day 1: delete this line after writing parse_slug")
def test_parse_slug():
    assert parse_slug(" pallets/flask ") == ("pallets", "flask")


@pytest.mark.skip(reason="Day 1: delete this line after writing parse_slug")
@pytest.mark.parametrize("bad", ["", "flask", "pallets/", "/flask", "a/b/c"])
def test_parse_slug_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        parse_slug(bad)


@pytest.mark.skip(reason="Day 1: delete this line after writing summarize_repo")
@pytest.mark.parametrize(("language", "expected"), [("Python", "Python"), (None, "Unknown")])
def test_summarize_repo(language, expected):
    data = {
        "full_name": "a/b",
        "language": language,
        "stargazers_count": 7,
        "open_issues_count": 2,
    }
    assert summarize_repo(data) == RepoInfo("a/b", expected, 7, 2)
