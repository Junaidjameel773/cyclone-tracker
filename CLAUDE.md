# Cyclone Tracker

FastAPI backend plus a Leaflet front end showing North Indian Ocean cyclone tracks from NOAA IBTrACS.

## Rules

- Only work on public repositories owned by Junaidjameel773. Never touch private repositories.
- One issue per pull request, with `Closes #N` in the description.
- Tests and lint must pass before a pull request is opened or merged.
- Update the README Features and API tables when a feature ships.
- No AI attribution in commits, pull requests, issues or files.
- Keep code simple: standard library first, no speculative abstractions.
- Real data only. Never invent storms, winds or tracks; label header-only or synthetic test input clearly.
- Never commit `.env`, `data/` or `.claude/`.

## Commands

```bash
uv sync
uv run ruff check
uv run ruff format --check
uv run pytest
uv run uvicorn cyclone_tracker.app:app --reload
```
