# repo-pulse

A command-line tool that checks the health of a GitHub repo.

**Status:** in progress. The GitHub connection is built. The first command is being written.

## Planned

- [ ] Show basic facts about a repo
- [ ] Save commits and issues in SQLite
- [ ] Health report: activity, stale issues, top contributors
- [ ] Estimate what it costs to feed a repo to three AI models

## How it works

```mermaid
flowchart LR
    A[owner/name] --> B[parse_slug]
    B --> C[fetch_repo]
    C -->|GitHub REST API| D[summarize_repo]
    D --> E[Terminal output]
```

## Run it

Needs [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run repo-pulse pallets/flask
uv run pytest
```

GitHub limits requests made without a login. To raise the limit, set a `GITHUB_TOKEN` environment variable. Never commit it.
