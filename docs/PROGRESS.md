# Progress

Read this first in every session, then `BACKLOG.md`, `DECISIONS.md` and `QUESTIONS.md`.

## Next task

**Phase 1: the thin slice**, from a website address to a scored dashboard. Start it in a new session, on a branch from an up-to-date `main`. The tasks are in `BACKLOG.md` under Phase 1. Begin with the parts that need no account or key.

What the team must supply (details in `QUESTIONS.md`):

| Needed | For | Without it |
|---|---|---|
| `OPENAI_API_KEY`, with a monthly limit set in the OpenAI account | real engine answers | The adapter is built against the official documentation and made-up responses. Nothing is measured, and the exit check fails |
| `ANTHROPIC_API_KEY` | parsing mentions and sentiment with a model | Parsing is tested on made-up answers only |
| A Supabase project on Postgres 17: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, `DATABASE_URL` | sign-in with email verification; staging | Data access works locally. Nobody can sign up |
| A sending domain and `RESEND_API_KEY` | verification emails to real addresses | Supabase's own limited test emails |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | bot protection at sign-up | Cloudflare's published test keys, local only |
| Vercel, Hetzner and `SENTRY_DSN` | a staging site | Local only |
| The development budget for paid APIs (Q-006) | any paid call | $1 a day |
| Three real business sites, with the owner's agreement | the exit check | The exit check stays open |

Not needed to start, but urgent: the submission date (Q-001), protection of `main` (Q-002), and the Gemini decision (Q-003), because the Free plan has no approved engine.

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
| 0c Schema and Row Level Security | done on 17 December 2026, except the hosted project (Q-006) |
| 1 Thin slice | next |
| 2 to 14 | not started |

## Session log

### Phase 0c, 17 December 2026

- **What works for a real user:** nothing yet. The database refuses to mix customers, to charge twice, or to store a number without its evidence.
- **Delivered:** eight migrations with 49 tables: accounts, brands and crawls; plans, prices and the credit ledger; billing and cost records; questions, answers and scores; tasks, evidence, edits and drafts; support, team access and audit.
- **Tests:** 141 database tests against a real Supabase Postgres 17, in the `Migration check` job and on the development computer. Four SRS tests pass: UT-08, BR-T05, NF-05 and NF-08. CI fails if a table has no policy, if a policy has an unknown condition, or if Supabase's public roles get any access.
- **Independent review:** three reviews and two second rounds, none by the author of the code. No finding blocked the core tables or the ledger. Two blocked the content tables (a customer's rights could accept a rejected edit, or mark a task as Verified) and were fixed before the merge. The other findings were fixed or documented.
- **Decisions:** D-023 (who reaches the data), D-024 (pages in place), D-025 (exact passage search), D-026 (ledger and deletion), D-027 (what customers may write).
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - The migrations have never run on a hosted Supabase project (Q-006). Roles and default rights there may differ from the image; run `scripts/check_access.py` against it first.
  - Plan limits are stored but not enforced until the entitlement service of Phase 2. The spend counters have no functions yet (Phase 1 and 2).
  - The limits marked Q-005 are defaults that the team has not confirmed, and no plan is marked as on sale (Q-007).
  - Every engine is disabled until its terms are checked (D-011).
  - Invoices and cost records stay without the user after an account is deleted; the legal review must confirm this (Q-010).
  - `main` is still not protected (Q-002).
- **Pull requests:** https://github.com/kyro-geo/Kyro/pull/8 (access model and core), https://github.com/kyro-geo/Kyro/pull/9 (money), https://github.com/kyro-geo/Kyro/pull/10 (image registry in CI), https://github.com/kyro-geo/Kyro/pull/11 (measurement), https://github.com/kyro-geo/Kyro/pull/12 (content and operations), and the pull request with this entry. Each was merged with green checks.
- **Release:** `v0.0.0` completes Phase 0.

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
