import io
import tarfile

import pytest

from repo_pulse.cost import MODELS, Model, RepoSize, estimate, measure, read_text_files


def make_archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path, content in files.items():
            member = tarfile.TarInfo(f"a-b-123/{path}")
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def test_keeps_only_useful_text():
    archive = make_archive(
        {
            "src/app.py": b"print(1)",
            "logo.png": b"\x89PNG\0\0",
            "latin.txt": b"caf\xe9",
            "uv.lock": b"locked",
            "node_modules/x/index.js": b"x",
            "big.csv": b"1" * 1_000_001,
        }
    )
    assert read_text_files(archive) == [("src/app.py", "print(1)")]


def test_measure_groups_by_file_type():
    size = measure(
        [("a.py", "one two"), ("b.py", "three"), ("LICENSE", "x")], lambda t: len(t.split())
    )
    assert size == RepoSize(files=3, chars=13, tokens=4, by_type=[(".py", 3), ("(none)", 1)])


@pytest.mark.parametrize(
    ("tokens", "dollars", "fits"),
    [(100, 0.0002, True), (101, 0.000404, True), (1000, 0.004, True), (1001, 0.002002, False)],
)
def test_long_requests_cost_more(tokens, dollars, fits):
    model = Model("m", max_input=1000, price=2.0, long_after=100, long_price=4.0)
    result = estimate(model, RepoSize(1, 0, tokens, []))
    assert (result.dollars, result.fits) == (pytest.approx(dollars), fits)


def test_uses_characters_when_tokenizer_is_not_public():
    claude = next(model for model in MODELS if model.name.startswith("Claude"))
    assert estimate(claude, RepoSize(1, 2_500_000, 1, [])).tokens == 1_000_000
