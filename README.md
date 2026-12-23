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

### Run everything

Needs Docker Desktop, Node 24 and [uv](https://docs.astral.sh/uv/).

```
docker compose -f infra/docker-compose.yml up --build --wait
uv run python scripts/migrate.py
pnpm install
pnpm dev
```

This starts Postgres, Redis, the sign-in service, the API and the worker in Docker, and the web app at http://localhost:3000. That page shows whether each service answers.

To try it, create an account with any address. The confirmation email arrives in a local mailbox at http://localhost:8025; nothing is sent to the internet. The first scan downloads the language model (220 MB) once.

Without `OPENAI_API_KEY`, Kyro reads the website and checks its readiness, but asks no questions. To measure, put the key in `.env` and start with `docker compose --env-file .env -f infra/docker-compose.yml up --build --wait`. Daily spend caps apply ($1 in total, $0.50 for one account). Two more checks need these services:

```
uv run python scripts/smoke_queue.py
uv run python scripts/check_migrations.py
```

For the browser test, run `pnpm build`, then `pnpm --filter @kyro/web exec playwright install chromium` once, then `pnpm e2e`.

To work on the API or worker outside Docker, start only `db` and `redis` with Compose, and use the commands below.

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

### Database

Migrations are in `supabase/migrations` and only move forward: never edit one that is on `main`. The tests need a real, empty database, which Compose keeps in memory:

```
docker compose -f infra/docker-compose.yml up --wait --force-recreate db-test
uv run pytest supabase/tests
```

`uv run python scripts/migrate.py` applies the new files to the database in `DATABASE_URL`. It records them in the same table as the Supabase command-line tool.

Tools that reach a database (the database tests, the migration check, `migrate.py`, `grant_admin.py` and `eval/export_answers.py`) refuse any host that is not on this computer, because a local `.env` may hold a hosted address (D-104). To run one on purpose against staging, set `ALLOW_REMOTE_DATABASE_HOST` to that exact host for that one command. The database tests ignore it: they run only on a local database. The API and the worker themselves are not guarded, because staging and production need their hosted database: never start them locally with a hosted `DATABASE_URL`.

Every table needs Row Level Security and a policy, or a reason in `scripts/check_access.py` (D-023). `uv run python scripts/check_migrations.py` checks that, and needs the empty `db` service.

### Web app

Needs Node 24. Run `corepack enable pnpm` once; it installs the pnpm version named in `package.json`.

```
pnpm install
pnpm dev
```

The web app runs at http://localhost:3000 and reads the API's address from `API_URL`.

Checks: `pnpm format:check`, `pnpm lint`, `pnpm typecheck`, `pnpm test` and `pnpm build`. After any change to the API's routes or models, run `pnpm generate` and commit the new types in `packages/shared`; CI fails if they are out of date.
