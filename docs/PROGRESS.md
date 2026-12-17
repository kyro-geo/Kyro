# Progress

Read this first in every session, then `BACKLOG.md`, `DECISIONS.md` and `QUESTIONS.md`.

## Next task

**Phase 3 (measurement core) cannot start yet.** It needs two things first:

1. **Phase 1's exit check**, still open. On 3 real sites, a user must see true mentions and sources within 10 minutes. Phase 2 started before it on the team's decision of 17 December 2026 (D-032). `v0.1.0` is not tagged.
2. **An answer to Q-003 (Gemini).** The Free plan needs an approved engine, and Phase 3 writes the other engine adapters.

When both are settled, start Phase 3 in a new session from this file. Its first item in `BACKLOG.md` is "Settle Q-003, then one adapter per pull request with a contract test".

### The Phase 1 exit check

It needs two things from the team:

1. `OPENAI_API_KEY`, from an account with a monthly limit, written to `.env` on the development computer.
2. Three real business sites, with the owners' agreement.

Steps, when both are there:

1. `docker compose --env-file .env -f infra/docker-compose.yml up --build --wait`, then `uv run python scripts/migrate.py`, `pnpm build` and `pnpm --filter @kyro/web start`.
2. Run one question first: create an account, add a site, remove all questions but one, and measure. Compare the stored answer, sources and cost in `llm_calls` with the usage page of the OpenAI account. Stop if they differ: the adapter has only seen made-up replies.
3. For each site, use a new account and the 10 questions. Expected cost: $0.11 to $0.35 for a site. With the default caps ($0.50 for an account, $1 for a day), spread the three sites over two days, or ask the team for a higher cap.
4. Note the minutes from entering the address to the score. The target is 10.
5. Read all 30 answers. Check by hand that each "Named" and "Not named" is true, that the position is right, and that each source opens. Record mistakes as tests, without the real text (D-020).
6. Record times, costs and mistakes here. If all three pass, tick the last item in `BACKLOG.md`, mark Phase 1 done and tag `v0.1.0`.

Other things the team must supply:

| Needed | For | Without it |
|---|---|---|
| A Supabase project on Postgres 17: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, `DATABASE_URL` | staging | Accounts work locally only |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, then `GOOGLE_SIGN_IN_ENABLED=true` and `GITHUB_SIGN_IN_ENABLED=true`. Callback URL for both apps: `<SUPABASE_URL>/auth/v1/callback` (D-036) | Google and GitHub sign-in | Email sign-in only; the buttons stay hidden |
| A sending domain and `RESEND_API_KEY` | emails to real addresses | A local mailbox |
| `RESEND_API_KEY` for the team's alert emails (spend cap, provider pause) | alerts by email | Alerts are shown in the admin console only |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | bot protection at sign-up | No bot protection: do not open sign-up to the public |
| Vercel, Hetzner and `SENTRY_DSN` | a staging site | Local only |

Urgent questions: the submission date (Q-001), protection of `main` (Q-002), the Gemini decision (Q-003), because the Free plan needs an approved engine, and the reading of OpenAI's terms (Q-012).

## Status of modules

Values: **not started**, **demo-ready**, **launch-ready**.

| Module | Status | First phase | Complete in |
|---|---|---|---|
| M1 Web Crawler | demo-ready: up to 10 pages, without a browser for JavaScript pages | 1 | 3 |
| M2 Query Simulator (measurement) | built for ChatGPT, never run with a real key | 1 | 3 |
| M3 Competitor Intelligence | not started | 5 | 12 |
| M4 Content Optimizer (Improve Pages) | not started | 6 | 7 |
| M5 Blog Writer | not started | 10 | 10 |
| M6 Page Builder | not started | 13 | 13 |
| M7 Off-Site | not started | 11 | 11 |
| M8 Reports and Analysis | first dashboard | 1 | 14 |
| M9 Public site | not started | 9 | 9 |
| M10 Accounts, plans and billing | demo-ready without payments: entitlements with 402, the credit ledger, spend caps, Settings, email sign-in; Google and GitHub sign-in built but off | 1 | 12 |
| Admin console | demo-ready: users, spend, provider health, failed jobs with retry, alerts, flags, credit grants, audit log | 2 | 9 |

## Status of phases

| Phase | Status |
|---|---|
| 0a Plan and documents | done on 17 December 2026 |
| 0b Scaffold and CI | done on 17 December 2026, except staging (Q-006) |
| 0c Schema and Row Level Security | done on 17 December 2026, except the hosted project (Q-006) |
| 1 Thin slice | built on 17 December 2026; exit check open (key and sites missing) |
| 2 Foundations | done on 17 December 2026, `v0.2.0`; Phase 1's exit check is still open (D-032) |
| 3 to 14 | not started |

## Session log

### Phase 2, 17 December 2026

Started before Phase 1's exit check passed, on the team's decision (D-032). That check is still open.

- **What works for a real user, on a local computer:**
  - Every plan limit and feature is decided by one server-side entitlement service. A refused request gets 402 with the plan that allows it (D-033).
  - Credits are granted monthly, reserved before writing, charged only with the result and released on failure. Retries never charge twice (D-034).
  - Spend caps hold per account and for the whole service. A provider that keeps failing is paused for every worker. Calls cut off by a crash are settled. The team gets an alert in the admin console (D-035).
  - The Settings screen has seven tabs:
    - profile, with the currency taken from the country;
    - email change, which needs a link from both the old and the new address;
    - password;
    - brands;
    - plan;
    - connections and notifications, with locks that name the plan to unlock them;
    - security, with the session list, sign out per session, "Sign out everywhere" and the activity log.
  - A signed-out session is refused by the API at once, not an hour later (D-037).
  - The admin console for the team:
    - roles viewer, operator and owner, with 404 for anyone else;
    - users and plans, spend by day, provider and customer, and provider health;
    - failed jobs with retry, open alerts, feature flags;
    - credit grants with fixed reason codes, and the audit log (D-038).
- **Built but off:** Google and GitHub sign-in, until the team creates the apps (D-036). It was checked against the real sign-in service with a dummy GitHub app: the redirect carries PKCE, state and the `user:email` scope.
- **Real runs** (local Compose stack and browser):
  - Sign-up and confirmation, then a profile change; the currency became PKR.
  - A second session from a phone. After "Sign out everywhere", its access token got 401 at once and its refresh token was refused.
  - An email change through both mailed links.
  - In the admin console, an owner granted credits through the ledger, and the audit row held only IDs and a code.
  - Light and dark themes and 360 px with no sideways scroll on every Settings and admin tab.
  - Two real bugs were found this way and fixed:
    - country names that broke hydration;
    - sessions that all showed "Unknown device".
  - A third, found in review and confirmed locally: email-change links missed `/auth/v1`.
- **Tests:** the exit check passes. Entitlement and ledger tests pass on real Postgres, including concurrency:
  - 100 retries charge once;
  - parallel reservations never overdraw;
  - four concurrent credit grants grant once.
  - Totals: 241 API and worker tests, 417 database tests, 20 web unit tests and the browser tests. The browser tests now cover Settings (profile, locks, email change, sign out everywhere) and the admin console (404 for a customer, an owner's grant, 360 px).
- **Independent review:** a reviewer that did not write the code reviewed each pull request. Blocking problems were found and fixed in:
  - credits: three rounds;
  - spend caps: one round;
  - Settings web: the email-change flow;
  - admin API: job retry, and free text in the append-only audit log.
  - Each pull request was merged only after a round with no blocking problem, recorded in the pull request.
- **Decisions:** D-032 to D-038.
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - FT-76 (Google and GitHub sign-in) is written but not run with real providers.
  - The activity log reads the sign-in service's audit table, which has no index on the actor. Move to a Kyro-owned table before launch (D-037).
  - A paid call whose money cannot be settled stays "running" and is retried every 10 minutes, with an alert.
  - A retried probe does not recheck the engine against the customer's current plan.
  - Refunds of payments and the Plan & billing actions arrive with Phase 8. Lock buttons lead to a Plan & billing tab that says so.
  - CI's end-to-end job often failed while pulling images from ECR Public ("toomanyrequests: Rate exceeded"), before any test ran. #29 pulls one image at a time with longer waits. Its first runs were green, but more runs are needed to call it fixed. If it comes back, logging in to ECR (an AWS secret, from the team) or cached images would stop it.
  - Password reset is still missing. Sign-up must stay closed to the public.
- **Pull requests:** each was merged with green checks.
  - https://github.com/kyro-geo/Kyro/pull/21 (entitlements)
  - https://github.com/kyro-geo/Kyro/pull/22 (credits)
  - https://github.com/kyro-geo/Kyro/pull/23 (spend caps and alerts)
  - https://github.com/kyro-geo/Kyro/pull/24 (Google and GitHub sign-in)
  - https://github.com/kyro-geo/Kyro/pull/25 (Settings API)
  - https://github.com/kyro-geo/Kyro/pull/26 (Settings web)
  - https://github.com/kyro-geo/Kyro/pull/27 (admin API)
  - https://github.com/kyro-geo/Kyro/pull/28 (admin web)
  - https://github.com/kyro-geo/Kyro/pull/29 (CI: pull images one at a time)
  - the pull request with this entry

### Phase 1, 17 December 2026

- **What works for a real user, on a local computer:** create an account, confirm the address, enter a website, check what Kyro found, edit the 10 suggested questions (with Back on every step), and see the readiness score with a reason for each point and the first fixes.
- **What does not:** nothing has been measured on ChatGPT. Without a key, the dashboard says "Not measured yet" and the API refuses to measure. Asking, reading and scoring are tested only with made-up replies in the documented format.
- **Real run:** one neutral public site (python.org) through the browser and Docker. 10 pages were read. The scan took 15 seconds and readiness was on the screen after 21 seconds; the first scan took 85 seconds, because it downloads the language model. The run found that the worker image could not store that model; fixed. This is not one of the three sites of the exit check.
- **Delivered:** the network guard, the crawler, readiness, the ChatGPT adapter with spend guard, parser and score, accounts and the brands API, the setup screens and the dashboard.
- **Tests:** 448 Python tests (238 without a database, the others on a real Postgres), 13 web tests, and 5 browser tests, of which one goes from sign-up to a filled dashboard in light, dark and at 360 px. 13 SRS tests now pass.
- **Independent review:** two reviewers who did not write the code.
  - Network guard: three rounds, no blocking problem left.
  - Spend guard, jobs and sign-in: the first round found three blocking problems (a way around the limit of one brand, a deadlock that lost paid answers, answers that could not be stored and were paid again). All were fixed with tests. The second round found no blocking problem.
- **Decisions:** D-028 to D-031.
- **Terms of OpenAI:** nothing that was read clearly forbids storing, analysing or showing the answers. Two points are unclear, so no answer is shared between customers (D-030, Q-012). This is not legal advice.
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - The real format, cost and quality of answers are unknown until the first run with a key.
  - Pages that need JavaScript are reported, not read (D-029).
  - The fixed suggested questions are in English.
  - No password reset and no bot protection yet. Sign-up must stay closed to the public.
  - A call that is cut off by a crash stays in the log as "running" with its highest cost. Two accounts can use up the daily cap of $1.
  - `main` is still not protected (Q-002).
- **Pull requests:** https://github.com/kyro-geo/Kyro/pull/14 (network guard), https://github.com/kyro-geo/Kyro/pull/15 (migration script), https://github.com/kyro-geo/Kyro/pull/16 (crawler), https://github.com/kyro-geo/Kyro/pull/17 (readiness), https://github.com/kyro-geo/Kyro/pull/18 (measurement), https://github.com/kyro-geo/Kyro/pull/19 (accounts and API), and the pull request with this entry. Each was merged with green checks.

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
