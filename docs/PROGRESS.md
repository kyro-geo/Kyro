# Progress

Read this first in every session, then `BACKLOG.md`, `DECISIONS.md` and `QUESTIONS.md`.

## Current setup, 27 December 2026 (D-140)

This is the setup of the FYP. Entries below that say the API and worker are not hosted predate it.

| Part | Where it runs | State |
|---|---|---|
| Web app | Vercel, deployed from `main` by itself: https://kyro-three-kohl.vercel.app | Running |
| API and worker | A team member's Windows computer, started by hand (`docs/runbooks/run-the-backend.md`) | Running only while that computer is on, awake and online |
| Public address of the API | An ngrok tunnel to port 8000 of that computer; `API_URL` on Vercel names it | Same condition |
| Job queue | Redis in Docker on that computer | Same condition |
| Scheduler (`beat`) | Nowhere | **Off:** weekly measurement, the daily jobs and the weekly email do not start by themselves |
| Database and sign-in | Hosted Supabase, the main database (D-108) | 47 of 47 migrations applied, `access check: no problems` |

Checked on 27 December 2026: the status page of the live site shows the API, the database and the job queue as connected, and all eight GitHub checks pass on `main` (`344b6bc`).

- **Sign-up is open** on the live site. The Turnstile check is off (D-133), so nothing stops bots.
- **"Get started" opens the plans.** Free goes to setup; Starter, Pro and Agency go to their payment first (D-134, D-138).
- **A Stripe test purchase works:** a Pro plan bought with a test card is active and shown as Pro. Kyro reads the payment from Stripe when the customer returns (D-134).
- **Not verified:** the Stripe webhook. Its address and events were corrected on 27 December 2026, but no event has arrived since. Renewals, plan changes, cancellations and refunds depend on it.
- **Not run:** a Safepay sandbox payment, and any call to an AI model (`llm_calls` is empty). `ANTHROPIC_API_KEY` is set on the backend computer but has not been used; the OpenAI, Gemini and Perplexity keys are missing.

## Next task

**D-108: the hosted Supabase project is the main database (`ENVIRONMENT=production`); there is no staging.** Older entries below that say "staging" mean this project.

**Main database migrated, 23 December 2026:** backup taken (schema, data, roles; stored outside the repository), the 15 missing migrations applied with `scripts/migrate.py`, and `scripts/check_access.py` reported `40 of 40 migrations applied` and `access check: no problems`. The Auth URLs are set and all 47 migrations are applied (27 December 2026). Still open for the main database: a server for the API and worker, and moving its keys to a secret store (`docs/TEAM_ACTIONS.md`, item 2).

**Payments, 23 December 2026:** Stripe test mode is set up with the team's own test keys: all 8 prices match the `prices` table and open a real checkout, and signed events reach the API. Safepay's sandbox checkout opens with the right amount after four fixes to the adapter (D-109). A Stripe test purchase was completed on 27 December 2026; still to do by hand: one with Safepay. Older entries below that call Stripe's products missing or Safepay off predate this.

**No free trial, 27 December 2026** (D-138): a new account is on Free, and each paid plan starts with its payment. `supabase/tests/test_plan_matrix.py` asks the API for every lock and limit of the plan table on all four plans. Each plan shows only its own history, and Starter has article pull requests (D-139). Its three migrations (`20261227140000`, `20261227150000`, `20261227150100`) are applied to the main database. Old history is hidden, not deleted, while `RETENTION_DELETE_ENABLED` is off (Q-018). Extra questions cannot be bought in PKR.

**Interface follows the prototype, 24 December 2026** (D-110, #138 to #143): layout, wording, colours and lock states of every screen were compared with `inputs/Kyro_product.html` in both themes at 1280 and 360 px, on the local Docker stack with made-up accounts. `docs/UI_AUDIT.md` lists each difference, what stays different on purpose, and the parts of the prototype that are features Kyro does not have yet. Server behaviour, limits and API calls did not change.

**Prototype features, from 25 December 2026:** the parts of the prototype that Kyro did not have are being built in the order of `docs/BACKLOG.md`. Done: password reset, Cloudflare Turnstile on sign-up and the free scan, one free scan per website, full name and stored acceptance of the terms (D-113); two-factor sign-in (D-114); on the dashboard the visibility index from the measured parts, every engine's score, the share of voice and the period menu (D-115); the six steps of setup, with questions in topics, advanced details and the competitor step (D-116); the FAQs, JSON-LD and Evidence tabs of Improve Pages, the preview of the fixed section and Copy HTML (D-117); "Test new query" in AI Queries (D-118); support tickets on the Help page, answered in the admin console (D-119); the assistant, off behind a feature flag (D-120); search, filter and sort in the tables, "Cover this topic" and more usage figures (D-121); the monthly report by email, as a link (D-122). The main database has their migrations, `20261227100000_sign_up.sql` to `20261227130000_assistant_flag.sql`: on 25 December 2026 `scripts/check_access.py` reported `44 of 44 migrations applied` and `access check: no problems`. **Sign-up stays closed on the hosted site until the Turnstile keys are set** (`docs/TEAM_ACTIONS.md`, item 0). All seven items of the list are built. Left from the prototype: the traffic of the top 5 competitors, which needs a provider (Q-023). Next: the team's items in `docs/TEAM_ACTIONS.md`, starting with item 0.

**Speed, Connections and sign-in buttons, 25 December 2026** (D-124 to D-126): pages make fewer trips to the database and load side by side; setup has a Connections step; the Google and GitHub buttons are always shown. Full page loads on a local computer, with the 148 ms delay of the database in London (slowest of two or three):

| Page | Before | After |
|---|---|---|
| Dashboard | 6.8 s | 2.0 s |
| Website Scan | 5.3 s | 1.0 s |
| AI Queries | 5.9 s | 2.1 s |
| Competitors | 6.8 s | 2.2 s |
| Improve Pages | 9.0 s | 2.9 s |
| Results | 6.0 s | 1.5 s |
| Settings | 4.7 s | 1.0 s |

A click in the menu shows the new page's frame in about 0.1 s. With the database on the same computer each page took under 0.3 s before the change. These are not the times of the live site, whose API runs on a team computer behind a tunnel (D-140). NF-01 stays open until the API runs on a server.

**The board design is the interface, 26 December 2026** (D-123, D-127 to D-131): every page has the look described in `docs/DESIGN.md`, and the screens after sign-in follow the layout of the prototype. Routes, limits, credits and the API did not change. Checked: 225 unit tests; all browser tests of `apps/web/e2e` on a local stack with the real API, worker and database and made-up accounts, in light, dark and at 360 px. **Not checked:** the screens with a real customer's data, a completed payment, and a real Google or GitHub connection. Vitrine, the design before it, went to `main` as #157 and was undone the same day (`aed68f3`). On 27 December, the public site got a checked copy of the plans, so prices show without a hosted API, and the Documentation was rewritten (D-132).

**Claude key alone, 24 December 2026** (D-111): the model that reads answers and checks claims can now be Claude (`PARSER_MODEL`, default `claude-haiku-5-5`), so `ANTHROPIC_API_KEY` is enough to measure on a Pro or Agency account. Tested on made-up replies only; no real call has been made. Next: run `scripts/live_smoke.py claude`, then measure one real site and check every answer by hand. An optional second key (`ANTHROPIC_API_KEY_2`), takes over when Anthropic refuses the first (D-112).

**Tested by hand, 23 to 24 December 2026, by Raja Tayyab on a local computer with the main database:**

| Test | Result |
|---|---|
| Sign up, confirm and sign in | Passed. The account started a 14-day Starter trial, which no longer exists (D-138) |
| Set up a brand and scan its real website | Passed: the scan finished in 54 seconds without an error; it stored 1 page |
| GitHub accepts the App's ID and private key | Passed: contents and pull requests (write), metadata (read), no events |
| Connect GitHub in Settings, then choose a repository | Passed: Kyro shows "Pull requests go to kyro-geo/test" after a reload |
| Google accepts the client ID, secret and redirect address | Passed; a wrong redirect address is refused |
| Connect Google in Settings with a test user | Passed: "Google is connected" |
| Choose a Search Console site and a GA4 property | **Not possible yet:** the connected Google account has none, so both lists are empty |
| Buy a plan with a Stripe test card (27 December 2026, live site) | Passed after a fix: the payment went through, but the plan stayed on Starter because the webhook had an old address. Kyro now reads the payment on return, and the plan is Pro (D-134) |
| Buy a plan in Safepay's sandbox | **Not run:** the checkout page opens, no purchase has been completed |
| Open a pull request from Kyro | **Not run:** the rewrites need `ANTHROPIC_API_KEY` (set since then, not used yet), and the brand's site must be the one in the repository |

The exit checks of Phases 4 and 6 therefore stay open. Entries below that call the Google client or the GitHub App missing predate this.

**Phase 14 (pilot and proof) is built as far as it can go without its inputs** (#127 to #131, D-103). The pilot itself has **not** run: no engine key, no pilot business and no labeller exist yet. Its exit check, "`docs/EVALUATION.md` complete; margins inside targets, or a pricing proposal in `QUESTIONS.md`", is **not passed**: `docs/EVALUATION.md` lists all 12 evaluations at their real status, but margins need measured costs. `v0.14.0` and `v1.0.0` are not tagged. See the Phase 14 log below.

**The launch line (Phase 9) is still NOT met**; the status is in `docs/LAUNCH_CHECKLIST.md`. The exit checks of Phases 1, 3, 4, 5 and 6 are still open: do not tag `v0.1.0`, `v0.3.0`, `v0.4.0`, `v0.5.0` or `v0.6.0` until they pass.

The exact next task: **run the pilot with `docs/runbooks/pilot.md`, in a new session, once the team has supplied the engine keys and budget (Q-006, Q-021), set up the main database (Q-006) and named the pilot businesses and labellers (Q-009).** Start with `docs/runbooks/main-db-and-keys.md` (set up the main database, get the keys), then section 2 of the pilot runbook (enrolment). Before the first owner signs up, run the read-only access check on the main database (`scripts/check_access.py`, D-106) and see `access check: no problems`. The pilot also runs the open exit checks of Phases 1, 3, 4, 5 and 6 (steps below).

Until then, everything the team must supply or decide is in one ordered list: `docs/TEAM_ACTIONS.md`.

### The Phase 9 exit check

"Launch line met: ready for first paying customers." Status: **NOT met.**

The Phase 9 deliverables are built and tested on fixtures:
- **Public pages:** landing, pricing, Documentation, blog, and the Terms, Privacy, Refund and Cookie drafts.
- **Email:** the weekly email, with one-click unsubscribe and bounce handling.
- **Settings:** the Notifications tab.

The launch line is still not met, for these reasons:
- **Legal pages:** drafts only (Q-010, Q-004).
- **Payments:** test mode only (Q-004, Q-016, Q-017).
- **Measurement:** no engine has been called with a real key, so probing, AI Queries, the Accuracy Check and competitors are blocked (Q-006).
- **Google data:** blocked (Q-015).
- **Email:** nothing is sent until Q-019.
- **Backups, the pilot and the evaluations:** not done (Q-006, Q-009).
- **Accounts:** password reset and Turnstile are built (D-113); the Turnstile keys are missing, so the check is off (D-133; `docs/TEAM_ACTIONS.md`, item 0).

### The Phase 8 exit check

"Webhook replay and double-delivery tests pass; prorations are correct." Status: **passes on recorded fixtures.**

- **Replay and double delivery:** `supabase/tests/test_webhooks.py` (18 tests). A replayed event changes nothing. Two deliveries at the same moment apply once. A failed event changes nothing and applies on the retry. The same id with other content is never applied. A bad signature is refused. The Stripe event handlers (`test_stripe_events.py`, 23 tests) and the Safepay handler (`test_safepay.py`) each replay their events. Billing emails are queued once per invoice or period, even on replay (`test_billing_emails.py`).
- **Prorations, USD:** Stripe computes the amounts. Kyro's part is tested in `test_billing_api.py` (24 tests): an upgrade asks for `always_invoice` and charges at once; a declined payment leaves the plan unchanged; a downgrade asks for no proration and waits for the next period; an upgrade over a scheduled downgrade first restores the paid price. Stripe's own amounts are **not yet seen** in test mode, because the test-mode products and prices do not exist yet (Q-016).
- **Prorations, PKR:** Kyro computes them (prepaid periods, D-075). `test_safepay.py` checks the formula against a hand-worked table: the price difference times the time left over one period's length, rounded up to whole rupees. A stale upgrade order buys nothing.

### The Phase 7 exit check

"Fixture verdicts match a hand calculation; 'Too early' is shown under 3 snapshots." Status: **passes.**

- **Hand calculation:** `docs/results_hand_calculation.md` works six fixtures by hand. `apps/api/tests/test_verdict.py` checks each number, including the SRS fixture (Helped, band +3.0 to +57.0 points; Unclear at T = 2). Fixture 1 also runs through the weekly job from stored probe runs, which stores Helped with band 0.44214 to 1.21064 (`supabase/tests/test_outcomes.py`). The screen shows it as +83 pts, band +44 to +121 (`apps/web/tests/results.test.tsx` and the browser check).
- **Too early:** 0, 1 and 2 snapshots give Too early with no band in the unit tests and through the job, and the screen draws no number for it.
- **Not yet shown:** verdicts on real engine answers. No real answer has been measured yet (Q-006), so the method has run only on fixtures and on the simulation in `eval/w01_verdict.py`. That simulation uses a modelled process, not real data. Evaluation 11 (the held-out study on pilot sites) is in Phase 14.

### The Phase 6 exit check

"Fact-guard catch rate and schema validity meet their targets, and the pull request never touches the default branch." Status:

- **Fact-guard catch rate (evaluation 3):** met on the original cases, **not met on held-out cases** (D-107). Original: catch rate 1.000 on 95 planted cases (target at least 0.95); false alarms 0.071 on 42 clean cases (target at most 0.10); no planted fact in an accepted edit. Held-out set 2, written after the last change and never used to tune it: catch 0.917, false alarms 0.479, and 4 planted qualifiers in accepted edits (`eval/reports/factguard.md`, `uv run python -m eval.harness factguard`). The guard is code, so this is its real behaviour. The writing model itself has not run with a real key (Q-006), so its own rate of unsupported claims is not measured yet.
- **Schema validity (evaluation 6):** met. 28 of 28 generated JSON-LD blocks pass the schema.org type check (`eval/reports/jsonld.md`).
- **The pull request never touches the default branch:** shown on a recorded fake of GitHub's API (`apps/api/tests/test_github.py`): the default branch's head never changes, every write checks for a `kyro/` branch, and merge endpoints are refused in the client. Not yet on a real repository. The GitHub App is registered and connected to a test repository (24 December 2026), but no pull request has been opened.

Steps (the GitHub App is registered since 24 December 2026; Q-006: `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`; permissions contents and pull requests only):

1. Create a throwaway test repository holding one HTML page whose text Kyro has crawled, and note the default branch's head commit.
2. In Kyro, connect GitHub for that repository, accept one rewrite edit, prepare the fixed page and open the pull request.
3. Check on GitHub: the pull request comes from `kyro/change-<id>` into the default branch, its diff holds only the accepted edits, the default branch's head is unchanged, and nothing was merged. Open it a second time: no second branch, commit or pull request.
4. If all hold, mark FT-18 "Passing" on a real repository in `TEST_STATUS.md`, Phase 6 done, and tag `v0.6.0`.

### The Phase 5 exit check

"The FT-102 fixture passes; values trace to stored answers." Status:

- **FT-102 fixture:** passes on made-up stored answers (`apps/api/tests/test_sov.py`, `supabase/tests/test_share_of_voice.py`). The screen shows 24%, "+8 pts, within noise", #2 of 4 within noise, and leader 28%. The SRS's "▲ 8 pts" cannot be called with overlapping bands, so it carries the "within noise" label (D-055, SC-32).
- **Values trace to stored answers:** every Share of Voice row stores k, n, the questions, the engines and the last answer counted. Where they win lists the stored answers behind each question. Not yet shown on real engine answers, because no engine has been called (Q-006).

Steps, when the keys exist:

1. Run the Phase 3 exit check (one real week on 3 sites).
2. On one of those sites, add two real competitors and let their sites be read.
3. After the week ends, open Competitors. For two questions in Where they win, open the stored answers in AI Queries and check that the competitor is named and the owner is not. Recount one week's k and n by hand from AI Queries and compare it with the Table view.
4. If both hold, mark FT-102 "Passing" on real answers in `TEST_STATUS.md`, Phase 5 done, and tag `v0.5.0`.

### The Phase 4 exit check

"Matches the Google interfaces on a test property." It needs, by name only (Q-015):

1. A Google Cloud project with the Google Analytics Data API, the Google Analytics Admin API and the Search Console API enabled.
2. A web OAuth client with the redirect `<SITE_URL>/settings/google/callback`, stored as `GOOGLE_DATA_CLIENT_ID` and `GOOGLE_DATA_CLIENT_SECRET`, and `SITE_URL` set.
3. `GOOGLE_TOKEN_KEYS`, made with `uv run python scripts/new_token_key.py`, stored only in `.env` and the secret manager.
4. A test Google account added as a test user, with a GA4 property and a Search Console site that have some traffic.

Steps, when they are there:

1. Start the stack as for Phase 1, create a Starter account (trial) and a brand.
2. Settings > Connections > Connect Google; consent with the test account; choose the property and the site.
3. Wait for the import (or run the `import_google` task), then compare, for the same 30 days: AI visits, total sessions and channels with GA4's Traffic acquisition report; clicks, impressions and countries with Search Console's Performance report (final data only, Pacific dates). Record any difference and its cause here.
4. Revoke Kyro at myaccount.google.com/permissions; the next import must show Reconnect and keep the history. Reconnect, then Disconnect with and without deleting the data.
5. If all match, mark IT-10 passed in `TEST_STATUS.md`, Phase 4 done, and tag `v0.4.0`.

The app stays in Google's "Testing" status until Google verifies it, so its refresh tokens expire after 7 days: fine for the check, not for customers.

### The Phase 3 exit check

It needs:

1. The four API keys, from accounts with a monthly limit: `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY` and `ANTHROPIC_API_KEY`. Put them in `.env` on the development computer and, for the nightly live smoke test, in GitHub Actions secrets under the same names. Never paste them in chat.
2. Labelled data, following `eval/labels/README.md`: 100 answers for evaluation 1, 50 claims with two labellers for evaluation 2, and 30 questions compared by hand with the consumer apps for evaluation 8.
3. Then:
   - run the Phase 1 exit check below on 3 real sites;
   - run one week of measurement and `make eval` (evaluations 1, 2, 7 and 8);
   - record the cost per probe from `llm_calls`;
   - fill in `docs/EVALUATION.md`.

   The exit check passes when parser and accuracy meet their targets, repeatability is measured and the cost per probe is recorded.

Open questions for the team: Q-014 (whether Perplexity answers may be shared across customers), Q-009 (pilot sites), and the older Q-001, Q-002 and Q-012.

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
| ~~A Supabase project on Postgres 17~~ Done 19 December 2026: project `ejxjhtiklavwxkgxjtau` (eu-west-2) exists and all 25 migrations are applied with `scripts/migrate.py` through the session pooler (port 5432). Keys are in `.env` only | staging | — |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, then `GOOGLE_SIGN_IN_ENABLED=true` and `GITHUB_SIGN_IN_ENABLED=true`. Callback URL for both apps: `<SUPABASE_URL>/auth/v1/callback` (D-036) | Google and GitHub sign-in | Email sign-in only; the buttons stay hidden |
| A sending domain and `RESEND_API_KEY` | emails to real addresses | A local mailbox |
| `RESEND_API_KEY` for the team's alert emails (spend cap, provider pause) | alerts by email | Alerts are shown in the admin console only |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | bot protection at sign-up | No bot protection: do not open sign-up to the public |
| ~~Vercel~~ Done 19 December 2026: the frontend (`apps/web`, root directory `apps/web`, Node 24) is deployed on Vercel with `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SITE_URL`. The backend (API, worker, beat, Redis) runs locally only for now, so `API_URL` is not set on Vercel and screens that need the API do not work there. Still needed: a server for the backend (Hetzner or Azure for Students) and `SENTRY_DSN` | a staging site | Frontend hosted; backend local only |

Urgent questions: the submission date (Q-001), protection of `main` (Q-002), and the reading of OpenAI's terms (Q-012).

## Status of modules

Values: **not started**, **demo-ready**, **launch-ready**.

| Module | Status | First phase | Complete in |
|---|---|---|---|
| M1 Web Crawler | demo-ready: up to the plan's page cap, without a browser for JavaScript pages (K-09 open) | 1 | 3 |
| M2 Query Simulator (measurement) | demo-ready on recorded answers: four engine adapters, weekly schedule with re-runs, shared cache (off), AI Queries, spot-checks, Accuracy Check, Website Scan. Never run with a real key | 1 | 3 |
| M3 Competitor Intelligence | demo-ready on made-up answers: chips with the plan counter, suggestions from answers, competitor crawl, Share of Voice with 95% bands and the 8-week trend, Where they win, topic gaps, Optimize routing, shared statuses, refresh, new competitor pages from a daily sitemap diff with an alert email. Keyword tables built on recorded provider fixtures; off until DataForSEO and Serper are approved (Q-023) | 5 | 12 |
| M4 Content Optimizer (Improve Pages) | demo-ready on recorded model answers: diagnosis and Fix first (free), evidence store and context packs, rewrite with the fact guard and key-point check, reserve and charge on delivery, JSON-LD, change sets with the stale-edit check, text, HTML and Word export, GitHub pull requests (off until the App exists), applied detection, the Measure tab, the screen. FAQ pairs and heading suggestions by the model are open | 6 | 7 |
| M5 Blog Writer | demo-ready on recorded model replies: topics, the free brief, metered generation (3 credits, charged on delivery) with the fact guard on every passage, Write my own with free checks, the editor with versions, SEO, Schema, Links and Checks, Suggest metadata (1 credit), copy, downloads and the Pro pull request, detection of the published article and before/after verification. Needs `ANTHROPIC_API_KEY` for real articles (Q-021) | 10 | 10 |
| M6 Page Builder | demo-ready on recorded model replies: patterns from tracked questions, the template with marked placeholders, CSV rows with validation, free quality checks calibrated by evaluation 9, the estimate, metered generation (2 credits a page, charged on delivery) with the fact guard on every passage, the preview with counters, the ZIP with checked JSON-LD, verification by slug pattern, the screen. Needs `ANTHROPIC_API_KEY` for real pages (Q-024); the batch pull request is not built | 13 | 13 |
| M7 Off-Site | demo-ready on made-up answers: citation gaps, listing workspace, Reddit panel from citations only, reply workspace, reviews, weekly changes, caps (Phase 11) | 11 | 11 |
| M8 Reports and Analysis | demo-ready on fixtures: dashboard with Google cards and graphs (recorded GA4 and Search Console data) and the "Did the changes work?" card; Results with held-out verdicts; the before/after report in the Measure tab. Weekly email built (Phase 9, D-084; sends nothing until Q-019). PDF report from a print page, white label on Agency (D-097); score-change and usage alerts (D-098). The assistant is not started | 1 | 14 |
| M9 Public site | demo-ready: landing, pricing from the plans configuration, 20 Documentation pages, 9 Learn GEO articles, four legal drafts (to be reviewed, Q-010), friendly 404; not indexed until `PUBLIC_INDEXING=true` | 9 | 9 |
| M10 Accounts, plans and billing | demo-ready in Stripe test mode: entitlements with 402, the credit ledger, spend caps, Stripe Checkout, upgrade, downgrade, cancel, top-ups and extra questions, invoices, billing emails (off until Q-019), Plan & billing and Usage tabs, export and account deletion, retention (counting only); Safepay's sandbox checkout opens and is confirmed on return (D-109), with no completed sandbox payment yet; Google and GitHub sign-in built but off; Agency brands with the switcher, Settings > Brands and pooled questions and credits | 1 | 12 |
| Admin console | demo-ready: users, spend, provider health, failed jobs with retry, alerts, flags, credit grants, audit log | 2 | 9 |

## Status of phases

| Phase | Status |
|---|---|
| 0a Plan and documents | done on 17 December 2026 |
| 0b Scaffold and CI | done on 17 December 2026, except staging (Q-006) |
| 0c Schema and Row Level Security | done on 17 December 2026, except the hosted project (Q-006) |
| 1 Thin slice | built on 17 December 2026; exit check open (key and sites missing) |
| 2 Foundations | done on 17 December 2026, `v0.2.0`; Phase 1's exit check is still open (D-032) |
| 3 Measurement core | built on 18 December 2026 (#32 to #44); exit check open (keys and labels missing) |
| 4 Google data | built on 18 December 2026 (#46 to #53); exit check open (Google client connected on 24 December 2026; a test property with data is missing, Q-015) |
| 5 Competitors | built on 18 December 2026 (#54 to #58); exit check open (no real engine answers yet) |
| 6 Improve Pages | built on 18 to 19 December 2026 (#60 to #70); exit check open (GitHub App connected on 24 December 2026; no real pull request yet, Q-006) |
| 7 Results | done on 22 December 2026 (#76 to #80), `v0.7.0`; exit check passes on fixtures. Started before the earlier exit checks passed (D-069) |
| 8 Billing and account | done on 22 December 2026 (#84 to #89), `v0.8.0`; exit check passes on recorded fixtures; test mode only. Started before the earlier exit checks passed (D-073) |
| 9 Public site, email, legal | built on 23 December 2026 (#91 to #95), `v0.9.0`; the exit check "Launch line met" is NOT met (see above). Started before the earlier exit checks passed (D-081) |
| 10 Blog Writer | built on 23 December 2026 (#97 to #104), `v0.10.0`; exit check passes on fixtures (catch rate on articles 0.981; credit charging tested). Started before the launch line and earlier exit checks (D-085) |
| 11 Off-Site | built on 23 December 2026 (#105 to #110), `v0.11.0`; exit check passes. Started before the launch line and earlier exit checks (D-089) |
| 12 Keywords, alerts, Agency | built on 23 December 2026 (#112 to #118), `v0.12.0`; exit check passes; keyword providers off until Q-023. Started before the launch line and earlier exit checks (D-099) |
| 13 Page Builder | built on 23 December 2026 (#120 to #126), `v0.13.0`; exit check passes on labelled made-up pages; re-calibration on real pages waits for Q-009. Started before the launch line and earlier exit checks (D-100) |
| 14 Pilot and proof | built on 23 December 2026 (#127 to #131) without its inputs (D-103); the pilot has not run and the exit check is NOT passed |

## Session log

### The live setup, 26 to 27 December 2026

- **Backend for the live site (D-140):** the API, the worker and Redis run on a team computer, and an ngrok tunnel gives the API its public address. How to start it: `docs/runbooks/run-the-backend.md`.
- **Public header:** a signed-in person who opens the landing page sees "Dashboard", not "Sign in" (`e7775b2`).
- **Sign-up opened** without the Turnstile check (`95288c2`, D-133).
- **Emailed links** opened `localhost`. Cause: the Site URL and the redirect list in Supabase. Corrected by the team and tested again.
- **Payments:** a paid Pro plan stayed on Starter, and every plan button led to the same sign-up. Both fixed (`d6bc635`, D-134).
- **By the team:** the blog (#160 to #162, D-135 to D-137), no free trial (#163, #164, D-138) and history shown by plan (D-139).
- **Next task:** see one real Stripe webhook arrive, complete one Safepay sandbox payment, then the pilot as above.

### After Phase 14, 23 December 2026

Four follow-up tasks on `main`, with no paid or live API called and no database but the local Docker ones touched. No release tagged.

**Settings check (task 1).** The API's and the worker's settings load from this computer's `.env` with no line python-dotenv cannot parse. `DATABASE_URL`, `REDIS_URL` and Celery's broker and result backend all name loopback hosts. But nothing stopped a local API or worker from using a hosted address, so **#133 (D-105)** makes the settings refuse, while `ENVIRONMENT` is `local`, any database or Redis host that is not loopback (or `db`/`redis` inside Compose), unless `ALLOW_REMOTE_DATABASE_HOST` or `ALLOW_REMOTE_REDIS_HOST` in the process environment names that exact host. The independent review found a Redis failover list (`a;b`) that got past the first version; fixed before merging.

**Staging access check (task 2).** **#134 (D-106):** `uv run python scripts/check_access.py` checks Row Level Security and access in a read-only session and says how many migrations are applied, behind the D-104 opt-in. On the local development database: 39 of 40 applied, no access problem.

**Fact guard (task 3).** **#136 (D-107).** Root causes of the two article false alarms: review5 was a bug (a qualifier moved to the front of a sentence was lost), now fixed; review4 adds "same-day" and "from home", which the evidence lacks, so its label is in doubt (Q-025) and was not changed. Old set after the fix: edits catch 1.000, false alarms 0.071 (was 0.095); articles catch 0.981 (unchanged), false alarms 0.077 (was 0.154). Two held-out sets of 96 cases, written by an AI reviewer that did not see the code: on set 2 (never used to change anything) edits catch 0.917 and false alarms 0.479, articles catch 0.938 and false alarms 1.000, the same before and after the fix. **The guard meets its targets only on the cases it was built against.** The independent review found two leaks in earlier versions of the fix (a qualifier of one price reaching the next); both were fixed before merging.

**Checklist (task 4).** **#135:** `docs/runbooks/staging-and-keys.md`, linked from `docs/TEAM_ACTIONS.md`, checked against each provider's documentation on 23 December 2026.

**Next task:** unchanged (the pilot, above). The fact guard's held-out misses are the top engineering follow-up (`BACKLOG.md`, "After Phase 14").

### Phase 14, 23 December 2026

Started without the pilot's inputs, on the team's decision (D-103): no engine key (Q-006, Q-021), no pilot business or labeller (Q-009). No paid or live API was called, locally or in CI. No database other than the local Docker ones was touched.

**What now works for a real user:** nothing new to measure, because no engine runs. Two fixes reach owners directly:
- Urdu text typed with the zero-width non-joiner is no longer refused as "not plain text" in brand names, questions, drafts and edits, and exports and the weekly email keep it (#129).
- When an Off-Site draft limit is hit under the account lock, the refusal now carries `draft_limit` or `reddit_daily_limit`, not `limit_reached` (#129).

**What is ready for the pilot:**
- **The database guard (#127, D-104).** The database tests, the migration check, `migrate.py`, `grant_admin.py` and the evaluation exports refuse any host that is not local unless `ALLOW_REMOTE_DATABASE_HOST` names it for one command. The database tests ignore the opt-in. Found because this computer's `.env` points at the hosted Supabase project and the old check let it through.
- **The pilot runbook (#128):** `docs/runbooks/pilot.md`, from staging set-up and enrolment to the weekly routine, labelling and the end of the pilot.
- **Evaluation 10 (#128):** `eval/export_pilot.py` and `harness.py costs`: cost per account per 30 days by plan from `llm_calls`, the estimated payment fee and margin, side by side with the CLAUDE.md Section 11 estimates, and a breakdown by purpose and exact model. "Not run" until 7 days of calls exist.
- **Evaluation 12 (#128):** `harness.py ttfv`: p50 and p90 minutes from URL to readiness and to the first measured snapshot; brands without a snapshot count as not reached. "Not run" until 10 real sign-ups exist.
- **Documents (#130, #131):** `docs/EVALUATION.md` (all 12 evaluations), `docs/TEAM_ACTIONS.md` (one ordered list from every open question), the launch checklist, the README and the CHANGELOG.

**Exit check:** "`docs/EVALUATION.md` complete; margins inside targets, or a pricing proposal in `QUESTIONS.md`". Status: **not passed.**
- Evaluations 1, 2, 7, 8, 10, 11 and 12: **not run**, each with its reason.
- Evaluations 3, 4, 5, 6 and 9: **fixture only**. Evaluation 3 meets its targets on edits; on articles its false-alarm rate is 0.154 against a target of at most 0.10, which is reported as not met.
- Margins: not measured, so no pricing proposal is made on estimates alone.

**Tests:**
- New: `apps/api/tests/test_dbguard.py` (30), `scripts/tests/test_local_database_only.py` (5), `eval/tests/test_pilot.py` (9), `apps/api/tests/test_plain_text.py` (8), `supabase/tests/test_export_pilot.py`, a refusal-code test in `test_entitlements.py`, and two Sources tests in `test_weekly_email.py`.
- No SRS test changed status (`TEST_STATUS.md`).
- Locally: `uv run pytest` and the full database suite (947 tests) passed against the local test database only. CI is green on every pull request. The Vercel preview is rate-limited ("retry in 24 hours"); that is not a CI check.

**Independent review** of #127 (the database guard), by a subagent that did not write the code: **no blocking problem.** It checked URL forms, libpq redirects (`hostaddr`, `service`, `PGHOSTADDR`), the opt-in, ordering before every connect and secret leaks. Its two non-blocking notes (a URI inside `dbname`; the unguarded API and worker) were acted on in the same pull request.

**Found in passing:**
- A hosted Supabase project has existed since 19 December 2026 with the first 25 of the 40 migrations applied; it is not yet a working staging (`docs/TEAM_ACTIONS.md`, item 2).
- The settings loader warns that it cannot parse several lines of the local `.env` (`docs/TEAM_ACTIONS.md`, item 25). The file was not read.

**Decisions:** D-103, D-104. **Questions:** updates under Q-009 and Q-024. **SRS changes:** none.

**Measured costs:** none. No paid call was made.

**Known gaps** (in `BACKLOG.md`, Phase 14): the staging access check; evaluation 4's per-run shares and jump alert; evaluation 5's real-site corpus; the pilot itself.

**Pull requests**, each merged with green checks:
- https://github.com/kyro-geo/Kyro/pull/127 (database guard, D-103, D-104)
- https://github.com/kyro-geo/Kyro/pull/128 (pilot runbook, evaluations 10 and 12)
- https://github.com/kyro-geo/Kyro/pull/129 (Urdu joiners, refusal codes, weekly email Sources test)
- https://github.com/kyro-geo/Kyro/pull/130 (EVALUATION, TEAM_ACTIONS, launch checklist)
- https://github.com/kyro-geo/Kyro/pull/131 (README, CHANGELOG)
- the pull request with this entry

**Release:** none. `v0.14.0` waits for the pilot.

**Next task:** run the pilot (see "Next task" at the top).

### Phase 13, 23 December 2026

Started before the launch line and the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-100). No paid API was called: the writer is tested on recorded replies built from each request.

**What now works for a real user**, on a local computer, on made-up data:
- **Patterns (#120):** repeating tracked questions ("dentist in Lahore / Karachi / Multan") become patterns with one or two variables. Each pattern has a priority, the site's existing pages for it, and a status. Free sees the lock page; Starter sees the list with the template locked (D-101).
- **Template and rows (#121):** Kyro drafts an editable template with marked `{{ city }}` placeholders and nothing else. Rendering is sandboxed and escaped. Rows come as CSV. Rows that are duplicates, have no real facts, change only a name, or are unticked places are rejected before any credit is used. The estimate shows pages × 2 credits and the plan's batch size.
- **Quality checks (#122):** free checks in the worker: similarity to the most similar page, unique share and unique facts, plus address collisions, with the warning about thin pages. Evaluation 9 calibrates the thresholds (D-102).
- **Generation (#123):** credits are reserved per page and charged only for pages whose opening passes the fact guard against that row's own facts. A failure releases everything. A retry or a same-key race reserves once, and a crashed job never leaves a batch stuck.
- **Output (#124):** the preview with meta and social title and description and their counters; one ZIP with HTML and text per page, the addresses, a sitemap snippet, a hub page and a README of what to fix. FAQPage and LocalBusiness are built only from real data and checked. Colliding addresses refuse the whole ZIP.
- **Verification (#125):** after a crawl, downloaded pages are found by their slug pattern ("Applied detected"); the owner confirms (Done); the weekly job sets Verified only when the pattern's questions are mentioned more often with the bands apart, after two weekly snapshots.
- **The screen (#126):** `/page-builder` with the patterns, template, data, rows, estimate, checks, preview, download and verification, in both themes and at 360 px.

**Exit check: "Thresholds calibrated on labelled sets".** Status: **passes.**
- `eval/labels/page_builder.json`: 6 made-up batches, 48 pages labelled good or thin, with reasons. The report is `eval/reports/page_builder.md` (`uv run python -m eval.harness page_builder`).
- Comparing the text that changes per page gives held-out accuracy 0.812, balanced 0.795, 0 good pages flagged and 13 of 22 thin pages flagged. Whole-page similarity does worse (0.729). A grid search fits better in-sample but does worse held out (balanced 0.748), so the starting values stay, now as calibrated values in configuration (D-102).
- **Not shown:** the thresholds on real pages. The labels are made up; re-calibration on pilot pages waits for Q-009 (Q-024).

**Tests:**
- FT-20, FT-41, FT-68, FT-69, FT-70, FT-87 and FT-103 now pass; FT-40 passes in part.
- New suites:
  - DB: `test_pb_patterns`, `test_pb_batches`, `test_pb_checks`, `test_pb_generation`, `test_pb_output`, `test_pb_live`.
  - API: `test_pb_patterns`, `test_pb_template_rows`, `test_pb_quality`.
  - Eval: `test_page_builder_eval`.
  - Web: `tests/page-builder.test.tsx`.
  - Browser: the Starter check in `e2e/first-value.spec.ts`, in light, dark and at 360 px.
- CI is green on every pull request. The Vercel preview is rate-limited ("retry in 24 hours"); that is a preview deploy limit, not a CI check.

**Independent review** of #123 (credit charging), by a subagent that did not write the code:
- First pass, two blocking problems:
  - a batch stayed "generating" for ever after a worker crash or when the worker had no key;
  - a same-key double submit released the winner's hold.
- Both are fixed, with tests. The re-review found no blocking problem.
- Non-blocking notes are in `BACKLOG.md` and D-101: Agency answers 429 above its batch size, and `save` now charges the real row count.

**Also fixed:** `template.fill(html=True)` escaped only the values. It now escapes the owner's fixed text too, so no template can put markup into an exported page.

**Decisions:** D-100 to D-102. **SRS changes:** SC-42, SC-43. **Questions:** Q-024.

**Measured costs:** none, because no paid call was made. The expected cost is about one writing call per five pages, about $0.006 a page, against 2 credits (D-101). Every call goes through the spend guard and `llm_calls`.

**Known gaps** (in `BACKLOG.md`):
- the batch pull request (FR-6.6);
- fact-overlap and generic-claim checks;
- re-calibration on real pages;
- editing metadata in the preview;
- analytics events;
- matching a live page by its text as well as its address.

**The launch line is not met** (see Phase 9).

**Next task:** Phase 14 (pilot and proof), in a new session, once Q-006 and Q-009 are answered; until then, the launch-line questions above.

### Phase 12, 23 December 2026

Started before the launch line and the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-099). No paid API was called: DataForSEO and Serper are tested on recorded fixtures only.

**What now works for a real user**, on a local computer, on made-up data:

- **Agency brands (#112, #114):** up to 5 brands from the plans table; a brand switcher in the top bar; Settings > Brands lists each brand with its status and deletes one only after the domain is typed. Adding a brand goes through setup without replacing the current one. Questions (75) and credits (200) are one pool for the account, enforced on the server under the account lock. Row Level Security is by brand ownership.
- **Keyword data adapters (#113):** DataForSEO (Labs "Ranked Keywords") and Serper (Google top 10) behind `DATAFORSEO_ENABLED` and `SERPER_ENABLED`, off by default, with contract tests on recorded responses and cost logging in `llm_calls` (D-094).
- **Keyword tables (#115):** a weekly fetch, cached 7 days, for the brand and its competitors; Keyword opportunities (competitors in the top 20 where the brand is not), Keyword improvement (Search Console queries where the brand is weak), Top 20 and Top 10 tabs, search, and Optimize, which routes a keyword to Improve Pages. Every volume says "(estimate)" with its source and date; with the provider off the tables say "Not available yet" and show no number. Starter sees 10 rows (D-095).
- **New competitor pages (#116):** a daily sitemap read per competitor (robots-aware, SSRF-safe, size-capped); new pages since the first read are listed on Pro and Agency, with an alert email and its own unsubscribe. The first read is a baseline and alerts nothing (D-096).
- **PDF report (#117):** `/report` shows the dashboard on a print page with every engine's Measured Score and 95% range; "Save as PDF" uses the browser. Starter and above; white label (no Kyro name) on Agency; a white-label request on another plan gets the standard report with a note (D-097).
- **Alerts (#118):** an email when an engine's Measured Score for an ended week moves outside the band of the week before (BR-10), naming a model change; an email at 80% of a monthly allowance (credits, spot-checks, Off-Site drafts). Each has a switch in Settings > Notifications and a one-click unsubscribe (D-098). Nothing is sent until Q-019.

**Exit check: "Pooled-limit tests; estimates labelled".** Status: **passes.**
- **Pooled limits:** `supabase/tests/test_agency.py` (`test_questions_are_one_pool_across_brands`, `test_two_brands_cannot_fill_the_pool_at_the_same_moment`, `test_credits_are_one_pool_across_brands`), with `test_plan_limits.py` and `test_ledger.py`. FT-100 and FT-113 pass.
- **Estimates labelled:** `supabase/tests/test_keywords.py` (the API says `estimate: true` with its source and date when the provider is on, and returns no number when it is off), `apps/web/tests/competitors.test.tsx` ("Volume (estimate)", the empty states). FT-79 passes.
- **Not shown:** keyword rows from the real providers. They wait for the team's approval (Q-023).

**Tests:**
- FT-12 (the email part), FT-16, FT-44, FT-79, FT-100 and FT-113 now pass.
- New suites: `test_agency`, `test_keywords`, `test_new_pages`, `test_report`, `test_alerts` (DB); `test_sitemaps`, `test_keyword_providers` (API); `e2e/agency.spec.ts` (browser, with the white-label report).
- The full DB suite passes locally (913 tests); CI is green on every pull request. The Vercel preview was rate-limited on #117 and #118 ("retry in 24 hours"); that is a preview deploy limit, not a CI check.

**Independent reviews,** by subagents that did not write the code:
- **#112 (Agency, pooled limits):** no blocking problem; two follow-ups in `BACKLOG.md` (Google tokens on archived brands, a probe saving for a deleted brand).
- **#116 (new competitor pages, crawler network use):** blocking: an empty batch insert, and the email queued after the loop instead of in each competitor's transaction. Both fixed; the re-review found no blocking problem.
- #117 and #118 only read entitlements and the ledger, so they are not high-risk work under Section 10.

**Decisions:** D-093 to D-099.

**Measured costs:** none. No paid call was made; keyword fetches log their cost in `llm_calls` once the providers are on (Q-023 has the published prices).

**Known gaps** (in `BACKLOG.md`):
- keyword rows need DataForSEO and Serper approval (Q-023);
- "A fix verified" and "A broken connection" alerts are not built;
- the PDF is saved by the browser, so its page breaks depend on the browser;
- the two Agency follow-ups from the review of #112, and the two from #116.

**The launch line is not met** (see Phase 9).

**Next task:** Phase 13 (Page Builder), in a new session, starting from this file.

### Phase 11, 23 December 2026

Started before the launch line and the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-089). No paid API was called; Off-Site makes no external call at all.

**What now works for a real user**, on a local computer, on made-up stored answers:

- **Citation gaps (#105):** directories, review sites, media and video cited for other businesses in the latest week and never with the brand, each with "cited for", the questions and engines behind it, and a priority. Free sees the top 3; drafting is locked. Statuses: Open, In progress, Done; Verified only by the system.
- **Listing workspace (#106):** listing text or an outreach note, built from the brand's own evidence with typed placeholders, on the owner's click. Live checks: facts (the fact guard), claims (#1, best, award, guaranteed and similar), placeholders. Edits are re-checked for free. Copy, Copy anyway, Open source page; no submit action.
- **Reddit panel (#107):** threads and communities only from citations in stored answers, with the Visibility Score (Algorithm 11) and its rule, "cited in x of N answers across e engines", and Mark as posted with the owner's comment link. Votes, comments and thread age are not shown, because Kyro never reads Reddit.
- **No Reddit request, anywhere (#107):** the crawler refuses every Reddit host on every hop, before any connection, and a CI test fails on a Reddit host, client library or dependency in shipped code.
- **Reply workspace (#108):** a reply in English, Roman Urdu or Urdu, from the thread title and question or a pasted comment (used only to pick the owner's facts). The disclosure comes first and names the business; no link; length; not a duplicate. A reply that would repeat an earlier one is refused before counting.
- **Reviews (#109):** platforms only from cited review pages, "Cited in x of N answers", the owner's status (Not started, Requested, Done), and a request in three languages with `[ADD CUSTOMER NAME]` and `[ADD REVIEW LINK]`. Checks: facts, claims, placeholders, nothing offered in return, an honest review and not a good one. No send action.
- **Progress (#110):** the summary strip (gaps open, threads cited, % done or verified), weekly changes (new and lost sources and threads between the last two weeks; "changes appear after the second week" before that), a free Refresh, and the hourly job that sets Verified when a later answer cites the source and names the brand.
- **Caps:** every new draft counts 1 against `offsite_drafts_month` (30, 150, 500 from the plans table) under the account lock, in the transaction that saves it; Reddit replies also count against 5 a day per brand. The same draft again counts nothing. No credits are used.
- **The screen:** both themes and 360 px in the e2e test (`e2e/first-value.spec.ts`, Off-Site step).

**Exit check: "No Reddit fetch anywhere in the code; all draft checks enforced".** Status: **passes.**
- **No Reddit fetch:** `scripts/tests/test_no_reddit_fetch.py` scans `apps`, `packages/shared/src`, `infra`, `scripts`, `supabase` and `.github` (Python, TypeScript, JSON, YAML, TOML, SQL, shell, PowerShell and Dockerfiles) and the Python and npm dependencies and lock files. Only `offsite/sources.py` may name Reddit's domains, to classify a cited address, and it may import nothing that makes a request. At run time `crawler/network.py` refuses every Reddit host, also after a redirect (`test_network.py`). An independent review found no other HTTP client that takes an address from outside.
- **Draft checks enforced:** every draft, on creation and on every edit, runs its checks on the server and stores them; a draft is "ready" only when every check passes; the screen disables Copy until then and offers "Copy anyway" with the failed checks shown (UC-29). The caps are enforced by the entitlement service (402 with the plan that drafts, 429 for the daily pace). Tests: `test_offsite_drafts`, `test_offsite_replies`, `test_offsite_reviews` (DB and API), the concurrency test at 29 of 30, and the web tests.
- **Not shown:** Off-Site rows on real engine answers. No real answer has been measured yet (Q-006).

**Tests:**
- FT-21, FT-42, FT-43 (reduced to "no Reddit call", D-012), FT-71, FT-72, FT-88, FT-89, FT-90 and FT-104 now pass on made-up answers.
- New suites: `test_offsite`, `test_offsite_drafts`, `test_offsite_reddit`, `test_offsite_replies`, `test_offsite_reviews` and `test_offsite_progress` (DB); `test_offsite_gaps`, `test_offsite_drafting`, `test_offsite_threads`, `test_offsite_replies`, `test_offsite_reviews` and `test_offsite_progress` (API); `test_no_reddit_fetch` (scripts); the Reddit cases of `test_network`; `offsite.test.tsx` (web); the Off-Site step of the e2e test.

**Independent reviews,** by subagents that did not write the code:
- **#106:** no blocking problem; reopening a draft after its gap disappeared, English-only listings, a stronger claims check and a concurrency test.
- **#107:** blocking: a placeholder named a Reddit host and failed the scan. Fixed, with every Reddit host refused and a wider scan.
- **#108:** no blocking problem; the disclosure first and naming the business, a wider link check, a bounded duplicate check, repeats refused before counting.
- **#109:** blocking: the greeting exemption hid the first line, and the review-link exemption was a substring match. Fixed, with wider incentive and honest-review checks.

**Decisions:** D-089 to D-091. SRS changes SC-41 and SC-48.

**Measured costs:** none. Off-Site makes no paid call.

**Known gaps** (in `BACKLOG.md`):
- real rows need real engine answers (Q-006);
- the fact guard's sentence openers in owner text;
- no rate limit on re-checks;
- forums other than Reddit are not shown;
- the Urdu templates need a native speaker's review (Q-022).

**The launch line is not met** (see Phase 9).

**Next task:** Phase 12, in a new session, starting from this file.

### Phase 10, 23 December 2026

Started before the launch line and the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-085). No paid API was called; every model reply is recorded.

**What now works for a real user**, on a local computer, on fixtures:

- **Topics (#97):** lost questions with no page, Competitors' topic gaps and Fix first become Blog Writer topics. Each lists the competitors seen, its priority and its status. Free sees them, view only.
- **Brief (#97):** free. It covers:
  - why the topic matters;
  - an existing page that already covers it (offers Improve Pages instead);
  - up to 5 target questions;
  - format, language (English, Roman Urdu or Urdu) and city;
  - "Facts first", saved as the owner's evidence;
  - the external-sources switch, off by default.
- **Generation (#98):**
  - It reserves the article's credits from `credit_costs` (3), writes with the configured writer, and guards every passage strictly. Unsupported numbers and quotes become placeholders; a passage that is flagged or rejected is left out.
  - Credits are charged only in the transaction that saves the draft, and released on any failure.
  - A daily cap counts failed paid attempts.
- **Drafts (#99):**
  - Write my own, free, with the same checks. The checks only flag; they never change the owner's text.
  - Every save, restore and suggestion is a version.
  - Discard refunds a generated draft that was never exported, at most twice in 30 days (D-087, Q-020).
- **Suggest metadata (#100):** 1 credit. Every field goes through the fact guard. It is charged only when the title and description pass.
- **Output (#101):**
  - copy;
  - Markdown, HTML, text and Word files with the metadata block and a placement hint;
  - a Pro pull request that adds only the article file on a `kyro/` branch, never overwriting a file.
  - Every export is recorded under the draft's lock.
- **Detection and verification (#102):**
  - After every crawl, the article is looked for on the brand's own pages. A pasted address is the fallback: on the brand's site, with robots.txt checked on every hop.
  - The owner confirms, and the topic is Done.
  - The weekly job compares the target questions in the 4 full weeks before and after, on engines measured on both sides, with 95% bands. Higher with bands apart sets Verified; only the system sets it.
- **The screen (#103):**
  - topics table, brief, job status;
  - the Markdown editor with Preview (built from data, never HTML) and autosave;
  - side panel: SEO, Evidence, Schema, Links, Checks, Versions;
  - Use it, with a discard confirmation;
  - "After you publish".
  - Both themes and 360 px, in the e2e test.

**Exit check: "catch rate on articles; credit charging correct".**
- **Catch rate:** evaluation 3 on articles (#104, D-088) catches 0.981 of 105 planted articles (target at least 0.95). It is 0.980 on the 101 whose clean article is delivered. These are assembled from the passage cases plus 10 hand-written article cases.
  - The 2 misses are claims without a number.
  - False alarms are 2 of 13 clean articles (0.154, above the 0.1 target). Both are labels the passage evaluation also counts as false alarms.
  - Passages: unchanged, 1.000 caught and 0.095 false alarms.
  - Not run: real model articles, which need `ANTHROPIC_API_KEY` (Q-021).
- **Credit charging:** reserve, charge on delivery, release on every failure, an idempotent retry and the discard refund are covered by `test_blog_generation.py`, `test_blog_metadata.py` and `test_blog_drafts.py`, all passing.

**Tests:**
- FT-19, FT-39, FT-64 to FT-67, FT-85 and FT-86 now pass.
- New suites: `test_blog_topics`, `test_blog_generation`, `test_blog_drafts`, `test_blog_metadata`, `test_blog_output` and `test_blog_live` (DB); `test_blog_review`, `test_blog_output` and `test_blog_metadata` (API); `blog.test.tsx` (web); the Blog Writer step of `e2e/first-value.spec.ts`.

**Independent reviews,** by subagents that did not write the code:
- **#98:** blocking: flagged passages were kept. Fixed with the strict guard.
- **#99:** the refund cap (D-087), foreign question ids, a repeated discard, and the export race.
- **#100:** the true cost bound, room for thinking tokens, a discard during the call, and format characters.
- **#102:** blocking: verification only ran for brands with an Improve change, and lists and tables were not detected. Fixed; the re-review was OK.

**Decisions:** D-085 to D-088. SRS changes SC-45 to SC-47.

**Measured costs:** none. The cost bounds held by the spend guard:
- article: as in #98;
- Suggest metadata: about $0.14 at most, about $0.02 typical.

**Known gaps** (in `BACKLOG.md`):
- real model articles (Q-021);
- the pull request against a real repository (GitHub App, Q-006);
- the Wilson bands' independence assumption;
- claims without a number;
- Urdu's zero-width non-joiner in `Input.storable`;
- the analytics events.

**The launch line is not met** (see Phase 9).

**Next task:** Phase 11, Off-Site, in a new session, starting from this file: citation gaps and the listing workspace first (CLAUDE.md Section 5).

### Phase 9, 23 December 2026

Started before the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-081). Nothing was sent and no paid API was called.

**What now works for a real user**, on a local computer, on fixtures:

- **Public site (#91, D-082):**
  - a header with Features, Pricing, Resources and About, plus a 360 px menu;
  - a footer with the test-mode and no-guarantee lines, and a friendly 404 page;
  - Terms, Privacy, Refund and Cookie pages that match the code, marked "Draft: to be reviewed by the team", with `[COMPANY LEGAL NAME]` placeholders (Q-010);
  - search engines are kept out until `PUBLIC_INDEXING=true`.
- **Landing and pricing (#92):**
  - the value proposition and a four-step walk-through labelled as a sample, with no invented numbers;
  - every price, limit, trial length and credit cost read from `GET /api/plans`;
  - USD/PKR and Monthly/Yearly toggles;
  - "How credits work", add-ons and the compare-all table;
  - "Analyze my website" carries the address through sign-up and email confirmation into setup (FR-9.3).
- **Documentation and blog (#93):**
  - 19 Documentation pages, with the CVI weights and the re-run band read from the new public `GET /api/method` and labelled "not yet validated";
  - 9 Learn GEO articles, dated when published;
  - features not built yet say "Not available yet".
- **Notifications (#94, D-083):**
  - Settings > Notifications shows the weekly email switch, or its lock on Free;
  - the other alerts are listed as "Not available yet", and billing emails are always on;
  - a notice appears when the address bounced or complained;
  - signed one-click unsubscribe: the link page asks before it changes anything, and the RFC 8058 POST works without signing in.
- **Weekly email (#95, D-084):**
  - sent once per brand after Monday 08:00 in the owner's time zone;
  - the Measured Score per engine with its 95% band, "within noise" unless the bands separate, and "not updated" for an engine with no score;
  - Fix first, Share of Voice, new and lost cited sources, and new verdicts;
  - "No visible change yet" when nothing moved;
  - the plan, the switch and bounces are checked again at send time;
  - permanent bounces and complaints arrive through a signed Resend webhook and stop non-billing mail;
  - the runbook `docs/runbooks/email-domain.md` covers SPF, DKIM, DMARC and the webhook.
- **Launch checklist:** `docs/LAUNCH_CHECKLIST.md` gives the status of every item, with its evidence or its blocker.

**Tests:**
- FT-22 (email part), FT-45, FT-105, FT-118 and BR-T10 now pass. IT-08 is still not written: real delivery needs Q-019, and the score-change alert is not built.
- New suites: `test_notifications.py` (13 tests), `test_weekly_email.py` (19), `test_email_events.py` (11), the export coverage test in `test_account_data.py`, and the web tests `legal`, `landing`, `pricing`, `docs` and `unsubscribe`.
- `e2e/public.spec.ts` has 12 browser tests, with screenshots in light, dark and 360 px.
- The DB suite has 785 tests and the API and worker suite 743, all passing when run alone (two runs at once on the shared test database interfere); vitest has 108.

**Independent reviews,** by subagents that did not write the code:
- **#94 (unsubscribe):**
  - Blocking: the switch was offered before any sender existed. Fixed.
  - Also fixed: a non-ASCII token gave a 500; the export missed the preferences table; a missing key called valid links broken.
- **#95 (sending and the webhook):** nothing blocking. Fixed:
  - a comparison with an old week;
  - a lost email while runs were unfinished;
  - billing emails waiting behind a weekly batch;
  - a late bounce marking a new address (new migration `address_changed_at`).

**Decisions:** D-081 to D-084. SRS changes SC-42 to SC-44.

**Measured costs:** none. CI never calls Resend, Stripe or an engine.

**Known gaps** (in `BACKLOG.md`):
- the legal review (Q-010);
- the free audit for visitors (D-016);
- the assistant and its support tickets (FR-8.5 to FR-8.7);
- alert emails to the team;
- a test fixture for the weekly email's sources section;
- password reset and Turnstile;
- the restore test.

**Pull requests:** #91, #92, #93, #94, #95 and this documents pull request. CI was green on each before its squash merge.

### Phase 8, 22 December 2026

Started before the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-073). Test mode only throughout.

- **What now works for a real user, on a local computer, in Stripe test mode with recorded fixtures:**
  - **Plans and the trial (#84, D-076):** the first brand starts one 14-day Starter trial with no card, once per account, address and domain. On day 15 the account drops to Free, and questions and brands above Free's limits are paused, not deleted. Downgrades pause the newest questions first and archive extra Agency brands.
  - **Stripe (#85, D-074, D-077):** Checkout for a plan, monthly or yearly; upgrades at once with a prorated invoice; downgrades at the next billing date, which can be undone; cancel at period end; top-ups; the extra-questions add-on; the Customer Portal; invoices from stored events; the 7-day grace after a failed payment (BR-52). Every change is applied only from a signed Stripe event, exactly once.
  - **Safepay (#86, D-075):** PKR prepaid periods, upgrades and top-ups through Safepay's v3 API, with signature checks and reversal handling. It is off and labelled unverified until a sandbox payment confirms the docs (Q-017).
  - **Plan & billing and Usage tabs (#87):** the "Test mode: no real payments" banner; USD/PKR and Monthly/Yearly toggles; plan cards priced from the plans configuration; usage meters from the ledger. They were checked in light and dark themes and at 360 px.
  - **Export my data and Delete account (#88, D-078):** the export is one JSON file of the account's own rows, without tokens or vectors. Deletion needs the domain (or the email) typed, cancels every Stripe subscription, and checks with Stripe that none still bills before it deletes anything.
  - **History retention (#88, D-078):** a daily job follows `history_days` and `history_months` (30 days on Free, 6 months on Starter). It only counts until the team allows deleting (Q-018).
  - **Billing emails (#89, D-079):** a receipt, a payment-failed email with the grace end date, and a renewal reminder (7 days before a yearly or prepaid period ends). They go from an outbox through Resend, and nothing is sent until Q-019 is answered.
- **Tests:** FT-49, FT-96, FT-109, FT-110 (single-brand part), FT-115, FT-116, FT-120 and NF-11 now pass on fixtures. The Python suites have 1,467 tests (741 database and API, 726 API unit and worker).
- **Independent reviews** by subagents that did not write the code, two passes each, before every merge:
  - **#85 (Stripe):** three passes. Fixed: ended rows revived by late events; partial refunds; a failed upgrade over a scheduled downgrade; idempotency keys.
  - **#86 (Safepay):** a stale upgrade order bought a full period; an early renewal moved the cycle start; the lock order; reversals per kind. All fixed.
  - **#88 (account data):** blocking: a refused Stripe call (for example a revoked key) let the account be deleted while Stripe kept billing. Fixed by re-checking with Stripe before deleting.
  - **#89 (emails):** blocking: a payment-failed email could be dropped when Stripe's events arrived out of order. Fixed by waiting for the past-due event.
- **Decisions:** D-073 to D-079, plus D-080 (notification preferences move to Phase 9). SRS changes up to SC-41.
- **Measured costs:** none. No paid call was made; CI never calls Stripe, Safepay or Resend.
- **Known gaps** (in `BACKLOG.md`): Stripe test mode not yet run end to end (Q-016); Safepay unverified (Q-017); retention deletion off (Q-018); no email sent (Q-019); notification preferences (D-080); the hourly re-check of open Safepay orders; reading a subscription back after an unknown Stripe outcome.
- **Pull requests:** #84, #85, #86, #87, #88, #89 and this documents pull request. CI was green on each before its squash merge.

### Phase 7, 22 December 2026

Started before the exit checks of Phases 1, 3, 4, 5 and 6 passed, on the team's decision (D-069).

- **What now works for a real user, on a local computer, on fixtures:**
  - **Held-out assignment (FR-8.8, BR-36):** when a change set is made, Kyro freezes the changed page's tracked questions and up to 3 similar unchanged pages' questions. Pages changed through Kyro in the last 12 weeks, competitor pages and gone pages are never held out. Without a suitable page the change is measured before and after only (#77, D-071).
  - **Weekly verdicts (Algorithm 10 replaced, D-070):** each question counts once, so one question that moved on its own widens the band. The band is the wider of a Welch band over questions and the pooled Algorithm 10 band, and it is widened when several changes are tested at once (Bonferroni). Too early under 3 snapshots; Helped only when the whole band is above zero and the page's own rate rose; before-and-after rows never say Helped or Lower. The job runs hourly, writes each ended week once per change, and moves the task from Done to Verified while the latest verdict is Helped (#76, #78, D-072).
  - **Results screen (S-16):** summary counts, "How a verdict is decided" in plain words, each change with its counts, net points and band, a band chart with a text alternative, model-change and weaker-evidence notes. Locked on Free. Checked in light, dark and 360 px (#79).
  - **Dashboard:** a "Did the changes work?" card with the latest verdicts and a link to Results (#79).
  - **Before/after report (FR-8.4):** the Measure tab shows the Results verdict next to its before-and-after figures (#80).
- **Wording:** the task brief asked for "No visible change yet", "Unclear" and "Too early" only. The SRS and the prototype also have Helped and Lower. D-070 keeps them for held-out comparisons only, with observational wording ("observed after you published, compared with pages you left unchanged; not proof of cause"). Before-and-after rows use "Higher after you published", "Lower after you published" and "No visible change yet". The team should confirm this reading.
- **Evaluations:** the verdict-method simulation (`eval/w01_verdict.py`, `eval/reports/w01_verdict.md`, 21 scenarios, 2,000 trials each). Under question-level drift, Algorithm 10 as written gave false verdicts in about 8% of trials. The chosen method stayed between 0.2% and 4.8%. The simulation uses a modelled process, not real data.
- **Tests:** FT-31, FT-74, FT-91 and FT-92 now pass. The full Python suite has 1,281 tests, and the web suite has 52.
- **Independent reviews** by subagents that did not write the code:
  - **Verdict method (#76):** pass 1 found no blocking problem but three important cases (a zero floor at 0 or n, a floor narrower than Welch, Helped while the page's own rate fell); all fixed. Pass 2 found an error in the fixture 6 hand calculation; replaced and tested. Pass 3 found no blocking problem.
  - **Weekly job (#78):** pass 1 found one blocking problem (a change whose held-out pages were all changed later stayed Too early for 8 weeks) and four important ones (drafts counted as later changes, before weeks ignored detection lag, the due list never emptied, one failing brand stopped the loop). All fixed with tests. Pass 2 found no blocking problem; its nit is fixed.
- **Decisions:** D-069 to D-072. SRS changes up to SC-40.
- **Measured costs:** none. No external call was made; verdicts read stored answers only.
- **Known gaps** (in `BACKLOG.md`): calibration on real outcomes, the outcome check (FR-8.10, FT-94), and paging past 50 changes on Results.
- **Pull requests:** #76, #77, #78, #79, #80 and this documents pull request. CI was green on each before its squash merge.

### Phase 6 follow-ups, 22 December 2026

- **What now works for a real user, on a local computer, on recorded data:**
  - **Connect GitHub in Settings > Connections (FR-4.6, FR-10.17):** Free sees a locked "Connect GitHub. Needs Starter" link. Paid plans see "Not available yet" until the team registers the GitHub App (Q-006). After that, the owner installs the App, picks a repository their own GitHub account can push to, or disconnects. A forged or expired GitHub return link connects nothing (#72).
  - **FAQ pairs (FR-4.3):** up to 3 per rewrite, in the same writing call and at the same 2 credits, each labelled with the lost question it answers. The question and the answer both pass the fact guard. A question with a fact Kyro could not verify can never be accepted. Pairs are exported as question then answer. A pull request refuses them, so they go by download (#73, D-067).
  - **Headings and entity line (FR-4.4):** built from stored data without a model, free and also on Free. Missing facts are typed placeholders (#73, D-067).
- **CI:** Pillow advisory GHSA-rr9w-vmjp-9cg9 has no fixed release yet. The team approved a time-boxed ignore: only this ID, only until a fix ships, and CI fails after 21 January 2027 (#74, D-068).
- **Evaluations:** evaluation 3 was re-run after the writing prompt changed (`rewrite_section.v2`). Its targets are still met: catch rate 1.000, false alarms 0.095.
- **Tests:** FT-36 and FT-37 now pass. The full Python suite has 1,249 tests, and the web suite has 46.
- **Independent reviews:**
  - **FAQ pairs (#73):** the first pass found 2 blocking problems: a placeholder in an FAQ question could be exported, and a long tracked question could crash a paid job. Both are fixed with tests. The re-review found nothing blocking, and its last point is fixed too.
  - **GitHub settings (#72):** nothing blocking. The state is bound to the user, used once and expires, and the redirect allow-list holds. Its minor findings were fixed: the lock follows the `export` gate, a 402 shows the plan notice, and the callback never falls back to localhost.
- **Decisions:** D-067 and D-068. SRS changes up to SC-39.
- **Measured costs:** none. No external call was made.
- **Known gaps** (in `BACKLOG.md`): the prototype's per-page tabs, storing dismissed heading suggestions, and the simulated-prediction test. The GitHub exit check still needs the App (Q-006).
- **Pull requests:** #72, #73, #74 and this documents pull request.

### Phase 6, 18 to 19 December 2026

Started before the exit checks of Phases 1, 3, 4 and 5 passed, on the team's decision (D-057).

- **What works for a real user, on a local computer, on recorded model answers (no model or GitHub call has been made with a real key):**
  - **Diagnosis and Fix first (FR-4.1, FR-4.10):** every page gets the eligibility, specifics, answer-first and wording flags, in the evidence order of BR-43. Tasks come from lost questions, the Website Scan, Accuracy Check and the dashboard, with High, Medium and Low priority and "Why this task". All of it is free, and Free accounts can view it (#60).
  - **Evidence and context packs (FR-4.11, FR-4.12):** facts from crawled pages and facts the owner adds, edits or deletes. Each pack holds the target passage, its questions and allowed evidence only, with page text inside delimited data blocks (#61).
  - **Rewrite with the fact guard (FR-4.2, FR-4.8, BR-25):**
    - every number, price and quotation must match the evidence, including the words around it;
    - an unsupported one becomes a placeholder, and the edit is flagged or rejected with its reason;
    - a dropped or contradicted key point rejects the edit (#62, #63, D-060, D-061).
  - **Credits (BR-12, BR-32):** 2 credits are reserved for a rewrite. They are charged only on delivery and released on failure. If every edit is rejected, they are refunded. A retry never charges twice (#64, D-062).
  - **JSON-LD (FR-4.5):** Organization, FAQPage, Article and Product blocks from stored data, with placeholders instead of guesses (#67, D-063).
  - **Export (FR-4.6, FR-4.13):**
    - a change set holds the accepted edits only, and is refused when the page changed since they were written;
    - text, HTML and Word files; generated content is never run (#66, D-064).
  - **GitHub pull requests (FR-4.6, BR-15):** through a GitHub App with contents and pull requests permissions only. Only repositories the user's own GitHub account can push to may be chosen. Each pull request comes from a `kyro/` branch, never the default branch, and Kyro never merges. Off until the App exists (#68, D-065).
  - **Applied detection and Measure (FR-4.9, FR-4.13, API-36):**
    - after each crawl, an exported change is detected when its text is on the page, and the owner confirms it to set Done (never Verified);
    - Measure compares the question panel's mention rate before and after, with 95% Wilson bands. It waits for 2 full weeks, says "No visible change yet" while the bands overlap, never claims a cause, and shows Search Console clicks and impressions when connected (#69, D-066).
  - **The screen (S-8):** fix order, pages to improve, the task table with Status, Why this task, the rewrite with its credit cost (locked on Free), edits with verdicts and Accept / Accept anyway / Reject, downloads, "I copied it", the pull request and Measure. Checked in light, dark and 360 px with no sideways scroll (#70).
- **Evaluations:** evaluation 3 (fact guard) and evaluation 6 (JSON-LD) meet their targets (see the exit check above).
- **Tests:** see `TEST_STATUS.md`. FT-17, FT-18 (on a recorded fake of GitHub), FT-25 to FT-29, FT-38, FT-61 to FT-63 and FT-82 to FT-84 now pass. The full Python suite has 1,237 tests; the web suite has 45.
- **Independent reviews** by subagents that did not write the code:
  - **Fact guard (#62):** nine passes. Passes 1 to 8 found blocking gaps, among them qualifiers, conditions, clause joins, another service's price and payment terms. Each was fixed with tests and evaluation cases (D-060). Pass 9 and a confirmation pass found no blocking problem.
  - **Credits (#64):** the first pass found a blocking race: two rejections at once could refund twice. It is fixed with a row lock and tests. The second pass found no blocking problem (D-062).
  - **GitHub App (#68):** one blocking problem. An organisation member could choose any repository the installation reached. Now the user's own push permission is required, through their own token, which is then revoked. The re-review found no blocking problem; its should-fixes were fixed or added to `BACKLOG.md`.
- **Decisions:** D-057 to D-066. SRS changes up to SC-38.
- **Measured costs:** none. No external call was made; rewrite cost is logged per call in `llm_calls` once a key exists.
- **Known gaps:** see the Phase 6 items in `BACKLOG.md`. FAQ pairs, heading suggestions and GitHub in Settings were added on 22 December (see above).
- **Pull requests:** #60, #61, #62, #63, #64, #66, #67 (replaced #65, closed when its base branch was deleted), #68, #69, #70 and this documents pull request. CI was green on each before its squash merge.

### Phase 5, 18 December 2026

Started before the exit checks of Phases 1, 3 and 4 passed, on the team's decision (D-053). All four exit checks are still open.

- **What works for a real user, on a local computer, on made-up stored answers (no engine has been called yet):**
  - **Your competitors (FR-3.1):** add a competitor by name and website. The plan limit is enforced on the server: Free none, Starter 2, Pro 5; the next one gives 402 naming the plan. The owner's own site, private addresses and names inside the owner's own name are refused. Kyro suggests businesses named in the last 8 weeks of answers, leaving out directories and media; a rejected suggestion stays hidden. Each competitor's site is read with the same SSRF-safe crawler, up to the plan's page cap, and stored apart from the brand's pages (#54, D-054).
  - **Share of Voice (FR-3.2, Algorithm 16):** per brand, per engine and for all engines: the share of first weekly answers to non-branded questions that name each business, with a 95% Wilson band (n = distinct questions). Only ended weeks are stored. "All engines" counts only questions every engine answered, so an engine outage never reads as a fall. Change, rank and leader are called only when the bands stop overlapping, otherwise "within noise". The 8-week trend has a Chart/Table toggle and model-change markers. Where they win lists the questions where a competitor was named and the owner was not (#55, D-055).
  - **Topic gaps (FR-3.3):** topics that competitor pages cover and the brand's pages do not, found by clustering stored page embeddings. Each is named after a real competitor page; nothing is generated. With too few pages the section says so (#56, D-056).
  - **Optimize and statuses (FR-3.8, BR-34):** Optimize makes one Blog Writer task per topic, In progress. Blog Writer opens after launch, so its page says the task is saved. Statuses (Open, In progress, Done; Verified only by a later measurement) are shared, and they outlive a recount (#56).
  - **Refresh (FR-3.9, BR-44):** two a day per section, retry-safe; a refresh that starts nothing is not counted (#56).
  - **The screen (S-7):** matches the prototype's sections, with loading, empty, error and locked states, light and dark themes, and 360 px with no sideways scroll (#57).
- **Real runs:** none on real engine answers (Q-006). The browser test checked the screen on made-up stored rows (`apps/web/e2e/competitors.sql`) in light, dark and 360 px, and the Free lock.
- **Tests:** see `TEST_STATUS.md`. FT-14, FT-35, FT-58, FT-59, FT-60, FT-80, FT-81, FT-102 and BR-T04 now pass on made-up data. New suites: `test_sov.py` and `test_gaps.py` (API); `test_competitors_api.py`, `test_share_of_voice.py` and `test_topic_gaps.py` (database); `competitors.test.tsx` (web).
- **Independent review** of the Share of Voice statistics (#55), three rounds, by a subagent that did not write the code:
  - Round 1 found 2 blocking problems: "all engines" mixed weeks with different engines, and a week still in progress was stored.
  - Round 2 found 1: an engine failing on most of a week's questions still moved "all engines".
  - All were fixed with tests. Round 3 found no blocking problem. The non-blocking points were fixed or added to `BACKLOG.md`.
- **Decisions:** D-053, D-054, D-055, D-056. SRS changes SC-32, SC-33.
- **Measured costs:** none. No external call; topic gaps run on stored embeddings with numpy.
- **Known gaps:** see the Phase 5 follow-ups in `BACKLOG.md`. Keyword tables and new competitor pages need Phase 12's providers. Competitor sites are read when added or refreshed, not weekly yet.
- **Pull requests:** #54 (chips and crawl), #55 (Share of Voice), #56 (topic gaps, routing, refresh), #57 (screen), #58 (these documents). CI was green on each before its squash merge.


### Phase 4, 18 December 2026

Started before the exit checks of Phases 1 and 3 passed, on the team's decision (D-051). All three exit checks are still open.

- **What works for a real user, on a local computer, on recorded Google replies (no Google client exists yet):**
  - **Connect Google per brand** (Settings > Connections): one read-only consent for GA4 and Search Console (`analytics.readonly`, `webmasters.readonly`, plus `openid email` to name the account). The owner then chooses one GA4 property and one Search Console site from the lists Google returns. On Agency, each brand has its own consent. Locked on Free, with the plan that unlocks it (#49, #52).
  - **Tokens:** only the refresh token is stored, AES-256-GCM encrypted with a key outside the database, bound to its brand, in a table no customer role can read. The OAuth state is random, stored only as a hash, single use, bound to the user and brand, for 10 minutes. The callback is a route with no referrer that clears the code from the address bar (#46, #48, #52, D-052).
  - **Reconnect and disconnect:** a revoked or expired consent shows "Reconnect" and keeps history. Disconnect removes Kyro's token and, unless another brand uses the same Google account, its access at Google; imported data is deleted only when the owner ticks the box. A different Google account means choosing the properties again (#49).
  - **Daily import:** 90 days first, then the last 5 days again each day, never today. Each product's days are replaced in one transaction, so a retry changes nothing. Daily totals are asked for on their own, so they match Google's reports. AI visits come from GA4's "AI Assistant" channel or a known assistant's domain. One worker per brand; failures are shown and retried within the hour; calls are logged in `llm_calls` at cost 0 (#50).
  - **Dashboard:** the four Google cards (AI visits with their share, Google clicks, Impressions, Total sessions), the undercount note, AI traffic over time, organic Google clicks, Acquisition by channel, AI traffic by source and Clicks by country. Each shows "Your accounts" and its period; without data, the next step instead of a number (#51).
- **Real runs:** none against Google, because no OAuth client or test property exists (Q-015). The browser test checked the dashboard cards and the Connections tab in light, dark and 360 px with no sideways scroll, on made-up imported rows (`apps/web/e2e/google.sql`), and that a forged callback connects nothing.
- **Tests:** see `TEST_STATUS.md`. FT-73, FT-93 and FT-117 now pass on recorded replies; IT-10 waits for the test property. New suites: `test_google_oauth.py`, `test_google_tokens.py`, `test_google_data.py`, `test_google_import.py` (API), and `test_google.py`, `test_google_api.py`, `test_google_import.py`, `test_google_summary.py` (database).
- **Independent review** (a subagent that did not write the code) of the token and OAuth code, #48 and #49 together: no blocking problem. Its non-blocking points were fixed before merging (each brand's consent asked on its own, strict key decoding, disconnect for archived brands, open consent windows cancelled on disconnect, properties chosen again after an account change, the callback page rules) or added to `BACKLOG.md`.
- **Google's documentation** was read on 18 December 2026 before coding (D-052). Two findings changed the design: Search Console rows split by query leave out anonymised queries, so totals are asked for separately; and an app in "Testing" status gets refresh tokens that expire after 7 days, so Google's verification is needed before customers (Q-015).
- **Decisions:** D-051, D-052. SRS change SC-31.
- **Measured costs:** none. Google's APIs have no per-call price.
- **Known gaps:** see the Phase 4 follow-ups in `BACKLOG.md`. The Measure tab part of FR-8.9 comes with Improve Pages (Phase 6).
- **Pull requests:** #46 (schema), #48 (tokens and OAuth client), #49 (connect, choose, disconnect), #50 (daily import), #51 (dashboard cards and graphs), #52 (Connections tab and callback), #53 (these documents). CI green on each before its squash merge.

### Phase 3, 18 December 2026

Started before Phase 1's exit check passed, on the team's decision (D-040). Both exit checks are still open.

- **What works for a real user, on a local computer, on recorded answers (no key exists):**
  - **Engine adapters**, each with a contract test on recorded replies and a nightly live smoke test that stays off until its key exists:
    - ChatGPT (Phase 1);
    - Gemini `gemini-3.5-flash-lite` with Search grounding (#33, D-041);
    - Perplexity `perplexity/sonar` on the Agent API (#34, D-042);
    - Claude `claude-haiku-5-5` with web search (#36, D-043).
  - **Measuring:** only the plan's engines that are switched on and have a key. An hourly planner sends each question once a week, on its day in the user's time zone, catches up, and re-sends lost sends. A question is asked again when its answer flips or its rate is 20% to 80% (#37, D-045).
  - **The weekly score** counts only each question's first run, with a Wilson band over distinct questions. Re-runs are shown, never scored. The cluster bootstrap comparison is in `eval/w02_bands.py` (#35, D-044).
  - **Shared answer cache:** behind the `shared_cache` flag, off. It is used only for engines whose terms allow it (Claude), never for questions with the brand's name or for spot-checks. It is keyed on the run's own week (#39, D-046).
  - **The dashboard** labels each weekly change "Up/Down beyond noise" or "Within noise", and names a model change (#39, #40, D-047).
  - **AI Queries:**
    - each question with Named or Not named, on how many engines;
    - who appeared instead, Impact, re-run marker, and the stored answers with sources;
    - an engine filter that updates the rate and its band;
    - pins and spot-checks, counted once a month against the plan; the Free lock (#41, #42, D-048);
    - the Accuracy Check card (#44).
  - **Accuracy Check:** claims are read from answers that name the business. Each is judged against the three nearest passages of its own pages, and a verdict needs a quotation of at least 3 words found in that passage. Judgments are limited per brand and week, and every call is logged with its cost (#44, D-050).
  - **Website Scan:** eligibility before content. Checks not run yet are named "Not checked yet" (#43, D-049).
  - **Evaluation harness** for evaluations 1, 2, 7 and 8, with the labelling format. Its reports say "Not run" (#38).
- **Real runs:** none against an engine, because no key exists. The screens were checked in a real browser by the CI browser test, in light, dark and 360 px with no sideways scroll, on made-up results (`apps/web/e2e/results.sql`). Screenshots are in each run's `screenshots` artifact.
- **Tests:** 313 unit and API tests, 446 database tests, 35 web tests and the browser tests. All pass in CI on `main` after #44. `TEST_STATUS.md`: 12 unit, 12 functional and 5 business-rule rows now pass.
- **Independent reviews** (subagents that did not write the code):
  - **#35 statistics:** one blocking problem (re-runs biased the score), fixed. Second review: none.
  - **#37 scheduler:** two blocking problems (lost sends never retried; a false "Free plan" note), fixed.
  - **#39 cache:** two blocking problems, fixed. The cache keyed on the clock's week, and a run far from today lost its paid answer.
  - **#41 spot-checks:** none blocking. Lost spot-check sends and reused keys were fixed.
  - **#44 Accuracy Check:**
    - first review: one blocking problem (a one-word quotation passed as evidence), fixed;
    - second review: one blocking problem introduced by the fix (two answers of a brand could pay for the same claim), fixed;
    - third review: none.
- **Provider terms** (re-read before each adapter):
  - **OpenAI:** Q-012 still open. Not shared: `may_cache` false.
  - **Google Gemini:** the current terms are no stricter than D-011; the team accepted the risk (D-039). Not shared.
  - **Perplexity:** not shared until Q-014 is answered.
  - **Anthropic:** the Commercial Terms allow answers to be shared across customers, so `may_cache` is true.
- **Decisions:** D-040 to D-050.
- **Measured costs:** none yet; `llm_calls` holds only test rows. Memory (K-09): the embedding model takes about 610 MB in a worker.
- **CI:** the registry rate limit (#29) recurred once, on #32, and passed on a re-run. A weekday test that depended on random IDs was made deterministic (#39).
- **Known gaps:** see the open Phase 3 items in `BACKLOG.md`: the rolling score and CVI on screen, the alert email, the missing Website Scan checks, the Accuracy Check follow-ups, and JavaScript crawling.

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
