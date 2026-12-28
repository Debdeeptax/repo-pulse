# repo-pulse

**Is this GitHub project alive, and what would it cost to have an AI read it?**

Before you depend on a library, you want to know whether it is still maintained, whether issues are ignored, and whether one person does all the work. `repo-pulse` answers those questions from the command line, and estimates the price of sending the whole codebase to three AI models.

## Example

```text
$ repo-pulse report pallets/flask
pallets/flask: SLOWING
  Last human commit: 58 days ago

Commits per month (with 3-month average)
  2026-08     11      5.7  ##############
  2026-09      1      5.7  #
  2026-10      9      7.0  ############
  2026-11      0      3.3
  2026-12      0      3.0

Top contributors (bots excluded)
  davidism                     83   92%
  lkk7                          2    2%

Open work (stale = no activity for 90 days)
  Issues:             1  (0 stale)
  Pull requests:      3  (1 stale)

Watch out
  - davidism made 92% of the commits counted.
```

```text
$ repo-pulse cost pallets/flask
pallets/flask: 230 text files, 1,168,086 characters

Cost to read the whole repo once
  Model                 Tokens (est.)      Cost  Fits in one request?
  Claude Sonnet 5.6           467,234     $0.93  yes
  GPT-6.2 Sol                 274,797     $1.10  yes
  Gemini Helium               292,022     $0.44  yes
```

Real output from 28 December 2026, shortened to fit.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer.

```bash
uv sync
uv run repo-pulse info pallets/flask
uv run repo-pulse report pallets/flask
uv run repo-pulse report pallets/flask --offline
uv run repo-pulse cost pallets/flask
```

| Command | What it does |
|---|---|
| `info` | Language, stars, open issues |
| `report` | Downloads the history, saves it, and shows the health report |
| `report --offline` | Shows the report again from saved data |
| `cost` | Counts tokens and compares prices for three models |

GitHub allows few requests without a login. If you use the GitHub CLI, raise the limit for your current PowerShell window with:

```powershell
$env:GITHUB_TOKEN = gh auth token
```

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

| Status | Meaning |
|---|---|
| ACTIVE | A person committed in the last 30 days |
| SLOWING | Last commit 31 to 180 days ago |
| QUIET | Nothing for more than 180 days |
| ARCHIVED | The owner closed the project |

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
