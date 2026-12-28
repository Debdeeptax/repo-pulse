"""Estimates what it costs to send a whole repo to an AI model."""

import io
import tarfile
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath

PRICES_CHECKED = "2026-12-28"
MAX_FILE_BYTES = 1_000_000
SKIP_FOLDERS = {"node_modules", "vendor", "dist", "build", ".git"}
SKIP_FILES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.lock",
    "poetry.lock",
    "Cargo.lock",
    "go.sum",
}


@dataclass(frozen=True)
class Model:
    name: str
    max_input: int  # tokens in one request
    price: float  # US dollars per million input tokens
    chars_per_token: float | None = None  # None: use the tiktoken count
    long_after: int | None = None  # requests above this size cost long_price
    long_price: float | None = None


# Standard paid input prices, from each company's own pricing page on PRICES_CHECKED.
MODELS = [
    # 1M tokens is about 2.5M characters on Claude's current tokenizer.
    Model("Claude Sonnet 5.6", 1_000_000, 2.00, chars_per_token=2.5),
    Model("GPT-6.2 Sol", 922_000, 2.00, long_after=272_000, long_price=4.00),
    # Google says one token is about 4 characters.
    Model("Gemini Helium", 1_048_576, 1.50, chars_per_token=4),
]


@dataclass
class RepoSize:
    files: int
    chars: int
    tokens: int
    by_type: list[tuple[str, int]]  # file type and its tokens, largest first


@dataclass
class Estimate:
    model: str
    tokens: int
    dollars: float
    fits: bool


def read_text_files(archive: bytes) -> list[tuple[str, str]]:
    """Return (path, text) for each useful text file. Nothing is written to disk."""
    files = []
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            path = PurePosixPath(*PurePosixPath(member.name).parts[1:])  # drop the top folder
            if not member.isfile() or member.size > MAX_FILE_BYTES:
                continue
            if path.name in SKIP_FILES or SKIP_FOLDERS.intersection(path.parts):
                continue
            raw = tar.extractfile(member).read()
            if b"\0" in raw:
                continue
            try:
                files.append((str(path), raw.decode("utf-8")))
            except UnicodeDecodeError:
                continue
    return files


def tiktoken_counter() -> Callable[[str], int]:
    import tiktoken  # slow to import, so only when needed

    encoding = tiktoken.get_encoding("o200k_base")
    return lambda text: len(encoding.encode_ordinary(text))


def measure(files: list[tuple[str, str]], count_tokens: Callable[[str], int]) -> RepoSize:
    by_type: Counter[str] = Counter()
    for path, text in files:
        by_type[PurePosixPath(path).suffix or "(none)"] += count_tokens(text)
    return RepoSize(
        files=len(files),
        chars=sum(len(text) for _, text in files),
        tokens=by_type.total(),
        by_type=by_type.most_common(5),
    )


def estimate(model: Model, size: RepoSize) -> Estimate:
    if model.chars_per_token:
        tokens = round(size.chars / model.chars_per_token)
    else:
        tokens = size.tokens
    fits = tokens <= model.max_input
    # A repo that does not fit must be split, and the smaller requests get the normal price.
    is_long = fits and model.long_after is not None and tokens > model.long_after
    price = model.long_price if is_long else model.price
    return Estimate(model.name, tokens, tokens / 1_000_000 * price, fits)
