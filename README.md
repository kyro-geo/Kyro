# Kyro

Kyro measures how often AI assistants (ChatGPT, Gemini, Perplexity and Claude) name a business when people ask about its market. It explains why, and helps the owner improve it safely. Kyro drafts changes; the owner publishes them.

Kyro is a final-year project and a planned commercial product. It is in early development: `docs/PROGRESS.md` shows what works today.

## Documents

| File | Purpose |
|---|---|
| `CLAUDE.md` | Build brief: rules, priorities and workflow |
| `docs/PROGRESS.md` | Current state and the next task |
| `docs/IMPLEMENTATION_PLAN.md` | Requirements mapped to components and phases |
| `docs/DECISIONS.md` | Decisions and their reasons |
| `docs/QUESTIONS.md` | Open questions for the team |
| `docs/TEST_STATUS.md` | Status of every specified test |
| `docs/srs.md` | Searchable copy of the requirements document in `inputs/` |

## Working on the code

Every change reaches `main` through a pull request with green checks. Copy `.env.example` to `.env` for local settings, and never commit secrets: this repository is public.

### API and worker

Needs [uv](https://docs.astral.sh/uv/) 0.13. It installs the right Python version and all packages.

```
uv sync
uv run uvicorn kyro_api.main:app --reload
uv run celery -A kyro_worker.app worker
```

On Windows, add `--pool=solo` to the Celery command. The API answers at http://localhost:8000/api/health and documents its routes at http://localhost:8000/docs.

Checks, the same as in CI:

```
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```
