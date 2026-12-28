# Changelog

What each release added. Pull request numbers refer to https://github.com/kyro-geo/Kyro/pulls. Decisions (D-numbers) are in `docs/DECISIONS.md`.

Releases follow the phases of CLAUDE.md Section 7: `v0.<phase>.0` is tagged only when that phase's exit check passes. The exit checks of Phases 1, 3, 4, 5 and 6 need real engine keys, a Google test property with data or a real pull request, so `v0.1.0`, `v0.3.0`, `v0.4.0`, `v0.5.0` and `v0.6.0` do not exist yet. Their work is included in the next release that was tagged.

**The launch line is not met in any release below.** Every module is tested on fixtures and recorded provider replies; nothing has been measured with a real engine key, and payments run in test mode only.

## Unreleased (Phase 14: pilot and proof)

Phase 14 started without its inputs (engine keys, pilot businesses, labellers), as the team chose (D-103). It builds what makes the pilot runnable; the pilot itself has not run, so `v0.14.0` is not tagged.

- Tools and tests refuse a database that is not local unless `ALLOW_REMOTE_DATABASE_HOST` names its host for one command (#127, D-104).
- Faster pages: fewer trips to the database, a loading frame at once on every click, and the web app next to the database in London (D-124).
- A Connections step in setup for GitHub, Search Console and Analytics (D-125), and Google and GitHub buttons on the sign-in pages (D-126).
- The pilot runbook (`docs/runbooks/pilot.md`); evaluation 10 (cost per plan from `llm_calls`, against the pricing model) and evaluation 12 (time to first value), with their export (#128).
- Urdu text with the zero-width non-joiner is no longer refused; refusals under a counted limit carry the caller's code; the weekly email's Sources section is tested (#129).
- `docs/EVALUATION.md` with all 12 evaluations at their real status, `docs/TEAM_ACTIONS.md`, the launch checklist, this changelog and the README (#130 and the next pull requests).
- `PARSER_MODEL` can be a Claude model, and is by default, so a Claude key alone is enough to measure (D-111).
- Setup saves in one go and scans are faster; setup shows the steps of a running scan; Claude answers for countries that its search tool does not take (D-145).
- Sign-in is by email and password only (D-146).
- An optional second Anthropic key takes over when the first is refused (D-112).
- Topic gaps are found between sites of one trade; before, such sites showed none (D-144).

- Stripe test mode set up; Safepay sandbox checkout opens (D-109). The GitHub App and the Google client are connected and tested by hand (24 December 2026).
- Password reset, Cloudflare Turnstile on sign-up and the free scan, one free scan per website, full name, and the stored acceptance of the terms (D-113).
- The Blog Writer delivers articles again: the model is asked for the title, and ordinary words are not read as invented names (#166, D-142). The assistant answers through OpenRouter with its own key (#167, D-143).
- Two-factor sign-in with an authenticator app, checked by the API on every request (D-114).
- Dashboard: the Combined Visibility Index from the measured parts, every engine's score, the share of voice and a period menu for the Google data (D-115).
- Setup in six steps: about 50 questions in topics with checkboxes, advanced details that become the owner's facts, progress per engine, and the competitor step (D-116).
- Improve Pages: FAQs, JSON-LD and Evidence tabs with "Add fact", a preview of the fixed section and Copy HTML (D-117).
- AI Queries: "Test new query" asks a question now and tracks it from the next week (D-118).
- Support tickets: a Help page to ask the team, with the answers and the status; the team answers in the admin console (D-119).
- The assistant: answers about your own numbers on every screen, or passes the question to the team; off until the team turns it on (D-120).
- Search, status filter and sort in the tables of Blog Writer, Off-Site and Page Builder; "Cover this topic" for a new competitor page; answers per engine in Usage (D-121).
- The live site has a backend: the API and worker run on a team computer behind a tunnel (D-140, `docs/runbooks/run-the-backend.md`).
- Sign-up is open on the live site; the Turnstile check can be switched off and is off for now (D-133).
- "Get started" opens the plans, and a chosen plan is carried through sign-up to its own payment. The plan that was paid is set when the customer returns from Stripe, also without the webhook (D-134).
- The public pages know a signed-in person and show "Dashboard".
- No free trial: a new account is on Free, and Starter, Pro and Agency start with their payment. Free asks the recommended questions as they are, and a smaller plan pauses extra competitors (D-138).
- Each plan shows only its own history (30 days on Free, 6 months on Starter) without deleting anything, and Starter opens pull requests for blog articles (D-139).
- Blog articles have a contents list beside the text and a clearer layout, and passwords can be shown while signing in (D-141).
- Prices and plan details show on the public site also when the API cannot be reached; clearer Documentation with two new pages; a shorter footer (D-132).
- A new design of every page, with the board of questions and engines on the landing page and the dashboard; the screens after sign-in follow the layout of the prototype; an About page; the monthly report switch can be saved (D-129 to D-131). An earlier version, Vitrine, was merged (#157) and undone the same day.
- The monthly report email: on the 1st, a link to each measured brand's report (D-122).

## v0.13.0: Page Builder (23 December 2026)

- Patterns from tracked questions, templates with marked variables, CSV rows with validation, and a free estimate (#120, #121, D-100, D-101).
- Quality checks calibrated by evaluation 9 on 48 labelled made-up pages; similarity compares the text that changes per page (#122, D-102).
- Paid generation at 2 credits a page, charged only for delivered pages, with the fact guard on every row (#123).
- Preview, ZIP download with checked JSON-LD, and verification by slug pattern (#124, #125); the screen (#126).

## v0.12.0: keywords, alerts and Agency (23 December 2026)

- Agency brands: add without replacing, delete by typed domain, a switcher, Settings > Brands, and pooled limits (#112, #114).
- DataForSEO and Serper adapters behind flags, and keyword tables with opportunities (#113, #115, D-094). They stay off until the team approves the providers (Q-023).
- New competitor pages from a daily sitemap diff, with an alert email (#116).
- PDF report from a print page, white label on Agency (#117).
- Alerts for a score change beyond the band and for usage near a limit (#118).

## v0.11.0: Off-Site (23 December 2026)

- Citation gaps from stored citations, with statuses and the screen (#105, D-089, D-090).
- Listing and outreach drafts with live checks, the fact guard and the monthly cap (#106).
- The Reddit panel from stored citations only: Kyro never requests Reddit, and CI checks it (#107, D-012).
- Reddit reply drafts with a disclosure and a daily pace (#108); reviews from cited review pages, and review requests that the owner sends (#109).
- Summary, weekly changes and Verified by the weekly job (#110).

## v0.10.0: Blog Writer (23 December 2026)

- Topics table and a free brief (#97, D-085, D-086); metered article generation with the fact guard on every passage (#98).
- Drafts, history, Write my own, free checks and a limited discard refund (#99, D-087).
- Suggest metadata for 1 credit (#100); copy, download and the article pull request on Pro (#101).
- Detection of the published article and verification with its target questions (#102); the screen (#103); the fact-guard catch rate on articles (#104, D-088).

## v0.9.0: public site, email and legal (22 December 2026)

- Public site frame, the Terms, Privacy, Refund and Cookie drafts, and no indexing before launch (#91, D-081, D-082).
- Landing and pricing pages from the plans configuration, in USD and PKR, monthly and yearly (#92).
- Documentation and the Learn GEO blog (#93).
- The Notifications tab and a signed one-click unsubscribe (#94, D-083).
- The weekly email, and Resend bounce and complaint handling (#95, D-084). Nothing is sent until the sending domain exists (Q-019).

## v0.8.0: billing and account (22 December 2026)

- Stripe webhooks verified and applied exactly once (#83, D-074); Stripe events and the Plan & billing actions, in test mode only (#85).
- The 14-day trial, and plan changes that archive and pause but never delete (#84, D-076).
- An unverified Safepay adapter and PKR prepaid periods, off by default (#86, D-075).
- The Plan & billing and Usage tabs (#87); export my data, delete account, and history retention that only counts (#88).
- Billing emails: receipt, failed payment with the grace end, renewal reminder (#89, D-079).

## v0.7.0: Results, with Phases 3 to 6 built (22 December 2026)

The exit checks of Phases 3, 4, 5 and 6 are still open, so this release also carries their work.

- **Phase 3, measurement core:** Gemini, Perplexity and Claude adapters (#33, #34, #36, D-041 to D-043); the weekly schedule with re-runs (#37); the score from each question's first weekly run, CVI and the rolling score (#35, D-044); the shared answer cache behind a flag and model-change markers (#39); score changes labelled real or within noise (#40); pins, spot-checks and the AI Queries screen (#41, #42); the Website Scan (#43); the Accuracy Check (#44); the evaluation harness (#38).
- **Phase 4, Google data:** read-only GA4 and Search Console with encrypted tokens, a daily import, dashboard cards and the Connections tab (#46, #48 to #52, D-051, D-052).
- **Phase 5, competitors:** chips and competitor crawls (#54); Share of Voice with an 8-week trend and Where they win (#55, D-055); topic gaps and Optimize routing (#56); the screen (#57).
- **Phase 6, Improve Pages:** diagnosis and Fix first (#60); the evidence store (#61); the fact guard with evaluation 3 (#62, D-060); the writing model and paid rewrites charged on delivery (#63, #64, D-061, D-062); JSON-LD with a schema.org check (#67, D-063); change sets and export (#66, D-064); pull requests through a GitHub App, never the default branch (#68, D-065); applied detection and the Measure tab (#69, D-066); the screen (#70); FAQ pairs and heading suggestions (#73, D-067); connecting GitHub in Settings (#72).
- **Phase 7, Results:** the held-out verdict method chosen by simulation (#76, D-070); held-out questions frozen when a change set is made (#77, D-071); weekly verdicts (#78, D-072); the Results screen and dashboard summary (#79); the verdict in the Measure tab (#80).
- Team fixes from testing: an upgrade prompt at the competitor limit, the dashboard note, and re-adding a competitor during its first read.

## v0.2.0: foundations, with Phase 1 built (17 December 2026)

Phase 1's exit check (three real sites with a real engine) is still open, so this release also carries its work.

- **Phase 1, thin slice:** the network guard against private addresses (#14); the migration script (#15); the crawler within robots.txt and the page limit (#16); readiness scoring (#17); ChatGPT measurement with parsing, the Wilson band and daily caps (#18); accounts, brands and the jobs from an address to a score (#19); sign-up, setup and the first dashboard (#20).
- **Phase 2, foundations:** the entitlement service with HTTP 402 (#21); the credit ledger that reserves, charges on delivery and releases (#22); spend alerts and caps (#23); Google and GitHub sign-in, off until the apps exist (#24); Settings with seven tabs (#25, #26); the admin console with roles and an audit log (#27, #28).

## v0.0.0: plan, scaffold and database (17 December 2026)

- **Phase 0a:** the implementation plan, the searchable SRS, and the decisions, questions, backlog and test-status documents (#1).
- **Phase 0b:** repository files and deny rules, the FastAPI service and Celery worker, the Next.js app with generated API types, Docker Compose, CI, Dependabot and the pull request template (#2 to #5, #7).
- **Phase 0c:** the Supabase schema with Row Level Security on every user table: core, money, measurement, content and operations (#8 to #12).
