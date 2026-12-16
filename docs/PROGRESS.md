# Progress

Read this first in every session, then `BACKLOG.md`, `DECISIONS.md` and `QUESTIONS.md`.

## Next task

**Phase 0c: the Supabase schema and Row Level Security.** Start it in a new session, on a branch from an up-to-date `main`. The tasks are listed in `BACKLOG.md` under Phase 0c. Migrations go in `supabase/migrations`, named `<14-digit timestamp>_<name>.sql`; the `Migration check` job applies them to an empty database. Do not start Phase 1 in that session.

## Status of modules

Values: **not started**, **demo-ready**, **launch-ready**.

| Module | Status | First phase | Complete in |
|---|---|---|---|
| M1 Web Crawler | not started | 1 | 3 |
| M2 Query Simulator (measurement) | not started | 1 | 3 |
| M3 Competitor Intelligence | not started | 5 | 12 |
| M4 Content Optimizer (Improve Pages) | not started | 6 | 7 |
| M5 Blog Writer | not started | 10 | 10 |
| M6 Page Builder | not started | 13 | 13 |
| M7 Off-Site | not started | 11 | 11 |
| M8 Reports and Analysis | not started | 1 | 14 |
| M9 Public site | not started | 9 | 9 |
| M10 Accounts, plans and billing | not started | 1 | 12 |
| Admin console | not started | 2 | 9 |

## Status of phases

| Phase | Status |
|---|---|
| 0a Plan and documents | done on 17 December 2026 |
| 0b Scaffold and CI | done on 17 December 2026, except staging (Q-006) |
| 0c Schema and Row Level Security | next |
| 1 to 14 | not started |

## Session log

### Phase 0b, 17 December 2026

- **What works for a real user:** nothing yet. A developer can start the web app, API, worker, Postgres and Redis, and see on one page whether each answers.
- **Delivered:** repository files and deny rules; the FastAPI service and Celery worker; the Next.js app with the prototype's theme tokens; TypeScript types generated from the API; Docker Compose; eight CI checks; Dependabot; a nightly workflow that stays off until keys exist.
- **Tests:** 21 Python tests, 7 web unit tests, 3 browser tests (light, dark, 360 px), a queue round trip and a migration check. All pass in CI. None of them is an SRS test, so `TEST_STATUS.md` still counts zero.
- **Verified by a real run:** in CI (Linux), the whole Docker Compose stack came up healthy and the browser tests ran against it. On Windows, the API, worker and web app started without Docker, with an in-memory stand-in for Redis and no Postgres.
- **Decisions:** D-021 (Postgres 17 with Supabase's image), D-022 (versions and structure).
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - Docker Compose has not been run on the Windows development computer, because Docker Desktop was not running.
  - The migration check has no migrations to check yet.
  - `main` is still not protected (Q-002). The names of the checks to require are listed there.
  - Staging does not exist (Q-006).
  - ESLint 9 is deprecated but still needed (D-022).
- **Pull requests:** https://github.com/kyro-geo/Kyro/pull/2 (repository files), https://github.com/kyro-geo/Kyro/pull/3 (API and worker), https://github.com/kyro-geo/Kyro/pull/4 (web app and types), https://github.com/kyro-geo/Kyro/pull/5 (Docker, end-to-end and migration checks). A follow-up keeps Dependabot on the Redis 8.2 line. Each was merged with green checks.
- **Release:** none yet. The `v0.0.0` tag follows when Phase 0c completes Phase 0.

### Phase 0a, 16 to 17 December 2026

- **What works for a real user:** nothing yet. There is no application code.
- **Delivered:** the implementation plan; a searchable copy of the SRS; decisions, questions, backlog, test status and SRS changes; scripts to convert the SRS and to check that every ID is in the plan.
- **Tests:** no automated tests. `python scripts/check_plan_coverage.py` passes: 108 FRs, 53 BRs, 36 use cases, 18 screens, 55 routes, 20 NFRs and 181 tests are mapped.
- **Decisions:** D-001 to D-020.
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - Gemini's terms may rule out how Kyro uses it, and Free depends on it (D-011, Q-003).
  - The submission date is unknown (Q-001).
  - `main` is not protected (Q-002).
  - The prototype was read as code and not yet compared visually.
  - OpenAI's, Perplexity's and Anthropic's terms have not been checked.
- **Pull request:** https://github.com/kyro-geo/Kyro/pull/1, from branch `phase-0a/plan`. No checks ran, because CI does not exist until Phase 0b.
