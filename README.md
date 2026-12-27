# Kyro

Kyro measures how often AI assistants (ChatGPT, Gemini, Perplexity and Claude) name a business when people ask about its market. It explains why, and helps the owner improve it safely. Kyro drafts changes; the owner publishes them.

It is built for small and medium businesses in Pakistan (accountants, clinics, schools, agencies, shops) and for international users. Kyro is a final-year project and a planned commercial product.

**Status (23 December 2026):** every module is built and tested on fixtures, but **the launch line is not met**. No engine has been called with a real key, so no real measurement exists yet; payments run in test mode only. `docs/PROGRESS.md` shows what works today, `docs/EVALUATION.md` what has and has not been measured, and `docs/TEAM_ACTIONS.md` what the team must supply.

## What it does

Every feature serves one loop:

1. **Measure.** Each week Kyro asks every engine in the plan the questions the owner's customers ask, through the engines' official APIs, and stores the answers. The Measured Score is the share of answers that name the business, with a 95% band.
2. **Understand why.** A Website Scan checks whether AI can read the site; competitors' Share of Voice shows who appears instead and where they win; the Accuracy Check compares what engines say with the site.
3. **Act.** Improve Pages, Blog Writer, Page Builder and Off-Site draft fixes in evidence order. A fact guard keeps every number, quotation and name traceable to the owner's own pages or sources. The owner exports the text, or gets a GitHub pull request; Kyro never publishes and never merges.
4. **Verify.** Each change is compared with pages left unchanged (held-out questions). Results say "Helped", "No visible change yet", "Unclear" or "Too early", always with a band. Nothing promises a ranking or traffic.
5. **Repeat.** A weekly email reports what changed beyond noise and the next best fix.

Plans (Free, Starter, Pro, Agency), limits and credit costs live in the database's plans configuration and are enforced on the server by one entitlement service (HTTP 402 with the plan that allows it).

## Architecture

| Part | Technology | Where |
|---|---|---|
| Web app (public site, app, admin console) | Next.js (App Router, strict TypeScript) | `apps/web` |
| API | FastAPI, Python 3.12, Pydantic v2 | `apps/api` (`kyro_api`) |
| Jobs | Celery with Redis, and Celery beat for the schedule | `apps/worker` (`kyro_worker`) |
| Database, sign-in, storage | Supabase: Postgres 17 with pgvector, Row Level Security on every user table | `supabase/migrations` |
| Shared types | Generated from the API's OpenAPI schema | `packages/shared` |
| Local services | Docker Compose: Postgres, a test Postgres, Redis, the sign-in service, a local mailbox, the API and the worker | `infra/docker-compose.yml` |
| Evaluations | The harness of CLAUDE.md Section 9 | `eval/` |

The main areas of the API:

- `crawler/`: a robots-aware crawler behind a network guard that blocks private, loopback and metadata addresses, also after redirects (SSRF); readiness scoring and embeddings.
- `measure/`: one adapter per engine (timeouts, retries, circuit breaker, cost per call in `llm_calls`), answer parsing, scores, Wilson bands, the weekly schedule and spend caps.
- `improve/`, `blog/`, `page_builder/`, `offsite/`: the writing modules, with the fact guard (`improve/factguard.py`) and credits that are reserved, charged on delivery and released on failure (`credits.py`).
- `verdict.py`, `held_out.py`, `results.py`: the held-out verdicts.
- `billing/`: Stripe (USD) and Safepay (PKR, sandbox only, behind `SAFEPAY_ENABLED`), with webhooks verified and applied exactly once.
- `entitlements.py`: every plan limit and feature gate.
- `admin.py`: the internal admin console.

Decisions and their reasons are in `docs/DECISIONS.md` (D-001 to D-140).

## Documents

| File | Purpose |
|---|---|
| `CLAUDE.md` | Build brief: rules, priorities and workflow |
| `docs/PROGRESS.md` | Current state and the next task |
| `docs/EVALUATION.md` | Every evaluation, with its real status |
| `docs/TEAM_ACTIONS.md` | Everything the team must supply or decide, in order |
| `docs/LAUNCH_CHECKLIST.md` | What must hold before the first paying customer |
| `docs/IMPLEMENTATION_PLAN.md` | Requirements mapped to components and phases |
| `docs/DECISIONS.md` | Decisions and their reasons |
| `docs/QUESTIONS.md` | Open questions for the team |
| `docs/BACKLOG.md` | Work still to do |
| `docs/TEST_STATUS.md` | Status of every specified test |
| `docs/SRS_CHANGES.md` | Changes to the requirements document |
| `docs/runbooks/` | Running the backend of the live site, the main database and keys, billing set-up, the email domain, a lost phone, the pilot |
| `docs/srs.md` | Searchable copy of the requirements document in `inputs/` |
| `CHANGELOG.md` | What each release added |

## The live site

The web app is at https://kyro-three-kohl.vercel.app and deploys from `main` by itself. A push does not start the backend: the API, the worker and Redis run on a team computer, and an ngrok tunnel connects them to Vercel (D-140). To start, check or stop them, follow [`docs/runbooks/run-the-backend.md`](docs/runbooks/run-the-backend.md). Payments are in test mode only.

## Set up and run

This is the local stack for development. It does not touch the live site.

Every change reaches `main` through a pull request with green checks. Copy `.env.example` to `.env` for local settings, and never commit secrets: this repository is public.

Needs Docker Desktop, Node 24 and [uv](https://docs.astral.sh/uv/) 0.13 (uv installs the right Python version and all packages).

```
docker compose -f infra/docker-compose.yml up --build --wait
uv run python scripts/migrate.py
pnpm install
pnpm local
```

This starts Postgres, Redis, the sign-in service, the API and the worker in Docker, and the web app at http://localhost:3000. That page shows whether each service answers.

`pnpm local` builds the web app and then serves it, so every page opens quickly. To change code, use `pnpm dev` instead: it shows each change at once, but compiles every page on its first visit, which is slow.

To try it, create an account with any address. The confirmation email arrives in a local mailbox at http://localhost:8025; nothing is sent to the internet. The first scan downloads the language model (220 MB) once.

Without engine keys, Kyro reads the website and checks its readiness, but asks no questions and shows "Not measured yet". To measure, put the keys in `.env` and start with `docker compose --env-file .env -f infra/docker-compose.yml up --build --wait`. Daily spend caps apply ($1 in total, $0.50 for one account, by default).

### API and worker outside Docker

Start only `db` and `redis` with Compose, then:

```
uv sync
uv run uvicorn kyro_api.main:app --reload
uv run celery -A kyro_worker.app worker
```

On Windows, add `--pool=solo` to the Celery command. The API answers at http://localhost:8000/api/health and documents its routes at http://localhost:8000/docs.

### Web app alone

Run `corepack enable pnpm` once; it installs the pnpm version named in `package.json`. Then `pnpm install` and `pnpm dev`. The web app reads the API's address from `API_URL`.

## Environment variables

`.env.example` lists every variable with a comment, and no real values. The defaults work with Docker Compose. The groups:

| Group | Variables | Without them |
|---|---|---|
| Application | `ENVIRONMENT`, `LOG_LEVEL`, `API_URL`, `SITE_URL`, `PUBLIC_INDEXING` | Local defaults; the public site is not indexed |
| Local services | `POSTGRES_PASSWORD`, `DB_PORT`, `DATABASE_URL`, `REDIS_URL` | The Compose services |
| Supabase | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` (server only), `SUPABASE_JWT_SECRET` (local only) | The local sign-in service |
| Engines and models | `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`, `ANTHROPIC_API_KEY_2` (optional backup); `CHATGPT_MODEL`, `PARSER_MODEL`, `GEMINI_MODEL`, `PERPLEXITY_MODEL`, `CLAUDE_MODEL`, `WRITER_MODEL` | That engine is not asked; writing answers "not available" and reserves nothing |
| Spend caps | `SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD` | $1 and $0.50 a day |
| Email | `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET` | No email is sent |
| Bot protection, errors | `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`, `HUMAN_CHECK_ENABLED`, `SENTRY_DSN` | Sign-up works without a bot check (D-133); set the keys and `HUMAN_CHECK_ENABLED=true` before real customers |
| Sign-in apps | `GOOGLE_SIGN_IN_ENABLED`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_SIGN_IN_ENABLED`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Email sign-in only |
| Google data (read-only) | `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET`, `GOOGLE_TOKEN_KEYS` | Connect Google stays hidden |
| GitHub App | `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET` | Fixes are exported as text or files |
| Payments | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_IDS`, `STRIPE_API_VERSION`, `STRIPE_TAX_ENABLED`, `BILLING_LIVE_MODE`; `SAFEPAY_ENABLED`, `SAFEPAY_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET` | "Payments are not set up yet"; a live Stripe key is refused unless `BILLING_LIVE_MODE=true` |
| Retention | `RETENTION_DELETE_ENABLED` | The retention job only counts |
| Keyword data | `DATAFORSEO_ENABLED`, `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `DATAFORSEO_ROWS`, `SERPER_ENABLED`, `SERPER_API_KEY`, `SERPER_USD_PER_CREDIT` | "Keyword data is not connected yet" |

One variable is never put in `.env`: `ALLOW_REMOTE_DATABASE_HOST` (see Database below).

## Tests and checks

The same checks run in CI on every pull request. CI never calls a paid API: it uses recorded fixtures and test-mode keys.

```
uv run ruff check
uv run ruff format --check
uv run mypy
uv run pytest
```

`uv run pytest` runs the API, worker, script and evaluation tests without a database. The database tests need the empty test database, which Compose keeps in memory:

```
docker compose -f infra/docker-compose.yml up --wait --force-recreate db-test
uv run pytest supabase/tests
```

Run the full suites one at a time: they share the test database.

Web app: `pnpm format:check`, `pnpm lint`, `pnpm typecheck`, `pnpm test` and `pnpm build`. Browser tests: `pnpm build`, then `pnpm --filter @kyro/web exec playwright install chromium` once, then `pnpm e2e` with the Compose stack running. After any change to the API's routes or models, run `pnpm generate` and commit the new types in `packages/shared`; CI fails if they are out of date.

Two more checks need the Compose services: `uv run python scripts/smoke_queue.py` (a job through the queue) and `uv run python scripts/check_migrations.py` (names, forward-only history, that every migration applies, and that every table has Row Level Security and a policy, or a reason in `scripts/check_access.py`).

The nightly live smoke test (`scripts/live_smoke.py`, `.github/workflows/nightly.yml`) asks each engine one neutral question for a few cents. It stays off until the engine keys are GitHub Actions secrets and `LIVE_SMOKE_ENABLED` is `true`.

### Database

Migrations are in `supabase/migrations` and only move forward: never edit one that is on `main`. `uv run python scripts/migrate.py` applies the new files to the database in `DATABASE_URL` and records them in the same table as the Supabase command-line tool.

Tools that reach a database (the database tests, the migration check, `migrate.py`, `grant_admin.py` and the evaluation exports) refuse any host that is not on this computer, because a local `.env` may hold a hosted address (D-104). To run one on purpose against the main database, set `ALLOW_REMOTE_DATABASE_HOST` to that exact host for that one command. The database tests ignore it: they run only on a local database. The API and the worker themselves are not guarded, because production need their hosted database: never start them locally with a hosted `DATABASE_URL`.

## Evaluations

`make eval` runs every evaluation of CLAUDE.md Section 9 that the harness covers and writes the reports to `eval/reports/`. One at a time: `uv run python eval/harness.py parse|accuracy|factguard|jsonld|repeatability|api_gap|page_builder|costs|ttfv`. Nothing calls a paid API.

- Labels go in `eval/labels/` (format in `eval/labels/README.md`). Without enough labels or rows an evaluation reports "Not run" and what it needs: no result is invented.
- `eval/export_answers.py` exports stored answers to label; `eval/export_pilot.py` exports the rows for cost per plan (evaluation 10) and time to first value (evaluation 12). Both write to `eval/work/`, which is never committed.
- `eval/w01_verdict.py` and `eval/w02_bands.py` are the simulations behind the verdict method and the score band.

The current status of all 12 is in `docs/EVALUATION.md`; the pilot that will fill them is in `docs/runbooks/pilot.md`.
