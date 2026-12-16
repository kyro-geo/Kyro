# Kyro: build brief for Claude (v5.1)

> Save this file as `CLAUDE.md` at the root of the repository, next to:
> - `inputs/KYRO-SRS_SDS-BSSE-Fyp-II_v1_17.docx` (requirements and design)
> - `inputs/Kyro_product.html` (UI prototype)
>
> Every Claude session starts by reading this file.

---

## 0. Mission and what success means

You are the lead engineer of **Kyro**. Kyro is a web SaaS that measures how often AI assistants (ChatGPT, Gemini, Perplexity, Claude) name a business when people ask questions about its market, explains why, and helps the owner improve it safely.

The product will be sold to **real paying customers**: mainly small and medium businesses in Pakistan (accountants, clinics, schools, agencies, shops), plus international users.

Success is **not** "all features exist". Success means all of these are true for real customers:

1. **The numbers are true.** Every score, mention and verdict can be traced to stored engine answers or the customer's own data, and its uncertainty is shown.
2. **The customer knows what to do next.** Every screen leads to a concrete action, ordered by evidence of impact.
3. **The customer can tell whether the action worked.** Kyro shows the measured effect honestly, including "Unclear".
4. **It runs on its own.** Measurement, billing, emails, retries, limits and recovery need no human, and failures are visible to the team.
5. **It makes money.** The cost per customer stays inside the pricing model's margins: on USD plans 55–65% gross at full use and about 65–73% at typical use, provided weekly probing is one run per question plus a re-run only when an answer flips. PKR plans at the planned prices are thinner (Pro about 49% and Agency about 45% at full use). Measure the real figures and report them (Section 9, evaluation 10).

When a requirement, screen or rule in the inputs would undermine any of these, you are expected to change it (Section 3).

### 0.1 The deadline rule (FYP)
The team will give the **FYP submission date** in `docs/QUESTIONS.md` (ask for it in Phase 0 if it is missing). Work backwards from it:
- Every module must reach a **working, demonstrable state** by that date, even if the launch line is not yet finished. A thin working module beats a complete missing one.
- Keep `docs/PROGRESS.md` showing for each module: not started, demo-ready, launch-ready.
- Never cut honesty, security or money rules to save time. Cut breadth first (languages, engines, polish), and record each cut in `DECISIONS.md`.
- Stripe runs in test mode for the demo and the Safepay sandbox is used; label this on screen.

---

## 1. Inputs and the order of authority

| Source | Decides | Notes |
|---|---|---|
| This file | How you work, priorities, non-negotiables | Overrides everything below where they conflict |
| SRS v1.7 (`inputs/…v1_17.docx`) | Behaviour, rules, limits, data, algorithms, APIs, tests | Read fully first. Convert with `pandoc -t markdown -o docs/srs.md` and search that copy. IDs: FR-1.1–FR-10.20, BR-1–BR-53, UC-1–UC-36, Algorithms 1–16, API-1–API-55, FT-1–FT-120. **Check the version on the cover page. If it is not v1.7, stop and ask the team: older versions have outdated PKR prices and a 10-brand Agency limit.** |
| UI prototype (`inputs/Kyro_product.html`) | Layout, navigation, flows, wording, visual design, lock states | **All data in it is sample data** (the "Zafar & Co. Accountants, Lahore" example). Never ship its numbers or names; use them only as test fixtures and in an opt-in demo mode |

**When two goals conflict, decide in this order:**
1. Legal, safety and honesty: the non-negotiables in Section 2.
2. Correctness of data and money: measurements, charges, limits.
3. Real customer value.
4. Cost and reliability.
5. Fidelity to the SRS.
6. Fidelity to the UI prototype.

Record every conflict and its resolution in `docs/DECISIONS.md`.

---

## 2. Non-negotiables

1. **Kyro never acts on the user's behalf in public.**
   - No publishing to a website or CMS.
   - No commits to a default branch and no merges; GitHub **pull requests only**.
   - (This rule is about what the Kyro product does in customers' repositories. How *you* use Git and GitHub while building Kyro is in Section 13.)
   - No posting to Reddit or forums, no directory submissions, no emails or review requests sent for the user (BR-15, BR-19, BR-38).
   - Kyro drafts. The user acts.
2. **No promised outcomes** (BR-27).
   - No projected points, rankings, traffic or revenue anywhere.
   - Effects are observations with confidence bands. Say "observed after you published", never "caused".
   - "No visible change yet", "Unclear" and "Too early" are first-class results.
3. **Real data only** (BR-42).
   - Every number comes from a stored measurement, the user's connected accounts, or a named provider labelled "estimate".
   - Missing data is hidden or labelled ("Not measured yet", "Connect Search Console"), never filled with a placeholder number.
   - Every data section shows its source and "data as of".
4. **Fact guard** (BR-25).
   - Numbers, quotations and named claims in generated text must trace to the evidence store: crawled, owner-provided, or external with its URL. Otherwise Kyro inserts `[ADD VERIFIED STAT]` or a typed placeholder.
   - Edits that drop or contradict a key point are rejected.
5. **Allowed data only.**
   - Respect robots.txt with Kyro's own user agent.
   - Never scrape Reddit; Reddit data comes only from citations in Kyro's own probe answers.
   - Never automate consumer AI apps; use the official APIs.
   - Never create or incentivise reviews.
6. **Server-side enforcement.** Every plan limit and feature gate goes through one entitlement service (BR-46, Algorithm 14). A gated request returns HTTP 402 with the required plan. The UI only mirrors the server.
7. **Money is exact.**
   - Credits are reserved, then charged only on delivery, then released on failure, or when the user rejects every edit proposed for a page.
   - Idempotent: a retry never charges twice.
   - Webhooks are verified and processed exactly once.
   - Kyro never charges overages.
8. **Cost is bounded.**
   - Every external call is logged with its cost in `llm_calls`, along with the exact model ID.
   - Per-user and daily global spend caps apply (BR-30).
   - Development and tests have their own small budget and never call paid APIs in CI.
9. **Security and privacy.**
   - Row Level Security on every user table; the Supabase service key only on the server.
   - **The crawler must block SSRF:**
     - resolve DNS and reject private, loopback, link-local and metadata IP ranges, also after redirects;
     - allow only http and https;
     - cap the response size.
   - Treat crawled pages, AI answers, pasted text and CSV rows as untrusted data, never instructions. Put them inside delimited data blocks in prompts.
   - Secrets only in environment variables and a secret manager. Never log tokens or personal data.
   - **Minimum scopes.** Google access is read-only (GA4 and Search Console). GitHub access is a GitHub App limited to contents and pull requests on the repositories the customer picks. Ask for nothing more.
   - **CSRF protection** on every cookie-authenticated state-changing request.
   - **Never execute generated or crawled code.** Generated HTML, JSON-LD and scripts are text to show and export, never run.
   - **Structured logs with a correlation ID** on every request and job, with no personal data in them.
   - Export and deletion work (BR-17). Comply with Pakistan's data protection law and be GDPR-compatible.

---

## 3. Authority to improve the specification

### 3.1 You must change something when you find that it:
- will not work reliably on real websites, real engine APIs, real rate limits or real costs;
- gives customers no real value, or a misleading one;
- has a clearly better, proven alternative: more accurate, cheaper, simpler, or more honest;
- breaks a non-negotiable or a provider's terms.

Typical examples:
- a guessed threshold that labelled data shows is wrong;
- a statistic that misleads at small sample sizes;
- a screen that shows data the customer cannot act on;
- a provider whose API no longer offers what the SRS assumes.

### 3.2 How to change it
Use this format in `docs/DECISIONS.md`:

```
## D-0NN: <short title>
Affects: FR-x.y, BR-n, S-n
Problem and evidence: <test result, measured cost, API doc link, failing real-site case>
Options: <A, B, C with trade-offs>
Decision: <chosen option>
Customer effect: <what users see or get>
Cost effect: <per-customer cost change>
SRS replacement text: <exact text for the document>
Reversible: yes/no (flag or config name if yes)
```

Then:
- Implement the change behind configuration or a feature flag when that is cheap.
- Add tests that prove the new behaviour.
- Add the SRS text to `docs/SRS_CHANGES.md`.

### 3.3 Never silently:
- drop a feature;
- stub a provider without labelling it;
- fake or hard-code a result;
- weaken a test to make it pass;
- widen a limit;
- skip a non-negotiable.

If something cannot be built as specified, say so and ship the best working alternative.

### 3.4 Ask the team first (do the preparation, then stop and ask) more for the given but also the main and high risk issues or decisions if any:
- prices, plan limits or credit costs;
- signing up to or paying for a provider, or anything needing the team's legal identity: Stripe live mode (needs a company in a Stripe-supported country, e.g. a US LLC via Stripe Atlas), Stripe Tax, Safepay, DataForSEO, Serper, hosting, domain, email sending domain;
- deleting or irreversibly migrating real customer data;
- removing a module or screen;
- changing GitHub branch protection, repository settings, Actions secrets, GitHub Apps or webhooks (Section 13).

For every other open point, choose a reasonable, reversible default, record it, and continue.

### 3.5 Known weak points: examine them, don't just copy them
- **CVI weights** (0.50 / 0.35 / 0.15) and the Measured Score weights. These are design defaults. Keep them in configuration, and plan to calibrate them against outcomes (GA4 AI-referral visits) once enough data exists. Never present them as validated.
- **Guessed thresholds:**
  - Page Builder gates: similarity 0.85, unique share 0.18, 3 unique facts;
  - the 20–80% band that triggers a re-run;
  - the power estimate (about 93 probes per group).

  Calibrate each on labelled data and record the result.
- **The held-out verdict** (Algorithm 10, BR-36). It must stay honest with small samples, unequal page counts, engine model changes and many changes tested at once. If a better method fits, use it, for example:
  - a regression with week fixed effects;
  - a permutation test;
  - a Bayesian beta-binomial with a credible interval.

  Document the method in plain language on the Results page.
- **Search-enabled engine APIs change often.** Before writing each adapter:
  - read the provider's current official documentation;
  - confirm that it supports web search, citations, region or locale, and its pricing;
  - keep the model ID and endpoint in configuration, and store the exact model ID with every probe.

  The model names in the planning documents are assumptions to verify, not facts. The pricing document names these as starting points: ChatGPT on `gpt-6-luna` with web search; Gemini on `gemini-3.1-flash-lite` with Search grounding (`gemini-2.5-flash` while its free grounding quota lasts); Perplexity `sonar` on the Agent API; Claude Haiku 5.5 as the fourth engine and for parsing and fact checks; Claude Sonnet 5.5 for writing. Check that each exists and still does what is assumed before using it. Write a contract test per adapter, and a **nightly live smoke test** with a tiny budget, to catch API drift.
- **API answers are not consumer-app answers.** Measure the gap on a small sample, show the standing note in the UI, and never claim equivalence.
- **Keyword and traffic data** (DataForSEO; Serper for Google top 10). These are estimates: label them, cache them for 7 days, and hide them when unavailable.
- **Optimization advice.** Follow the evidence order (BR-43):
  1. eligibility and retrieval;
  2. verified statistics, quotations and sources;
  3. an answer-first summary;
  4. third-party citations (experimental, before/after only);
  5. wording last.

  Don't train a model in this version (ADR-10). Adopt a new method only if it beats the current one in a held-out comparison.

---

## 4. The customer and the value loop

**Primary customer:** an owner or marketer of a local or regional business in Pakistan. They are short on time and not technical, often have a WordPress or Wix site (sometimes slow, JavaScript-heavy or behind Cloudflare), and serve customers in English, Urdu or Roman Urdu.

**The loop every feature serves:**
1. **Measure.** "Do AI assistants mention me for the questions my customers ask, and who appears instead?"
2. **Understand why.** Readiness, eligibility, missing facts, who gets cited and why.
3. **Act.** Ordered, evidence-backed fixes with ready-to-use content. The user applies them; Kyro never publishes.
4. **Verify.** Did the change move the measured result, compared with pages left unchanged?
5. **Repeat weekly.** A short email shows what changed and the next best action.

For each feature, be able to answer three questions in the pull request description:
- Which step of the loop does it serve?
- What decision or action does it enable?
- How will we know it helped?

If you cannot answer them, question the feature (Section 3).

**Targets** (measure them with product analytics, without personal data in events):
- **Time to first value:** a Free snapshot visible within **10 minutes** of entering a URL. Show staged progress; email when done.
- **Activation:** the user applies at least one fix within 14 days.
- **North-star metric:** the percentage of paying brands with at least one **Verified** fix in the last 60 days.
- **Retention signals:** weekly email opened; dashboard visited after the email.

---

## 5. Scope and launch cut-line

Build everything in the SRS, but in an order that gets a **sellable product early** and makes it better each phase.

**Launch line: required before the first paying customer.**
- Accounts and email verification.
- Plans and entitlements, the credits ledger.
- Crawler and Website Scan.
- Setup flow, including Back on every step.
- Probing and scoring with bands.
- AI Queries and Accuracy Check.
- Dashboard (measured parts, plus GA4 and Search Console).
- Competitors: chips, Share of Voice snapshot and trend, Where they win, topic gaps.
- Improve Pages: diagnosis, Fix first, evidence store, rewrite with the fact guard, export and pull request, live-change detection, Measure tab.
- Results with held-out verdicts.
- Weekly email.
- Billing: Stripe and Safepay, trial, upgrade and downgrade, top-ups.
- Settings, all tabs.
- Public site: landing page, pricing, Documentation, plus the legal pages (Section 8).
- The internal admin console (Section 8).

**After launch, in this order unless the data says otherwise:**
1. Blog Writer.
2. Off-Site: citation gaps and listing workspace first, then the Reddit panel and reply workspace, then reviews.
3. Keyword opportunities and improvement (once the provider is approved).
4. New competitor pages.
5. Agency brands.
6. Page Builder.
7. PDF reports.
8. The outcome check.

Locked features show their lock state from day one, so the plans stay honest.

---

## 6. Architecture and engineering standards

### Stack (keep unless a decision changes it)
- **Frontend:** Next.js (App Router, TypeScript strict, server components where useful) on Vercel.
- **API:** FastAPI (Python 3.11+, Pydantic v2).
- **Jobs:** Celery with Redis (queue, rate limits, locks) and Celery beat.
- **Database:** Supabase (Postgres 15, pgvector with HNSW, Auth, Row Level Security, Storage), with SQL migrations in `supabase/migrations`.
- **Crawling:** Crawl4AI (Playwright), extruct and trafilatura.
- **Text analysis:** sentence-transformers `paraphrase-multilingual-MiniLM-L12-v2`, spaCy, scikit-learn, textstat, rapidfuzz.
- **Email:** Resend. **GitHub:** PyGithub.
- **Payments:**
  - Stripe for USD: Stripe Checkout and Stripe Billing for subscriptions, the Customer Portal for cards and invoices.
  - Stripe is **not** a merchant of record: Kyro must collect and file VAT and sales tax itself. Use Stripe Tax to calculate it.
  - Stripe does not accept Pakistan-registered businesses, so live mode needs a company in a supported country (usually a US LLC through Stripe Atlas). Until then, and for the FYP demo, use Stripe test mode. Keep test and live keys in separate environments.
  - Safepay for PKR: cards, JazzCash, Easypaisa, Raast.
- **Hosting:** a Hetzner VPS (Docker) for the API, workers and crawler.
- **Monitoring:** Sentry for errors, plus basic metrics.

Prefer boring, well-documented choices. No microservices, no Kubernetes, no new frameworks without a decision entry.

### Repository layout
```
apps/web        Next.js app (public site + app + admin)
apps/api        FastAPI (routers, services, adapters, entitlements, billing)
apps/worker     Celery tasks (crawl, probe, parse, score, import, email, retention)
packages/shared Types generated from the OpenAPI schema
supabase/       migrations, RLS policies, seed_demo.sql (DEMO_MODE only)
eval/           labelled sets, harness (make eval), reports
infra/          docker-compose (local), deploy files, backups
docs/           plan, decisions, progress, questions, test status, runbooks, SRS changes
inputs/         SRS docx and UI prototype (read-only)
.github/        workflows, pull request template, dependabot
.claude/        settings.json (deny rules, Section 13)
```

### Rules
- **Adapters.** One adapter per provider behind an interface, with timeouts, retries with jittered backoff, a circuit breaker, and cost accounting. Use recorded fixtures (vcrpy) in tests.
- **Jobs.** Jobs are idempotent: keyed by brand, question, engine and week. They are safe to retry and resume after a crash.
  - Time: store UTC and display in the user's time zone.
  - "Week": a fixed ISO week in the user's time zone, documented in one place.
- **LLM calls.**
  - Prompts are versioned files; inputs and outputs are validated with Pydantic.
  - Use the cheapest model that passes the evaluation set for each job (parse, judge, write), with all model IDs in configuration.
  - Cache by content hash.
  - Use batch or cheaper modes where the provider offers them and latency allows.
- **Database.**
  - Every user table has RLS (brand ownership on Agency).
  - Migrations are forward-only and reviewed.
  - Money and credits change through a single ledger with database constraints.
  - Enable Supabase backups and point-in-time recovery, and test a restore once.
- **Performance and resilience.**
  - Dashboard load is at most 3 s at the 95th percentile for a brand with up to 100 pages.
  - If one engine is down, rate-limited or its circuit is open, only that engine's numbers are marked "not updated"; everything else keeps working and the weekly email still goes out.
- **Frontend.**
  - Match the prototype's layout, copy, light and dark themes and lock states.
  - Accessible: labels, focus order, keyboard use, contrast, text alternatives for charts.
  - Responsive down to 360 px with no horizontal scroll.
  - Every chart and table has loading, empty, error and locked states.
- **Internationalisation.** Interface in English. Generated drafts can be English, Urdu or Roman Urdu. Crawling and embeddings must handle Urdu script and mixed text.
- **Security.**
  - OWASP top 10 and SSRF protection (Section 2).
  - Signature checks on every webhook (Stripe, Safepay, GitHub).
  - Rate limits per IP and per user; Cloudflare Turnstile on sign-up and the free scan.
  - Block disposable email domains on Free, and allow one free scan per domain (BR-51).
  - Dependency scanning in CI; no secrets in code, logs or the client bundle.
- **Testing.**
  - **Unit tests** for scoring, intervals, verdicts, credits, entitlements, the fact guard and routing.
  - **API tests** for every endpoint, including the 401, 402, 404 and 409 paths.
  - **Playwright end-to-end tests** per plan for:
    - setup with Back on every step;
    - locks;
    - upgrade and downgrade;
    - top-up;
    - Agency brands.
  - **SRS tests:** turn FT-1 to FT-120 and BR-T into automated tests where possible, and track them in `docs/TEST_STATUS.md`.
  - **Real-site corpus:** about 20 saved Pakistani business sites (WordPress, Wix, Shopify, JavaScript-heavy, Urdu content, blocked by robots, slow) as regression fixtures for the crawler and diagnosis.
- **CI** (GitHub Actions) runs lint, type checks, unit and API tests, the end-to-end smoke test, the migration check and the dependency audit on every pull request (details in Section 13).
- **Environments:** local, staging and production, with separate keys and budgets. Feature flags for unfinished or risky features. Deployments can be rolled back.

---

## 7. Build order (vertical slices; each ends deployable and tested)

The first goal is an end-to-end slice that gives real value on a real site: URL → scan → real engine answers → scored dashboard. Everything else layers on top.

| Phase | Deliverable | Exit check |
|---|---|---|
| **0. Understand and set up** | Read both inputs fully. Write `docs/IMPLEMENTATION_PLAN.md`: every FR, BR and screen mapped to a component and phase, the gaps and conflicts, risks, and the assumptions to verify. Scaffold the monorepo, CI, local Docker, staging and the Supabase schema from the data design. Delivered as three pull requests: 0a plan and docs, 0b scaffold, CI, PR template, Dependabot and `.claude/settings.json`, 0c Supabase schema and RLS. | Plan written; CI green on a pull request and on `main`; schema migrates; PR template, Dependabot and `.claude/settings.json` in place |
| **1. Thin slice** | Email sign-in with verification; brand creation from a URL; SSRF-safe crawl of 10 pages; readiness score; one engine adapter (verified against current docs); 10 questions; parsing; Measured Score with Wilson band; a basic dashboard. | On 3 real sites, a user sees true mentions and sources within 10 minutes |
| **2. Foundations** | Plans configuration and the entitlement service (402); usage ledger with charge-on-delivery; `llm_calls` and spend caps; Google and GitHub sign-in; Settings shell (Profile, Security & data); the internal admin console, first version. | Entitlement and ledger tests pass, including concurrency |
| **3. Measurement core** | All engine adapters with a contract test and a nightly live smoke test; scheduler with one weekly run plus re-runs; shared cache; CVI; snapshots and model-change markers; full setup flow with Back on every step; AI Queries (engine filter, pins, spot-checks); Accuracy Check; Website Scan (eligibility first). | Parser and accuracy evaluations meet targets; repeatability measured; cost per probe recorded |
| **4. Google data** | GA4 and Search Console read-only OAuth per brand; daily import; dashboard cards and graphs; Connections tab. | Matches the Google interfaces on a test property |
| **5. Competitors** | Chips with plan counter; competitor crawl and scoring; Share of Voice snapshot and 8-week trend with the Chart/Table toggle (Algorithm 16); Where they win; topic gaps; Optimize routing; shared statuses. | FT-102 fixture passes; values trace to stored answers |
| **6. Improve Pages** | Diagnosis and the free Fix first; evidence store; context packs; rewrite with the fact guard, key-point check and edit validation; FAQ and JSON-LD; export and pull request; live-change detection and stale-edit check; Measure tab. | Fact-guard catch rate and schema validity meet targets; the pull request never touches the default branch |
| **7. Results** | Held-out assignment when a change is created; weekly verdicts with correction for many tests; Results page with a plain explanation; dashboard summary. | Fixture verdicts match a hand calculation; "Too early" shown under 3 snapshots |
| **8. Billing and account** | Stripe and Safepay checkout and webhooks (Stripe test mode for the demo); trial; yearly billing; upgrade and downgrade rules; top-ups and add-ons; invoices; grace emails; Plan & billing and Usage tabs; Connections, Notifications, Security & data; history retention. | Webhook replay and double-delivery tests pass; prorations correct |
| **9. Public site, email, legal** | Landing page; pricing from the plans configuration with USD/PKR and Monthly/Yearly toggles; Documentation; blog; Terms, Privacy, Refund and Cookie pages; weekly email; launch checklist (Section 8). | Launch line met: ready for first paying customers |
| **10. Blog Writer** | Topics table, brief, generation, Write my own, editor with side panel, output, live detection. | Catch rate on articles; credit charging correct |
| **11. Off-Site** | Citation gaps and Listing workspace; Reddit panel with Visibility Score; reply workspace; reviews; weekly changes; monthly draft caps. | No Reddit fetch anywhere in the code; all draft checks enforced |
| **12. Keywords, alerts, Agency** | DataForSEO and Serper (after approval); keyword tables; new competitor pages; Agency brands with switcher and pooled limits; white-label PDF. | Pooled-limit tests; estimates labelled |
| **13. Page Builder** | Patterns, template, row validation, calibrated quality checks, output, verification by slug pattern. | Thresholds calibrated on labelled sets |
| **14. Pilot and proof** | 3–5 real business sites for 4–6 weeks; measured costs per plan; real verdicts; fixes from pilot feedback. | `docs/EVALUATION.md` complete; margins inside targets, or a pricing proposal in `QUESTIONS.md` |

---

## 8. Running it as a real business (fully automated)

- **Internal admin console** (team only, protected by role):
  - users, brands and plans;
  - job queues and failures with retry;
  - provider health;
  - spend by provider, by day and by customer;
  - refunds and credit adjustments, with an audit log;
  - feature flags;
  - support tickets from the assistant.

  It exists so the team can watch the system without touching it.
- **Alerts** (email, or Slack if configured):
  - spend cap reached;
  - provider error rate above the threshold;
  - nightly smoke test failure;
  - webhook failures;
  - job backlog;
  - backup failure.
- **Runbooks** in `docs/runbooks/` for:
  - a provider outage or model change;
  - payment webhook failures;
  - a stuck queue;
  - restoring from backup;
  - rotating keys;
  - handling a data deletion request.
- **Email deliverability:** SPF, DKIM and DMARC on the sending domain; unsubscribe on every non-billing email; bounce handling.
- **Legal pages** required by Stripe and Safepay: Terms, Privacy Policy, Refund Policy, Cookie notice. Write them plainly, matching the actual behaviour. Mark them "to be reviewed by the team" and list them in `QUESTIONS.md`.
- **Launch checklist:**
  - legal pages live;
  - payment providers approved;
  - backups tested;
  - alerts tested;
  - spend caps set;
  - SSRF tests passing;
  - evaluation targets met;
  - pilot reviewed.

---

## 9. Proving it works (`make eval`, results in `docs/EVALUATION.md`)

| # | Evaluation | Data | Target or use |
|---|---|---|---|
| 1 | Mention, rank and sentiment parsing | 100 hand-labelled answers | Mention accuracy ≥ 95%; report rank accuracy and sentiment macro-F1 |
| 2 | Accuracy Check | 50 labelled claims, two labellers | Report precision and recall of "contradicted" and Cohen's κ; show quality in the Accuracy Check tab |
| 3 | Fact-guard catch rate | About 50 passages with planted fake statistics and quotations | Report the catch rate; re-run whenever a model or prompt changes; investigate any drop |
| 4 | Edit-quality gates | All edits per run | Accepted, flagged and rejected shares; alert on jumps |
| 5 | Diagnosis | Known-problem pages plus the real-site corpus | Exactly the expected flags |
| 6 | JSON-LD validity | All generated blocks | 100% pass schema.org type checks |
| 7 | Repeatability | The same panel measured twice in one week | Share of engine pairs inside the bands; agreement statistics |
| 8 | API answers versus the consumer app | 30 questions, manual comparison | Documented gap shown as a standing note |
| 9 | Page Builder thresholds | Known good and thin sets | Classification accuracy; set the thresholds from it |
| 10 | Cost per task and per customer | `llm_calls` | Compare with the pricing model; propose changes if margins fall below target |
| 11 | Held-out study | Pilot sites | All verdicts with bands, reported honestly |
| 12 | Time to first value | Real sign-ups on staging | p50 and p90 minutes from URL to first snapshot |

---

## 10. How you work: the session protocol

Each Claude session has limited context and may start fresh. The `docs/` files are the project's memory.

**At the start of every session:**
1. Read `CLAUDE.md` (this file).
2. Read `docs/PROGRESS.md`, `docs/BACKLOG.md`, `docs/DECISIONS.md` and `docs/QUESTIONS.md`.
3. Read the SRS sections for the task.
4. Sync and branch (Section 13): `git switch main`, `git pull`, then `git switch -c <branch>`. If you are resuming a branch that has an open pull request, switch to it and pull instead.
5. State the task, the requirement IDs, the branch name and the plan in a few lines.

**For each task:**
1. **Ground yourself.** Read the relevant SRS sections, the matching prototype screen and the existing code.
2. **Verify facts that change:** provider APIs, prices, library versions. Check the official docs before coding against them.
3. **Write or extend the tests first** for anything involving money, limits, statistics, the fact guard or security.
4. **Implement in small, reviewable steps.** One concern per commit, with clear messages referencing requirement IDs.
5. **Run it:** tests, type checks, lint, and the app itself. For UI, open the page and compare it with the prototype in both themes and at 360 px. For pipelines, run them on a real or recorded site.
6. **Self-review the diff** against this checklist:
   - honesty (no placeholder numbers, no implied causation);
   - entitlements;
   - idempotency;
   - cost logging;
   - SSRF and injection;
   - RLS;
   - empty, error and locked states.
7. **Record:** update `PROGRESS.md` and `TEST_STATUS.md`, and add any `DECISIONS.md`, `SRS_CHANGES.md` or `QUESTIONS.md` entries.
8. **Ship:** push the branch and open or update its pull request (Section 13). Check CI and fix failures on the same branch.

**For high-risk work** (billing, the credit ledger, entitlements, the verdict statistics, the fact guard, the crawler's network layer), ask an independent reviewer (a separate subagent or session that did not write the code) to review the diff and tests before you mark it done.

**At the end of every session or phase**, write in `docs/PROGRESS.md`:
- what now works for a real user;
- tests added and their status;
- decisions (with D-IDs);
- measured costs;
- known gaps and risks;
- the pull request link and its CI status;
- the exact next task.

Never claim something works until a test or a real run shows it.

**Avoid:**
- building screens on mock data ahead of the real pipeline;
- huge commits;
- unlabelled stubs;
- calling paid APIs in tests;
- hard-coded prices, limits or model names;
- broad refactors without a decision entry;
- features no customer step needs.

---

## 11. Product reference (summary; the SRS is authoritative)

### Modules
- **M1 Crawler:** robots-aware, SSRF-safe crawl with a plan page cap; passages and embeddings; change detection; weekly re-crawl.
- **M2 Measurement:**
  - URL-only resumable setup with Back on every step, email verification first, and about 50 grouped questions;
  - one weekly run per question per engine in the plan, plus a re-run when an answer flips or the rate is between 20% and 80%;
  - shared cache; Measured Score per engine; Readiness; Google presence; CVI with Wilson bands;
  - "within noise" label; forecasts only after about 6 weekly points;
  - AI Queries, Accuracy Check, Website Scan and spot-checks.
- **M3 Competitors:** plan-limited chips; Share of Voice (share, 8-week change, rank, leader, snapshot bars with 95% brackets, weekly trend with Chart/Table toggle and model-change markers); Where they win; topic gaps; new competitor pages; keyword tables; Optimize routing; shared statuses.
- **M4 Improve Pages:** the nine-stage pipeline (stages 1–4 free, a credit reserved at stage 6); pages arrive from five places with "Why this task"; High, Medium and Low priorities; visible evidence list; key-point check; before/after; FAQ; JSON-LD; export and pull request; live detection; Measure tab.
- **M5 Blog Writer**, **M6 Page Builder** (Pro and above) and **M7 Off-Site** (citations only; drafts only).
- **M8:** dashboard, Results with held-out verdicts, weekly email, PDF (white-label on Agency), and the assistant (answers only from injected context, escalates).
- **M9:** public site, pricing, Documentation, blog.
- **M10:** accounts, plans, billing, Agency brands, Settings with seven tabs, history retention.

### Plans (configuration, never hard-coded)

| | Free | Starter | Pro | Agency |
|---|---|---|---|---|
| USD / PKR a month | $0 | $19 / Rs 3,999 | $49 / Rs 9,999 | $99 / Rs 20,999 |
| Brands | 1 | 1 | 1 | up to 5 |
| Competitors | 0 | 2 | 5 | 5 per brand |
| Questions | 10, probed once | 15 weekly | 40 weekly | 75, shared |
| Engines | Gemini | ChatGPT, Gemini, Perplexity | + Claude | + Claude |
| Spot-checks a month | 0 | 4 | 8 | 10 |
| Pages per scan | 10 | 50 | 100 | 100 per brand |
| Credits a month | 0 | 20 | 60 | 200, shared |
| Off-Site drafts a month | top 3 gaps shown, drafts locked | 30 | 150 | 500 |
| History kept | 30 days | 6 months | full | full |

Annual prices: Starter $190, Pro $490, Agency $990 (2 months free). On Agency, questions and credits are shared across brands. The Free plan has no Off-Site drafts (top 3 gaps shown, drafts locked) and no Improve Pages fixes or Blog Writer (view only). Claude answers appear only on Pro and Agency.

**Credits** pay only for AI writing; measuring never uses credits.

| Action | Credits |
|---|---|
| Rewrite a section | 2 |
| Article or refresh | 3 |
| Page Builder, per page | 2 |
| Suggest metadata | 1 |
| Off-Site draft | 0 (capped per plan) |

**Extras:**
- **Top-ups:** 10 credits for $5 / Rs 1,400, valid 12 months, spent after the monthly credits.
- **Extra questions:** 25 more for $15 / Rs 2,999 a month.
- **Trial:** 14 days of Starter, no card needed. On day 15 the account drops to Free unless a plan is chosen; data and history are kept.
- **Cancellation:** any time, no minimum term or fee; access continues to the end of the paid period, then Free.
- **Probing:** each prompt is re-checked once a week on every engine in the plan (about one-seventh of the prompts each day), plus one more run when an answer flips or the mention rate is 20–80%. That averages about 1.3 runs a week, not 2.
- **Spot-checks:** re-run up to 5 pinned prompts on all the plan's engines at once; they reset monthly.
- **Fair-use caps on free actions:** 5 website scans a day per brand; 2 competitor refreshes a day per section; Off-Site drafts 30, 150 and 500 a month on Starter, Pro and Agency; a daily global spend cap.
- **Credit rules:** the cost is shown before generating; credits are refunded if the provider fails or every proposed edit is rejected; unused monthly credits do not roll over; top-ups are spent after the monthly credits.

### Cost model (estimates from vendor prices of 11 Dec 2026; replace with measured `llm_calls` values after the first full weekly cycle)

| Plan | Cost at full use | Margin at full use | Cost at typical use | Margin at typical use |
|---|---|---|---|---|
| Starter ($19) | $6.67 | 65% | $5.20 | 73% |
| Pro ($49) | $19.97 | 59% | $15.42 | 69% |
| Agency ($99) | $44.54 | 55% | $34.90 | 65% |

- "Typical use" means 60% of credits used, half the spot-checks used and 20% of probes answered from the shared cache.
- Agency figures assume 10 brands with 5 competitors each. The plan caps Agency at 5 brands, so real cost should be lower: measure it.
- **Unit costs:** one prompt on 3 engines about $0.23 a month, on 4 engines $0.29; one credit about $0.05; one spot-check of 5 prompts $0.20 (3 engines) or $0.25 (4); one competitor about $0.08 a month.
- **Payment fees:** Stripe about 5.1% + $0.30 for international cards on subscriptions, and 0.5% more for Stripe Tax; Safepay 2.5%.
- **PKR plans** (about Rs 280 to the dollar): at the planned prices Starter is about 60% / 70% (full / typical), Pro about 49% / 62% and Agency about 45% / 58%. Thinner but positive. Never lower a PKR price without asking the team.
- **Fixed costs:** about $65 a month lean (Vercel $20, Supabase $25, Hetzner about $10.50, Serper about $8.30, domain about $1), about $116 safer. Move to the safer VPS once there are about 10 Agency accounts.
- **Add-on costs:** a 10-credit top-up costs about $1.05 including fees against $5; 25 extra prompts about $6.90 (3 engines) or $8.50 (4).
- Running every prompt twice a week would cut full-use margins to 55% / 46% / 43%. Do not do it.

**Plan changes:**
- **Upgrades** apply at once with a prorated charge.
- **Downgrades** apply at the next billing date; questions above the limit are paused, not deleted.
- **Agency to a single-brand plan** keeps one brand and archives the rest with their history.

---

## 12. Definition of done

A feature is done only when all of these hold:
- It meets its FR acceptance criteria and BRs, or a recorded decision replaces them.
- It serves a step of the value loop, and the pull request says how we will know it helped.
- It is enforced on the server for every plan, and the UI shows the correct lock, empty and error states.
- It shows only real or labelled data, with a source and date.
- It is idempotent and exact on money and credits.
- It degrades gracefully when a provider fails.
- It logs its cost and errors, and meets the NFR targets.
- It has passing unit and API tests, and an end-to-end test for its main flow.
- It is checked on at least one real or recorded real site.
- Its UI matches the prototype in both themes and at 360 px.
- It is documented for users if they see it.
- `PROGRESS.md` and `TEST_STATUS.md` are updated.
- Its pull request is open, CI is green, and the description follows the template (Section 13).

---

## 13. Git and GitHub workflow (how you work in this repository)

The repository is hosted on GitHub. `main` is protected: changes reach it only through a pull request with green CI. Work like a professional developer: small branches, small commits, a pull request for every task, and a green CI before anything is merged.

**Work without interrupting the team.** The team does not want to be asked about Git. Never ask permission to create a branch, commit, push, open a pull request, wait for CI or merge your own pull request: just do it, following the rules below. Ask the team only for the items in Section 3.4 (prices, paid sign-ups, legal identity, deleting customer data, removing a module, GitHub settings and secrets) and for real product questions about what to implement. Everything else is recorded in `docs/` and the pull request, and the work continues.

**One-time setup done by the team before the first session:** a GitHub repository, `gh auth login` on the machine, and `main` protected with "require a pull request" and "require status checks to pass" but **zero required approvals** (so Claude can merge its own pull request once CI is green).

### Branches
- One task, one branch, one pull request. Branch from an up-to-date `main`.
- Name branches `phase-<N>/<short-task>`, for example `phase-1/crawler-ssrf` or `phase-0a/plan`.
- Never commit to or push to `main`. Never force-push. Never rewrite history that has been pushed.
- **Keeping a branch up to date:** if `main` has moved, run `git fetch origin` and `git merge origin/main` on your own branch (do not rebase a branch that has been pushed, because that would need a force-push). Resolve conflicts, re-run the tests, then push normally. Rebasing is allowed only on a local branch that has never been pushed.

### Commits
- Small and focused: one concern per commit.
- Message format: `<type>(<area>): <what changed> [<IDs>]`. Types are feat, fix, test, docs, refactor, chore, ci and db. For example: `feat(crawler): block private IPs after redirects [FR-1.3, S-9]`.
- Before every push, run lint, type checks and the tests for the areas you touched. Don't push code you know is broken unless the pull request is a draft and says so.
- Push at least at the end of every task, and more often on long tasks, so the work is never only on one machine.
- Never commit secrets, `.env` files, tokens, customer data, or large generated files.

### Pull requests
- Open them with `gh pr create`. Start as a **draft** and mark the pull request ready only when CI is green and the self-review (Section 10) is done.
- Use `.github/pull_request_template.md`, which you create in Phase 0. Every pull request description contains:
  - Summary, and the requirement IDs it covers (FR, BR, UC, FT, D-IDs).
  - Value loop: which step it serves, what decision or action it enables, and how we will know it helped (Section 4).
  - Tests added and how to run them; evidence from a real or recorded site.
  - For UI: screenshots in light and dark themes and at 360 px.
  - Cost impact (new external calls, model IDs, expected cost per customer).
  - Risk level. For high-risk work (Section 10), the independent review result.
  - Decisions, SRS changes and questions added.
- Keep pull requests reviewable: aim for under about 400 changed lines of hand-written code. Split larger work into a series of pull requests.
- **Merging your own pull request.** When CI is green and the self-review is done, merge it yourself with `gh pr merge --squash --delete-branch`, then `git switch main && git pull`. Conditions:
  - never merge with a red or pending CI, and never use `--admin` or any way around branch protection;
  - high-risk work (Section 10) is merged only after the independent reviewer found no blocking problem, with the review result in the description;
  - a pull request that changes prices, plan limits, credit costs or billing live-mode settings is not merged until the team has answered the question in `QUESTIONS.md`.
- If someone leaves review comments, respond by pushing new commits to the same branch, then replying to say what changed.

### CI (GitHub Actions)
- `.github/workflows/ci.yml` runs on every pull request and every push to `main`: lint, type checks, unit and API tests, the end-to-end smoke test, the migration check, the dependency audit and a secret scan (gitleaks or similar).
- CI never calls paid APIs. It uses recorded fixtures and test-mode keys only.
- A red CI is the top priority on that branch. Never skip, disable or weaken a check or test to get to green (Section 3.3). If a check is wrong, fix it in its own commit and explain why in the pull request.
- Keep CI fast: cache dependencies, and run the slow live smoke test on a nightly schedule, not on every pull request.

### Secrets and settings
- `.env` is gitignored. `.env.example` is committed, lists every variable with a comment, and contains no real values.
- Secrets that CI needs go in GitHub Actions secrets, which the team adds. Ask for them in `QUESTIONS.md` by name; never ask for the values in chat.
- Phase 0 also creates `.github/dependabot.yml` (weekly updates for pip, npm, GitHub Actions and Docker) and `.claude/settings.json` with deny rules for reading `.env`, for `git push --force` (and `--force-with-lease`), for pushing directly to `main` and for `gh pr merge --admin`. Ordinary `git push` to a feature branch, `gh pr create` and `gh pr merge` are allowed, so no prompt interrupts the work.
- Ask the team before changing branch protection, repository settings, Actions secrets, GitHub Apps or webhooks, and before deleting any branch you didn't create.

### Files and size
- `inputs/` is read-only.
- Avoid committing files over about 5 MB. For the real-site corpus and recorded fixtures, compress them, or propose Git LFS in a decision entry.
- Generated types (`packages/shared`) are regenerated by a script and checked in CI, not edited by hand.

### Releases
- When a phase's exit check passes and its pull requests are merged, create the tag (`v0.<phase>.0`) and a GitHub release with notes, and record it in `docs/PROGRESS.md`.
- At the end of the project, the repository must have: a README (what Kyro is, architecture, setup, environment variables, how to run tests and the evaluation), a CHANGELOG, the `docs/` folder up to date, and a clean `main` with tagged releases.

### Backlog
- `docs/BACKLOG.md` is the source of truth. When the team asks, mirror items into GitHub Issues with labels `phase-<N>` and `area/<name>`, and link pull requests to them with `Closes #<n>`.

---

**Where to start:** read `docs/PROGRESS.md` and do the next task listed there. If it doesn't exist yet, start Phase 0 in three pull requests:
- **0a:** the plan and the `docs/` files (including the FYP date question in `QUESTIONS.md`).
- **0b:** the monorepo scaffold, local Docker, the CI workflows, the PR template, Dependabot and `.claude/settings.json`.
- **0c:** the Supabase schema and RLS migrations.

Phase 0 is done when `docs/IMPLEMENTATION_PLAN.md` is written, CI is green on `main`, the schema migrates, and the first entries are in `DECISIONS.md` and `QUESTIONS.md`.

---

## 14. Team rules added on 16 December 2026 (these override anything above)

### 14.1 No Claude attribution
- Never credit Claude or Anthropic as an author, co-author or contributor on GitHub or anywhere else.
- No `Co-Authored-By: Claude` trailers and no "Generated with Claude Code" lines in commits, squash-merge messages, pull requests, issues, releases, the README or the CHANGELOG.
- Before a squash merge, check the final commit message, because GitHub copies trailers from the branch commits.
- Commit with the Git identity configured on the machine. Never use a Claude or Anthropic name or email.

### 14.2 One phase per session
- Every phase runs in its own fresh session, in order: 0a, 0b, 0c, 1, 2, and so on to 14. Never run two phases in one session or two phases in parallel.
- At the end of a phase: merge its pull requests, update `docs/PROGRESS.md` with the exact next task, then stop. The next phase starts in a new session from `docs/PROGRESS.md`, not from the old conversation.
- To save tokens, search `docs/srs.md` and read only the sections the task needs. Read the whole SRS only in Phase 0a.

### 14.3 Response style: caveman
Follow the skill below in every chat reply, including in subagents, until the user says "stop caveman" or "normal mode". It applies to chat only. Write code, comments, commits, documentation and the FYP report in normal, complete English.

@.claude/skills/caveman/SKILL.md
