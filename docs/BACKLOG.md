# Backlog

The source of truth for work to do. Each item is roughly one pull request. Requirement mapping is in `IMPLEMENTATION_PLAN.md`. Later phases are broken down further at the start of the phase.

## Phase 0a: plan
- [x] Plan and documents

## Phase 0b: scaffold
- [x] Repository files: `.gitignore`, `.gitattributes`, `.env.example` (names in Q-006), and the README rewritten. The current README is UTF-16 text with one line
- [x] `.claude/settings.json`: add the deny rules of `CLAUDE.md` Section 13 and keep the existing `attribution` setting
- [x] `apps/web`: Next.js, strict TypeScript, lint, one test, theme tokens from the prototype (check current supported versions first)
- [x] `apps/api` and `apps/worker`: FastAPI, Celery, settings, health route, structured logs with a correlation ID, Ruff, mypy, pytest
- [x] `packages/shared`: types generated from OpenAPI, with a CI check
- [x] `infra/docker-compose`: Postgres with pgvector, Redis, API, worker
- [x] `ci.yml`: lint, types, tests, end-to-end smoke test, migration check, dependency audit, gitleaks, and `scripts/check_plan_coverage.py`. No paid calls
- [x] Pull request template and `dependabot.yml` (pip, npm, Actions, Docker)
- [x] Nightly workflow skeleton for the live smoke test, off until keys exist
- [ ] Staging: blocked by Q-006
- [x] Ask the team to select the required checks (Q-002)

## Phase 0c: schema (done)
- [x] Core: profiles, brands, crawls, pages, passages with vectors
- [x] Measurement: questions, probe runs, `shared_answers` (D-008), mentions, citations, claims, scores, snapshots, model markers
- [x] Tasks and content: shared tasks with four statuses, evidence, change sets, edits, drafts, articles
- [x] Money: plans, subscriptions, ledger and reservations (D-017), webhook events, `llm_calls`, spend counters
- [x] Operations: admin roles, audit log, feature flags, email log, tickets, overrides
- [x] Row Level Security on every user table, with the two-account test (NF-08) and a check that fails when a new table has no policy
- [x] Apply the migrations to the hosted project, now the main database (D-108): 47 of 47 on 27 December 2026

## Phase 1: thin slice (built; the exit check waits for the team)
- [x] Choose and write the script that applies migrations to the local and staging databases
- [x] Read OpenAI's terms on storing and analysing answers; record the result before writing the adapter (D-011)
- [x] Network guard against SSRF, tested first, with independent review
- [x] Crawler: robots, page cap, time limits, extraction, passages
- [x] Email sign-up with verification, and brand creation from a URL
- [x] Readiness score with calibrated scale (W-05)
- [x] First engine adapter, cost log and spend guard
- [x] Parser, Measured Score, Wilson band (UT-01 to UT-05)
- [x] Basic dashboard, light and dark
- [ ] Run on 3 real sites and record time and cost. Steps in `PROGRESS.md`; needs `OPENAI_API_KEY` and three agreed sites (Q-006)

## Phase 2: foundations
- [x] Plans configuration and entitlement service
- [x] Credit ledger with concurrency tests, independent review
- [x] Per-user and global spend caps
- [x] Google and GitHub sign-in; Settings shell; lock components
- [x] Admin console, first version

## Phase 3: measurement core
- [x] Settle Q-003: keep Gemini, terms risk accepted (D-039)
- [x] Re-read Google's current Gemini terms, then one adapter per pull request with a contract test (#33 Gemini, #34 Perplexity, #36 Claude; D-041 to D-043)
- [x] Scheduler, re-run rule, shared cache (#37 D-045; #39 D-046, cache off by flag)
- [x] CVI, rolling score, model markers; compare Wilson with a cluster bootstrap (W-02) (#35 D-044; #39 model marker; #40 within-noise label)
- [x] Full setup flow with Back (Phase 1, covered by the browser test)
- [x] AI Queries, spot-checks, Accuracy Check, Website Scan, score-change labels (#41 to #44, D-047 to D-050)
- [x] Evaluations 1, 2, 7 and 8: harness and labelling format (#38). The runs stay open: they need keys and labels
- [ ] Run evaluations 1, 2, 7 and 8 and record cost per probe (Phase 3 exit check; needs the four API keys and labelled answers)
- [ ] Enrol the pilot sites (Q-009)
- [x] The CVI on the dashboard, without Google presence until it is measured (D-115)
- [ ] Show the rolling score (computed and tested in `measure/stats.py`, not shown yet)
- [ ] Score-change alert email (UC-24, IT-08). The weekly email reports changes beyond noise (D-084); the separate alert is not built (D-047)
- [ ] Website Scan checks not run yet: XML sitemap, HTTPS, canonical tags; Google indexing with Phase 4 (D-049)
- [ ] Accuracy Check: store the answer's quotation for each claim; owner-provided facts; the dashboard line; a separate worker queue for checks; negative tests for gone and competitor passages (D-050 review)
- [ ] AI Queries: "Test new query", and routing a lost question to Improve Pages or Blog Writer (Phase 6, 10)
- [ ] Turn on the shared cache after the first weekly cycle and compare the hit rate with the 20% assumption (D-046); Q-014 for Perplexity

- [ ] Crawl pages that need JavaScript with a browser, behind a proxy that uses the network guard (D-029). K-09 measured in part on 18 Dec 2026: the embedding model alone takes about 610 MB in the worker. Playwright and Chromium are not installed, so the browser's memory is not measured yet. Measure it before building

## Phase 4: Google data (built; the exit check waits for a test property with data, Q-015)
- [x] OAuth per brand with read-only scopes, encrypted tokens (#46, #48, #49, D-052)
- [x] Daily import, idempotent, with Reconnect state (#50)
- [x] Dashboard cards and graphs (#51)
- [x] Connections tab and callback (#52)
- [ ] Exit check on a test property (IT-10, Q-015)
- [ ] Before customers: Google's OAuth verification of the app, so refresh tokens stop expiring after 7 days (Q-015)
- [ ] Disconnect: take a per-account lock around the check that no other brand uses the same Google account before revoking (race between two disconnects; review of Phase 4)
- [ ] Key rotation: a script and runbook that re-encrypt every stored token with the new key, then retire the old one (tokens are re-sealed only when used today)
- [ ] Revoke the replaced refresh token when the owner reconnects with the same account
- [ ] Refuse to start outside local when `SITE_URL` is missing or not https
- [ ] Consider Search Console's `generativeAi` search type for AI Overviews data, once Google documents it as stable
- [ ] Let the owner dismiss the Google banner on the dashboard
- [ ] Use Google presence in the CVI and the Website Scan's indexing check (Phase 3 items above)

## Phase 5: competitors (built; the exit check waits for real answers)
- [x] Chips, suggestions, plan limit and competitor crawl (#54)
- [x] Share of Voice snapshot, 8-week trend, model markers and Where they win, with independent review (#55, D-055)
- [x] Topic gaps, Optimize routing, shared statuses and section refresh (#56, D-056)
- [x] Competitors screen (#57)
- [ ] Exit check: FT-102 on real recorded engine answers (needs Q-009's keys), and values traced on one real site
- Follow-ups from Phase 5 and its review:
  - [ ] Share of Voice: one clock for the stale-run check (pass `now` everywhere); count a running job's age from its start
  - [ ] Share of Voice: narrow the daily catch-up to active brands, ended weeks and non-branded questions; add an index on `probe_runs (week, brand_id)` for first runs
  - [ ] Share of Voice: recount exactly the weeks the screen shows after a rename (the review's point 6)
  - [ ] Share of Voice screen: say "based on n of m questions" when engines left questions out, and label "all engines" when its latest week was not counted
  - [ ] Competitors: a rename endpoint (`PATCH /competitors/{id}`) instead of adding the same website again
  - [ ] Competitors: check the overlap rule again when the owner's own name or aliases change
  - [ ] Weekly re-crawl of competitor sites (M1's weekly re-crawl)
  - [ ] Measured Score (`scores`): store only ended weeks, as Share of Voice does (same in-progress pattern)
  - [ ] Topic gaps: calibrate the thresholds of D-144 (covered 0.45, partial 0.3, topic 0.5) and the 6-page minimum on labelled pages
  - [x] Keyword tables, keyword improvement and new competitor pages (Phase 12, #115, #116; keyword rows wait for DataForSEO and Serper approval, Q-023)

## Phase 6: Improve Pages (built; the exit check waits for a real pull request, Q-006)
- [x] Diagnosis and Fix first; evidence store; context pack
- [x] Fact guard (D-060), with evaluation 3 and independent review (nine passes)
- [x] Rewrite with reserve, charge on delivery and refund (D-061, D-062), with independent review
- [x] JSON-LD with evaluation 6 (D-063); change sets, stale-edit check and export (D-064)
- [x] GitHub App pull requests (D-065), with independent review; applied detection and the Measure tab (D-066); the screen
- [x] Register the GitHub App and connect it to a test repository (24 December 2026)
- [ ] Exit check: open a real pull request on the test repository (needs `ANTHROPIC_API_KEY`; steps in `PROGRESS.md`)
- [x] FAQ pairs with the rewrite (FR-4.3, FT-36) and heading and entity suggestions (FR-4.4, FT-37), D-067
- [ ] Store dismissed heading suggestions (FR-4.4: accept, edit, dismiss)
- [x] The prototype's per-page tabs on the screen (D-117)
- [x] Connect GitHub and choose a repository in Settings > Connections (#72)
- [ ] Keep a GitHub connect attempt when the session expires during the install: today it is lost and the user lands on the login page (review of #72)
- [ ] Re-check a saved GitHub repository list when the user reconnects, and count failed token revokes as a metric (review follow-ups, D-065)
- [ ] Mini retrieval test labelled "simulated prediction" (FR-4.9): not built; the Measure tab shows only real weekly snapshots

## Phase 7: Results
- [x] Simulate and choose the verdict method (W-01), with independent review (#76, D-070)
- [x] Assignment, weekly verdicts, Results screen, before/after report (#77 to #80, D-071, D-072)
- [ ] Calibrate the verdict method on real held-out outcomes once pilot sites exist (evaluation 11, Phase 14); the simulation in `eval/w01_verdict.py` uses a modelled process, not real data
- [ ] "Outcome check" (FR-8.10, FT-94): needs about 6 weekly points and GA4 AI-referral visits (Phase 14)
- [ ] Results: page through more than 50 changes; the counts cover the 50 returned (D-072)

## Phase 8: billing and account
- [x] Stripe test mode; Safepay sandbox; webhooks with replay tests; independent review (#85, #86; Safepay off and unverified, Q-017)
- [x] Trial, plan changes, yearly billing, top-ups, extra questions, grace emails (#84, #85, #89; emails send once Q-019 is answered)
- [x] Plan & billing and Usage tabs, export and deletion, retention (#87, #88; retention counts only, Q-018)
- [x] Stripe test-mode products, prices and Customer Portal (Q-016, 23 December 2026)
- [ ] Buy, upgrade, downgrade and cancel by hand in Stripe test mode (runbook "6. Check")
- [x] Safepay: open the sandbox checkout and confirm on return (D-109)
- [ ] Safepay: complete one sandbox payment by hand, then check a real webhook (the API has a public address, D-140; Q-017)
- [x] Stripe: complete one test purchase by hand; the paid plan is set on return (D-134, 27 December 2026)
- [ ] Stripe: see one real webhook arrive at the corrected address (`docs/TEAM_ACTIONS.md`, item D)
- [ ] An hourly job that re-checks open Safepay orders and alerts on paid-but-unapplied or stale ones (D-075)
- [ ] After an unknown Stripe outcome, read the subscription back; handle two live Stripe subscriptions on one account (D-074)
- [ ] A refund of a PKR upgrade after a later renewal at the higher plan should move only the upgraded part (D-075)
- [ ] `scripts/check_stripe_prices.py`: compare the Stripe Price amounts with the prices table

## Phase 9: public site, email, legal, assistant (built; the launch line waits for the team)
- [x] Public site frame, legal drafts, 404, no indexing before launch, launch checklist (#91, D-081, D-082)
- [x] Landing and pricing from the plans configuration, Analyze my website into sign-up (#92, FT-45, FT-105)
- [x] Documentation (scoring weights from `GET /api/method`) and the Learn GEO blog (#93, BR-T10)
- [x] Notifications tab, preferences API (API-52) and signed one-click unsubscribe (#94, D-083, FT-118)
- [x] Weekly email, Resend bounce and complaint webhook, email domain runbook (#95, D-084)
- [ ] Legal review of the four drafts and the placeholders (Q-010, Q-004)
- [ ] Free audit for visitors (D-016): needs Turnstile and the per-domain limit (BR-51) first
- [x] Support tickets: the Help page and the answers in the admin console (FR-8.7, D-119)
- [x] The in-app assistant (FR-8.5, FR-8.6, FT-23, D-120): built, off behind the flag `assistant` until the team has read real answers (Q-031)
- [ ] Email the team's alerts (Section 8) once the sending domain exists (Q-019)
- [x] Sources section of the weekly email: a fixture with citations in two weeks (Phase 14)
- [x] Password reset, and Turnstile on sign-up (launch line; D-113, the hosted site waits for the keys, Q-026)
- [ ] Restore test of the backups (needs the hosted project, Q-006)

## After launch
- [x] Phase 10: Blog Writer (built on 23 December 2026, #97 to #104, `v0.10.0`)
- [x] Phase 11: Off-Site, with a CI check that no code requests Reddit (D-012) (#105 to #110, `v0.11.0`)
- [x] Phase 12: keywords, new competitor pages, Agency brands, PDF, alerts (#112 to #118, `v0.12.0`)
- [x] Phase 13: Page Builder, with evaluation 9 (#120 to #126, `v0.13.0`)
- [ ] Phase 14: pilot report, outcome check, `EVALUATION.md`, README and CHANGELOG complete. Built without the pilot inputs on 23 December 2026 (#127 to #131, D-103): `EVALUATION.md`, the README, the CHANGELOG and the pilot tooling are done; the pilot and the outcome check wait for Q-006, Q-009 and Q-021

## Phase 14: pilot and proof
- [x] Local database guard for tools and tests (#127, D-104)
- [x] `docs/EVALUATION.md`, `docs/TEAM_ACTIONS.md`, README and CHANGELOG (#130, #131)
- [x] Pilot runbook (`docs/runbooks/pilot.md`); evaluation 10 (cost per plan from `llm_calls`) and 12 (time to first value) with their export (`eval/pilot.py`, `eval/export_pilot.py`)
- [x] A command that runs `scripts/check_access.py` against staging (read-only, behind the database guard's opt-in), before the first pilot owner signs up (#134, D-106)
- [ ] Evaluation 4: shares of accepted, flagged and rejected edits per run from the `edits` table, with an alert when a share jumps; today only the fact-guard fixture run reports them
- [ ] Evaluation 5: the real-site corpus of about 20 saved Pakistani sites, kept outside the public repository (D-020), with the expected diagnosis flags
- [ ] Run the pilot (`docs/runbooks/pilot.md`) once Q-006, Q-009 and Q-021 are answered

## After Phase 14 (23 December 2026)
- [x] The API and worker refuse a remote database or Redis while `ENVIRONMENT` is local (#133, D-105)
- [x] Read-only staging access check command (#134, D-106)
- [x] Checklist to finish staging and get the provider keys: `docs/runbooks/staging-and-keys.md` (#135)
- [x] Fact guard: a qualifier moved to the front of a sentence counts the same; two held-out sets in evaluation 3 (#136, D-107)
- [ ] Fact guard, held-out misses first (D-107): qualifiers that are not tax, a period or a minimum are not compared ("including stamp duty", "refundable" against "non-refundable", "for all students", "In an automatic car"), and day ranges ("Monday to Saturday" for "Monday to Friday") are not facts to it. 4 planted cases reach an accepted edit in each held-out set. Write a fresh held-out set before measuring any fix
- [ ] Fact guard, held-out false alarms (D-107, 0.479 on set 2): paraphrased prices ("is priced at", "with X-rays included", "the Rs 4,800 price of"), reworded negations ("not included", "no more than 18"), a number paired with a different noun ("40 strength and cardio machines"); consider a meaning-level check (the accuracy judge) for articles rather than more word rules
- [ ] Fact guard: Roman Urdu qualifiers ("pehli dafa", "naye clients") are not read; "first" inside "first-time" or as a discourse word counts as a first-time price (review of #136)
- [ ] A person reviews the fact-guard labels rev4-c3, rev4-c5 and the 192 held-out cases (Q-025)
- [x] Run the backend of the live site from a team computer (D-140)
- [ ] A production deploy file for the VPS (API, worker, one beat, Redis with a password, HTTPS proxy); today only the local Compose file exists (`docs/runbooks/main-db-and-keys.md`, A7)
- [ ] A read-only database role for the staging access check (D-106, option C), once the team agrees to create a role on staging
- [ ] The evaluation harness writes its reports with CRLF line endings on Windows; write them with `newline="\n"`

## Follow-ups
- [ ] Page Builder: the GitHub pull request for a batch (FR-6.6); today the owner downloads a ZIP (D-101, Q-024)
- [ ] Page Builder: a fact-overlap check between rows and a generic-claim check; evaluation 9 still misses 9 of 22 thin pages (copied facts, generic text), D-102 option C
- [ ] Page Builder: re-calibrate the thresholds on labelled real pilot pages (Q-009, Q-024)
- [ ] Page Builder: edit a page's meta title and description in the preview (FR-6.8 says preview with counters; editing is optional)
- [ ] Page Builder: a test that reaches the 409 branch of a same-key race directly (the `UniqueViolation` branch, with the same code, is tested; review of #123)
- [ ] Page Builder: the analytics events for downloaded, detected and Verified patterns (the PR's "how we will know")
- [ ] Page Builder: compare a live page's text with the written page, not only its address, before "Applied detected"
- [ ] Turn on DataForSEO and Serper after the team's approval (Q-023), then check a real fetch against the recorded fixtures
- [ ] Alerts: "A fix verified" and "A broken connection" emails (still listed as not available yet, D-098)
- [ ] PDF report: check the page breaks in Chrome, Edge, Firefox and Safari, and add a printed-page footer with the page number
- [ ] Agency: a sweep (retention job or admin console) for Google tokens left on archived brands when deleting a brand could not reach Google (review of #112)
- [ ] Agency: a probe already being asked when its brand is deleted still saves its answer; skip saving for archived brands (review of #112)
- [ ] Fact guard (shared with Off-Site): a capitalised word at the start of a sentence is flagged as an unknown name ("Yes, we…", and on the held-out sets "Planning", "Serving", "Six", "Kam"); teach it sentence openers (review of #106; D-107)
- [ ] Off-Site: a rate limit on `PUT /offsite/drafts/{id}` (re-checks are free and unbounded)
- [x] Off-Site: the entitlement service's fallback refusal uses the code `limit_reached`, not the caller's code; pass the code through (Phase 14: `Entitlements.use(code=...)`)
- [ ] Off-Site: forums other than Reddit (Quora, PakWheels) are classified but not shown; decide whether they get a section
- [ ] Off-Site: names for more review platforms than the eight in `reviews.py`; others show their domain
- [ ] Off-Site: a model-written draft option, once the writer is measured (D-090), with its own cost decision
- [ ] Blog Writer with a real model: 20 generated articles checked by hand, after `ANTHROPIC_API_KEY` (Q-021)
- [ ] Blog Writer verification: Wilson bands treat repeated answers to the same questions as independent; consider a cluster-aware interval, for Improve's Measure tab too
- [ ] Fact guard: claims without a number ("affordable", "long-term contracts") pass it; consider the accuracy judge for articles
- [x] `Input.storable` (`kyro_api/brands.py`) refuses the zero-width non-joiner, which Urdu text uses; check the effect on Urdu drafts and allow it if safe (Phase 14: `kyro_api.text.is_plain` allows the joiner and zero-width joiner everywhere typed text is checked, and exports and emails keep them; bidi overrides stay refused)
- [ ] Blog Writer: the analytics events for exported, detected and Verified articles (the PR's "how we will know")
- [x] Password reset (D-113) and two-factor sign-in (D-114)
- [ ] Email the owner when two-factor sign-in is turned on or off, or when the tries run out (after Q-019, D-114)
- [x] Setup in six steps: topics with checkboxes, advanced details, competitors (D-116)
- [x] Improve Pages: FAQs, JSON-LD and Evidence tabs, preview, Copy HTML (D-117)
- [x] AI Queries: "Test new query" (D-118)
- [ ] Email the owner when the first measurement is finished (FR-2.14; after Q-019)
- [ ] Offer "X vs Y" questions once competitors are known (FR-2.1)
- [x] Turnstile on sign-up and the free scan, and one free scan per domain (BR-51, D-113)
- [ ] Block disposable email addresses on Free, also for Google and GitHub sign-ups (CLAUDE.md Section 6). Both already pass Turnstile before their first scan (D-113)
- [ ] Before staging: pass the customer's IP address to the sign-in service, so its limits count each customer and not the web server
- [ ] "Email me when it is ready" after the scan, when Resend is set up
- [ ] Content Security Policy for the web app, before staging
- [x] Phase 2 spend caps: an alert when a cap is reached, and a longer pause after repeated provider errors. Five server errors in a row use most of an account's daily cap, because each counts as paid (review of Phase 1)
- [ ] A menu for small screens, with the second screen of the app
- [ ] Before staging: refuse the public addresses of Kyro's own servers in the network guard (review of Phase 1)
- [ ] Decide where private recordings and saved sites are stored (D-020)
- [ ] Keep `docs/srs.md` in step when the team updates the Word file: run `scripts/convert_srs.py`
- [ ] Move to ESLint 10 and TypeScript 7 when the Next.js configuration accepts them (D-022)
- [x] Add a Celery beat service to Docker Compose with the first scheduled job (done in Phase 2, D-035)
- [ ] Admin console: recheck the engine against the customer's plan before retrying a probe; show the competitor's domain for competitor crawls; an index for the audit log's grant check (review of Phase 2)
- [ ] A Kyro-owned activity table for Settings, before launch (D-037)
- [x] CI: "toomanyrequests" from ECR Public. Pulling one image at a time (#29) did not stop it, so `scripts/pull_images.sh` takes the same images from Docker Hub first and ECR second
- [ ] Settings: keep what was typed after an error; ask for the password again before a password change, and offer to sign out other sessions after one (review of Phase 2)
- [ ] Upgrade Pillow and remove the time-boxed ignore of GHSA-rr9w-vmjp-9cg9 in the CI audit (D-068; CI fails after 2027-01-21 or once a fix ships)
- [ ] New competitor pages: a competitor removed and added again keeps its old sitemap rows, so pages added in the gap show as new in one burst; reset its baseline on re-add. A competitor on a shared host (github.io, blogspot.com) lets its sitemap list other tenants' subdomains (review of #116)
- [ ] New competitor pages: if the send job sends a brand's alert between two competitors' commits in the same check, the second competitor's pages miss the email (they still show on the page); queue one email per competitor or sweep for unreported pages. Report `robots_unreachable` when every sitemap host's robots.txt failed (re-review of #116)
- [x] Parts of the prototype that were features Kyro did not have (D-113 to D-122). Left: the traffic of the top 5 competitors, which needs a provider (Q-023)
- [x] Faster pages (D-124), the Connections step in setup (D-125), Google and GitHub buttons always shown (D-126)
