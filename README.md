<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg">
  <img alt="repo-pulse: commits per month to pallets/flask in 2026, falling from 23 in January to 0 in December. Status: slowing. 58 days since a person last committed. 92% of commits by one person. $0.44 to $1.10 for an AI to read it once." src="docs/hero-light.svg" width="100%">
</picture>

[![CI](https://github.com/Debdeeptax/repo-pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/Debdeeptax/repo-pulse/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-c4213a)
[![MIT license](https://img.shields.io/badge/license-MIT-c4213a)](LICENSE)

Before you depend on a library, you want to know three things: is anyone still working on it, are problems being ignored, and does everything rest on one person? **repo-pulse** checks any GitHub repo from your terminal. It also estimates what three AI models would charge to read the whole codebase.

[Quick start](#quick-start) · [Health report](#health-report) · [AI cost](#ai-cost) · [How it works](#how-it-works) · [Design choices](#design-choices) · [What went wrong](#what-went-wrong) · [Limits](#limits)

## Quick start

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Debdeeptax/repo-pulse
cd repo-pulse
uv sync
uv run repo-pulse report pallets/flask
```

| Command | What you get |
|---|---|
| `repo-pulse info owner/name` | Language, stars and open issues |
| `repo-pulse report owner/name` | The health report, saved to SQLite |
| `repo-pulse report owner/name --offline` | The same report from saved data |
| `repo-pulse cost owner/name` | Token count and price for three AI models |

GitHub allows few requests without a login. If you use the GitHub CLI, raise the limit for your current PowerShell window:

```powershell
$env:GITHUB_TOKEN = gh auth token
```

## Health report

<img alt="Terminal output of the health report for pallets/flask: monthly commits, top contributors, open issues and a warning that one person made 92% of commits" src="docs/report.svg" width="100%">

| Status | Meaning |
|---|---|
| `ACTIVE` | A person committed in the last 30 days |
| `SLOWING` | The last commit was 31 to 180 days ago |
| `QUIET` | Nothing for more than 180 days |
| `ARCHIVED` | The owner closed the project |

## AI cost

What it costs to send a whole repo to a model once, and whether it fits in a single request:

| Repo | Text files | Claude Sonnet 5.6 | GPT-6.2 Sol | Gemini Helium | Fits in one request? |
|---|--:|--:|--:|--:|---|
| `pallets/flask` | 230 | $0.93 | $1.10 | $0.44 | Yes |
| `astral-sh/ruff` | 8,740 | $52.33 | $29.87 | $24.53 | No, must be split |

Measured on 28 December 2026. Input only, so the model's answer costs extra. These are estimates: see [Limits](#limits).

## How it works

```mermaid
flowchart LR
    CLI[cli.py] --> GH[github.py]
    GH <-->|REST API| API[(GitHub)]
    GH -->|commits, issues| DB[(SQLite)]
    DB -->|SQL| R[report.py]
    GH -->|source archive| C[cost.py]
    C -->|tokens x price| OUT[Terminal]
    R --> OUT
```

| File | Job |
|---|---|
| `github.py` | Downloads data, follows pages, explains errors |
| `db.py` | Defines the tables and saves each sync |
| `report.py` | Runs the SQL behind the health report |
| `cost.py` | Counts tokens and calculates prices |
| `core.py` | Checks the repo name and picks basic facts |
| `cli.py` | Reads commands and prints results |

## Design choices

- **SQL does the analysis.** A `JOIN` links commits to authors. Window functions calculate the 3-month average and each person's share.
- **Each sync is one transaction.** If something fails halfway, the old data stays.
- **The source archive is never unpacked to disk.** It is read in memory, so an unsafe file path inside it cannot write anywhere.
- **Bots are excluded** from contributors and from the last commit date. Otherwise an abandoned repo with automatic updates would look active.

## What went wrong

The first version showed `0` commits for months it had never downloaded. Running it on `astral-sh/ruff` exposed this, because that repo passes the 3,000 commit limit in about six months. The report now hides incomplete months and says so.

## Limits

- Token counts are estimates. GPT uses the `o200k_base` tokenizer, which may differ from the newest models. Claude and Gemini use the average characters per token from their documentation.
- Those averages fit text and code. For repos full of CSV or other number-heavy data, the Claude and Gemini estimates are probably too low.
- Prices are for input only and were checked on 28 December 2026. Update them in `src/repo_pulse/cost.py`.
- The report covers the default branch, the last 12 months, and up to 3,000 commits and 3,000 open issues.
- "SLOWING" is a simple rule, not a judgment. A finished library may need few commits.

## Tests

```bash
uv run pytest
uv run ruff check .
```

The tests use fake GitHub replies, so they need no internet. GitHub Actions runs them on every push.

## License

[MIT](LICENSE)
