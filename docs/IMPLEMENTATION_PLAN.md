# Kyro implementation plan

Written in Phase 0a on 16 December 2026, from `CLAUDE.md` v5.1, the SRS v1.7 (`docs/srs.md`) and the UI prototype (`inputs/Kyro_product.html`).

This plan says where every requirement is built and when. It does not repeat the requirements: read them in `docs/srs.md`. Decisions are in `docs/DECISIONS.md` (D-nnn), open questions in `docs/QUESTIONS.md` (Q-nnn), document corrections in `docs/SRS_CHANGES.md` (SC-nn).

**How the inputs were read.** The SRS was read in full as text. The prototype was read in full as code and text, not compared visually in a browser; each UI phase must do that for its own screens.

**Coverage.** `python scripts/check_plan_coverage.py` fails if an FR, BR, UC, screen, API or NFR in the SRS has no row in the tables below.

## 1. State of the project

- No application code existed when this plan was written. The SRS says modules are "Implemented" and sprints "Completed"; that is not true of this repository (D-006).
- `main` has no branch protection (Q-002), and no CI exists until Phase 0b.
- The FYP submission date is unknown (Q-001). Until it is given, the order in Section 2 is a sequence without dates.

## 2. Phases

| Phase | Builds | Pull request series | Exit check |
|---|---|---|---|
| 0a | Plan and documents | one | Every ID mapped; documents merged |
| 0b | Monorepo scaffold, local Docker, CI, templates | scaffold; CI; repository files | CI green on a pull request and on `main` |
| 0c | Supabase schema and Row Level Security | core tables; measurement tables; tasks and content; money and admin; policies and tests | A fresh database migrates; the two-account test leaks 0 rows |
| 1 | Thin slice | network guard; crawler; auth and brand; readiness; first adapter; parsing and scoring; dashboard | On 3 real sites, true mentions and sources appear within 10 minutes |
| 2 | Foundations | plans and entitlements; ledger; spend guard; sign-in providers; Settings shell; admin console | Entitlement and ledger tests pass, including concurrency |
| 3 | Measurement core | adapters (one each); scheduler; cache; CVI and bands; setup flow; AI Queries; Accuracy Check; Website Scan | Parser and accuracy targets met; repeatability and cost per probe recorded |
| 4 | Google data | OAuth; import; cards and graphs; Connections | Matches Google's own screens on a test property |
| 5 | Competitors | chips and crawl; Share of Voice; where they win and topic gaps; Optimize routing | FT-102 passes; every value traces to stored answers |
| 6 | Improve Pages | diagnosis; evidence and context pack; fact guard; generation; export; GitHub; detection and Measure tab | Fact-guard and schema targets met; no write to a default branch |
| 7 | Results | assignment; verdicts; screen and report | Verdicts match a hand calculation |
| 8 | Billing and account | Stripe; Safepay; trial and plan changes; add-ons; Settings tabs; retention | Replay and double-delivery tests pass |
| 9 | Public site, email, legal, assistant | landing and pricing; Documentation and blog; legal pages; weekly email; free audit; assistant and tickets | Launch line met |
| 10 | Blog Writer | topics; generation; editor; output and detection | Catch rate on articles; credits correct |
| 11 | Off-Site | citation gaps and listings; Reddit panel; replies; reviews; weekly changes | No Reddit fetch in the code; draft checks enforced |
| 12 | Keywords, new-page alerts, Agency, PDF | providers; tables; alerts; brands; PDF | Pooled-limit tests; estimates labelled |
| 13 | Page Builder | patterns; template; rows and checks; output | Thresholds calibrated on labelled sets |
| 14 | Pilot and proof | pilot support; evaluation; outcome check | `docs/EVALUATION.md` complete |

**Deadline rule.** When Q-001 is answered, count back from the date. Results need a change to be live, then at least three weekly snapshots, and the pilot needs four to six weeks. So the pilot sites should be enrolled as soon as Phase 3 measures weekly, not at Phase 14. If time is short, build a thin demonstrable version of each module first, then return for launch quality. Cut in this order: extra languages, the fourth engine, polish, Page Builder breadth, keyword provider.

## 3. Components

| Component | Path | Main contents |
|---|---|---|
| Web app | `apps/web` | Public site, app, admin console, lock components, typed API client |
| API | `apps/api` | Routers; services for entitlements, ledger, scoring, tasks, billing; adapters |
| Workers | `apps/worker` | Crawl, probe, parse, score, import, email and retention jobs; beat schedule |
| Shared types | `packages/shared` | Types generated from OpenAPI, checked in CI |
| Database | `supabase` | Migrations, policies, `seed_demo.sql` for demo mode only |
| Evaluation | `eval` | Labelled sets, harness, reports |
| Infrastructure | `infra` | Docker Compose, deployment, backups |

The SRS algorithms land here:

| Algorithm | Subject | Phase |
|---|---|---|
| 1 | Measured Score per engine | 1 |
| 2 | Wilson band and alert rule | 1 (band), 3 (alert) |
| 3 | Credit reservation, charge and refund | 2 |
| 4 | Daily probe selection and sampling | 3 |
| 5 | Readiness Score and CVI | 1 (Readiness), 3 (CVI) |
| 6 | Edit validation (fact guard) | 6 |
| 7 | Accuracy Check | 3 |
| 8 | Passage indexing and page diagnosis | 1 (indexing), 6 (diagnosis) |
| 9 | Task routing and prioritization | 6 |
| 10 | Held-out verdict | 7 |
| 11 | Reddit thread Visibility Score | 11 |
| 12 | Optimize routing | 5 |
| 13 | Page Builder quality checks | 13 |
| 14 | Entitlement check | 2 |
| 15 | Plan change | 8 |
| 16 | Share of Voice snapshot and trend | 5 |

## 4. Functional requirements

Where two phases are listed, the first delivers a working part and the last completes the requirement.

#### M1 Web Crawler

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-1.1 | Crawl website pages | crawler service, `worker/crawl` | 1 | 10 pages in Phase 1, plan cap from Phase 2 |
| FR-1.2 | Crawl page limit and timeout | crawler service, entitlements | 1, 2 | The Free cap is 10, not 20 (C-01) |
| FR-1.3 | URL validation | URL guard and network layer (SSRF) | 1 | High risk. Check every DNS answer and every redirect, including requests made by the browser |
| FR-1.4 | Crawl concurrency limit | crawl queue, Redis locks | 1 | The limit is 5 scans a day per brand (C-06) |
| FR-1.5 | Real-time queue position | crawl status API, scan screen | 1 | Cut first if time is short |
| FR-1.6 | Extract and store content | extraction service | 1 |  |
| FR-1.7 | Thin content flagging | extraction service | 1 |  |
| FR-1.8 | Weekly automatic re-crawl | Celery beat, crawler | 3 | Weekly re-crawl only for brands on a weekly plan (C-07) |
| FR-1.9 | robots.txt compliance and excluded-path report | robots service, scan screen | 1 | Excluded paths are missing from the prototype (G-02) |
| FR-1.10 | Passage indexing and rendered-page storage | passage indexer, pgvector | 1, 6 | Readiness needs passages in Phase 1. Has no specification block in the SRS (G-01) |

#### M2 Query Simulator

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-2.1 | URL-only setup, business profile and prompt generation | setup flow, profile extractor, question generator | 1, 3 | Phase 1 creates a brand and 10 questions; Phase 3 adds the full flow |
| FR-2.2 | Shared Postgres cache for generic prompts | shared cache | 3 | Key and table change (D-008). Blocked for Gemini until Q-003 is answered |
| FR-2.3 | Combined Visibility Index computation | scoring service | 3 | Label and re-weight when a component is missing |
| FR-2.4 | AI Queries results table | AI Queries screen, probe results API | 3 | A basic list appears in Phase 1 |
| FR-2.5 | Score-change email alert | alert service, Resend | 3 | Rarely fires on small panels (W-03) |
| FR-2.6 | Search-enabled engine probing | engine adapters | 1, 3 | One adapter in Phase 1, the rest in Phase 3 (D-011) |
| FR-2.7 | Measured Score per engine | scoring service | 1, 5 | Measured Score in Phase 1, Share of Voice in Phase 5 (D-009) |
| FR-2.8 | Probe sampling and scheduling | probe scheduler | 3 | One run plus a re-run. The first measurement runs at once, not by weekly slice |
| FR-2.9 | Readiness scoring rubric | readiness rubric | 1 | Raw cosine similarity needs calibration (W-05) |
| FR-2.10 | Google presence signal | SERP adapter, scoring service | 3 | Serper account needed (Q-006) |
| FR-2.11 | Weekly snapshot and 4-week rolling score | scoring service, dashboard | 3 |  |
| FR-2.12 | Editable prompt panel | setup flow, question manager | 3 | Pooled limit for Agency is enforced by the Phase 2 ledger |
| FR-2.13 | Accuracy Check | accuracy service | 3 | Creates a task; the Improve Pages workspace follows in Phase 6 |
| FR-2.14 | Setup run rules, Back navigation and first analysis | setup flow | 3 | The trial makes the Free path unreachable at sign-up (C-08) |
| FR-2.15 | Website Scan: eligibility first | Website Scan screen | 3 | The index check shows a connect prompt until Phase 4 |
| FR-2.16 | Spot-checks | spot-check service | 3 |  |

#### M3 Competitor Intelligence

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-3.1 | Your competitors: suggestion, acceptance and crawl | competitor service, Competitors screen | 5 | Suggestions are already collected in setup (Phase 3) |
| FR-3.2 | AI visibility and Share of Voice (snapshot and weekly trend) | Share of Voice service, Competitors screen | 5 | Algorithm 16. Every change carries a noise label (D-009) |
| FR-3.3 | Competitor topic and entity gaps | topic-gap service (clustering) | 5 |  |
| FR-3.4 | Citation gaps | citation service | 5, 11 | Data in Phase 5, Off-Site screen in Phase 11 |
| FR-3.5 | New competitor pages | daily sitemap diff | 12 | Pro and Agency |
| FR-3.6 | Keyword opportunities | keyword adapter (DataForSEO) | 12 | Provider approval needed (Q-006) |
| FR-3.7 | Keyword improvement | keyword service, Search Console data | 12 | Search Console rows need only Phase 4 and can ship earlier |
| FR-3.8 | Optimize routing and task status | Optimize routing, shared tasks | 5 | Algorithm 12. Blog Writer targets wait as tasks until Phase 10 (G-05) |
| FR-3.9 | Competitors page controls and data labels | Competitors screen | 5 |  |

#### M4 Content Optimizer (Improve Pages)

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-4.1 | Task routing and prioritization | task routing | 6 | Algorithms 9 and 12 |
| FR-4.2 | Passage-level evidence-informed rewrite | rewrite service | 6 | High risk with FR-4.8 |
| FR-4.3 | FAQ pair generation | FAQ generator | 6 | Credit cost is not stated (Q-005) |
| FR-4.4 | Heading and entity description suggestions | heading and entity suggestions | 6 |  |
| FR-4.5 | JSON-LD schema generation | JSON-LD builder | 6 | LocalBusiness is needed too, only with real address data |
| FR-4.6 | One-click content export | export service | 6 | HTML, text, Word |
| FR-4.7 | GitHub pull request of optimized content | GitHub App integration | 6 | GitHub App, not OAuth (D-007) |
| FR-4.8 | Edit validation (fact guard) | edit validation (fact guard) | 6 | High risk. Verdict rules settled in D-014 |
| FR-4.9 | Version history, simulated prediction and Measure tab | version history, Measure tab | 6, 7 | The simulated prediction stays off (D-013) |
| FR-4.10 | Page diagnosis and Diagnostics tab | diagnosis service, Diagnostics tab | 6 |  |
| FR-4.11 | Context pack | context pack builder | 6 |  |
| FR-4.12 | Evidence store and visible evidence list | evidence store | 3, 6 | Owner facts are stored from setup onwards |
| FR-4.13 | Shared task status, apply detection and stale-edit check | shared tasks, live-change detection | 6 | The task tables exist from Phase 0c |

#### M5 Blog Writer

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-5.1 | Topics table | Blog Writer topics | 10 |  |
| FR-5.2 | Brief step and article generation | article generation | 10 |  |
| FR-5.3 | Article editor, preview and side panel | article editor | 10 | Sanitise HTML; never run article scripts |
| FR-5.4 | Article output | article output | 10 | Pull requests on Starter and above (C-11) |
| FR-5.5 | Write my own mode | Write my own mode | 10 |  |
| FR-5.6 | Article publication detection and verification | publication detection | 10 |  |

#### M6 Page Builder

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-6.1 | Pattern detection (Page Builder: service and area pages) | pattern detection | 13 | Locked page on Free and Starter (C-12) |
| FR-6.2 | Reusable page template generation | template builder | 13 |  |
| FR-6.3 | Batch page generation from variable data | row validation, renderer | 13 |  |
| FR-6.4 | Batch size and credit enforcement | batch limits, credit ledger | 13 | Batch size is not in Table 3.3 (Q-005) |
| FR-6.5 | Credit usage estimate | estimate step | 13 |  |
| FR-6.6 | ZIP export of generated pages | ZIP export | 13 |  |
| FR-6.7 | Page quality checks (similarity, unique share, unique facts) | page quality checks | 13 | Algorithm 13. Thresholds need calibration (W-08) |
| FR-6.8 | Page Builder preview, metadata, schema and verification | preview, metadata, verification | 13 |  |

#### M7 Off-Site

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-7.1 | Citation gaps and Listing workspace | citation gaps, Listing workspace | 11 |  |
| FR-7.2 | Reviews | review requests | 11 | Neutral wording, no review gating (D-015) |
| FR-7.3 | Subreddits cited | subreddit list from citations | 11 |  |
| FR-7.4 | Drafting with live checks | drafting service with live checks | 11 |  |
| FR-7.5 | Off-page progress tracker | Off-Site progress | 11 |  |
| FR-7.6 | Reddit mention monitor (future work) | none: labelled "needs a Reddit connection, not enabled" | 11 | Not built (D-012) |
| FR-7.7 | Reddit panel from cited posts | Reddit panel from citations | 11 | Algorithm 11 |
| FR-7.8 | Fix Reddit reply workspace | reply workspace | 11 | Daily limit not defined (Q-005) |
| FR-7.9 | Weekly changes | weekly citation diff | 11 |  |

#### M8 Reports and Analysis

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-8.1 | Main dashboard | dashboard | 1, 3, 4, 7 | Basic in Phase 1; estimated competitor data waits for Phase 12 |
| FR-8.2 | Automated weekly email | weekly email | 9 |  |
| FR-8.3 | Exportable PDF audit report | PDF report | 12 | White-label on Agency only (C-10) |
| FR-8.4 | Before/after report with Search Console | before/after report | 7 |  |
| FR-8.5 | Floating in-app AI assistant | assistant | 9 | No phase in the brief (D-010) |
| FR-8.6 | Assistant live-data context injection | assistant context builder | 9 |  |
| FR-8.7 | Assistant human escalation and support tickets | support tickets | 9 | Has no specification block in the SRS (G-01). Not in the prototype |
| FR-8.8 | Results: did each change work? | verdict service, Results screen | 7 | High risk. Algorithm 10 (W-01) |
| FR-8.9 | Google Analytics 4 and Search Console connection | Google integration, daily import | 4 | Google app verification takes time (Q-006) |
| FR-8.10 | Outcome check and niche-ranked advice (experiment) | outcome check | 14 | Needs weeks of GA4 and score data |

#### M9 Public site

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-9.1 | Public marketing page | public site | 9 |  |
| FR-9.2 | Regional SME query optimization | public site SEO | 9 |  |
| FR-9.3 | Self-serve sign-up flow | sign-up flow | 1, 9 |  |
| FR-9.4 | Pricing section with currency and billing toggles | pricing section from plan configuration | 9 |  |
| FR-9.5 | Documentation pages | Documentation | 9 | The prototype defines Google presence wrongly (C-13) |
| FR-9.6 | Free audit | free audit | 9 | No new AI calls before email verification (D-016) |
| FR-9.7 | Learn GEO blog | blog | 9 | The sample articles and dates need a real review |

#### M10 Accounts, plans and billing

| FR | Title | Component | Phase | Note |
|---|---|---|---|---|
| FR-10.1 | User registration and login | Supabase Auth, session handling | 1, 2, 8 | Email in Phase 1, Google and GitHub in Phase 2, two-factor and sessions in Phase 8 |
| FR-10.2 | Plans, limits and feature gates | plans configuration, entitlement service | 2 | High risk |
| FR-10.3 | Per-billing-cycle usage tracking | usage ledger | 2 | High risk (D-017) |
| FR-10.4 | Upgrade prompt at plan limit | upgrade prompt | 2 |  |
| FR-10.5 | Payments (USD and PKR) | billing service, Stripe and Safepay adapters | 8 | High risk. Test and sandbox mode only (Q-004) |
| FR-10.6 | Upgrade, downgrade, cancel | billing service | 8 | High risk. Algorithm 15 |
| FR-10.7 | Credit reservation, charge and refund | credit ledger | 2 | High risk. Algorithm 3 (D-017) |
| FR-10.8 | Spend caps | spend guard, `llm_calls` | 1, 2 | Logging starts with the first paid call in Phase 1 |
| FR-10.9 | Settings: Profile | Settings: Profile | 2 |  |
| FR-10.10 | Settings: Plan & billing | Settings: Plan & billing | 8 |  |
| FR-10.11 | Settings: Usage | Settings: Usage | 8 |  |
| FR-10.12 | Theme toggle | theme toggle | 1 |  |
| FR-10.13 | Brands and brand switcher | brands and switcher | 12 | The schema supports many brands from Phase 0c |
| FR-10.14 | Plan entitlements and lock states | entitlement service, lock states | 2 | High risk |
| FR-10.15 | Trial and yearly billing | trial and yearly billing | 8 |  |
| FR-10.16 | Top-ups and add-ons | top-ups and add-ons | 8 |  |
| FR-10.17 | Settings: Connections | Settings: Connections | 4, 6 | GitHub is added in Phase 6 |
| FR-10.18 | Settings: Notifications | Settings: Notifications | 8 |  |
| FR-10.19 | Settings: Security & data | Settings: Security & data | 2, 8 | Shell in Phase 2; export and deletion in Phase 8 |
| FR-10.20 | History retention by plan | retention job | 8 | Also applies to raw answers (C-09) |

## 5. Business rules

"All" means the rule is checked in the self-review of every later pull request.

| BR | Rule in short | Enforced by | Phase |
|---|---|---|---|
| BR-1 | CVI formula and the "Readiness (estimate)" label | scoring | 3 |
| BR-2 | Thin page is under 300 words | extraction | 1 |
| BR-3 | Crawl limits | crawler, entitlements | 1, 2 |
| BR-4 | robots.txt under Kyro's own user agent | robots service | 1 |
| BR-5 | Shared cache holds generic questions only | shared cache | 3 |
| BR-6 | Competitor limits | entitlements | 2, 5 |
| BR-7 | Credit costs | plans configuration, ledger | 2, 6 |
| BR-8 | Batch limits and estimate | Page Builder | 13 |
| BR-9 | Weekly re-crawl, competitor page alerts, weekly email | beat jobs | 3, 9, 12 |
| BR-10 | Alert only beyond the band | alerts | 3 |
| BR-11 | Four plans, prices from configuration | plans configuration | 2, 8 |
| BR-12 | Reserve, charge on delivery, release | credit ledger | 2 |
| BR-13 | Users see only their own data | Row Level Security | 0c, all |
| BR-14 | Pull requests only | GitHub App | 6 |
| BR-15 | Off-site drafts only | Off-Site | 11 |
| BR-16 | No Reddit API or scraping | none built | 11 |
| BR-17 | Export, correction, deletion | account data service | 8 |
| BR-18 | Stripe and Safepay | billing | 8 |
| BR-19 | Export as files, no CMS publishing | export service | 6 |
| BR-20 | Per-run values and Measured Score | scoring | 1 |
| BR-21 | Engines per plan, "across tracked engines" label | entitlements, scoring | 2, 3 |
| BR-22 | One weekly run plus a re-run | scheduler | 3 |
| BR-23 | Rolling score, model markers, forecast rule | scoring, dashboard | 3 |
| BR-24 | Readiness weights | readiness rubric | 1 |
| BR-25 | Fact guard | edit validation | 6 |
| BR-26 | Accuracy verdicts with quoted evidence | accuracy service | 3 |
| BR-27 | No promised outcome | all screens and copy; CI copy check | 1, all |
| BR-28 | Users control their questions; pinned stay | question manager | 3 |
| BR-29 | Off-page data from citations | citation service | 5, 11 |
| BR-30 | Spend cap, per-user limits, cost log | spend guard | 1, 2 |
| BR-31 | Content of the Free plan | entitlements, free audit | 2, 9 |
| BR-32 | Stages 1 to 4 are free | diagnosis, ledger | 6 |
| BR-33 | Assistant answers only from context | assistant | 9 |
| BR-34 | Four shared statuses | shared tasks | 0c, 5 |
| BR-35 | Priority label and evidence line | shared tasks | 3, 6 |
| BR-36 | Verdict rules | verdict service | 7 |
| BR-37 | Google data is read-only and the user's own | Google integration | 4 |
| BR-38 | The user publishes, posts and sends | all drafting screens | 6, 11 |
| BR-39 | Reddit draft rules, no incentivised reviews | drafting service | 11 |
| BR-40 | Setup runs once, resumes, Back on every step | setup flow | 3 |
| BR-41 | Page Builder honesty rules | Page Builder | 13 |
| BR-42 | Real data only, source and date shown | all screens | 1, all |
| BR-43 | Evidence order of fixes | task routing | 6 |
| BR-44 | Fair-use limits | entitlements | 2, 5 |
| BR-45 | Observations after two snapshots, "observed after" | Measure tab | 6, 7 |
| BR-46 | Server-side entitlements with HTTP 402 | entitlement service | 2 |
| BR-47 | Agency pooling and archiving | ledger, brands | 2, 12 |
| BR-48 | 14-day Starter trial | billing | 8 |
| BR-49 | History retention | retention job | 8 |
| BR-50 | Single-user accounts | auth | 2 |
| BR-51 | No measurement before email verification | auth, measurement | 1 |
| BR-52 | Plan-change rules, 7-day grace | billing | 8 |
| BR-53 | Add-ons, no overages | billing, ledger | 8 |

## 6. Screens

| Screen | Name | Prototype route | Component | Phase |
|---|---|---|---|---|
| S-1 | Landing page | `#home`, `#learn`, `#read` | public site | 9 |
| S-2 | Documentation | `#docs` | public site | 9 |
| S-3 | Sign-up and login | `#signup`, `#login` | auth screens | 1, 2 |
| S-4 | Dashboard | `#dashboard` | dashboard | 1, 3, 4, 7 |
| S-5 | AI Queries, with the Accuracy Check tab | `#queries` | AI Queries | 3 |
| S-6 | Website Scan | `#scan` | scan screen | 1, 3 |
| S-7 | Competitors | `#competitors` | Competitors | 5, 12 |
| S-8 | Improve Pages | `#improve` | page workspace | 6 |
| S-9 | Blog Writer | `#blog` | article editor | 10 |
| S-10 | Page Builder | `#pages` | Page Builder | 13 |
| S-11 | Off-Site | `#offsite` | Off-Site | 11 |
| S-12 | Reports | no screen (G-02) | export actions on Dashboard and Results | 7, 12 |
| S-13 | Settings, seven tabs | `#settings`, `#billing` | Settings | 2, 4, 8 |
| S-14 | Assistant | floating panel, without tickets (G-02) | assistant panel | 9 |
| S-15 | Setup flow, six steps | `#setup` | setup flow | 1, 3 |
| S-16 | Results | `#results` | Results | 7 |
| S-17 | Brand switcher | header menu | app shell | 12 (single brand shown from 1) |
| S-18 | Lock states | page, card, button, sidebar | lock components | 2 |

Not in the SRS or the prototype but required by the brief: the **internal admin console** (first version in Phase 2, extended in 8 and 9) and the **legal pages** (Phase 9).

## 7. Use cases

| UC | Use case | Phase |
|---|---|---|
| UC-1 | Register and add brand | 1, 3 |
| UC-2 | Run visibility measurement | 1, 3 |
| UC-3 | Edit prompt panel | 3 |
| UC-4 | Optimize a page | 6 |
| UC-5 | Review Accuracy Check | 3 |
| UC-6 | Upgrade plan | 8 |
| UC-7 | Run free audit | 9 |
| UC-8 | View dashboard | 1, 3, 4 |
| UC-9 | Manage competitors and gaps | 5 |
| UC-10 | New competitor page alert | 12 |
| UC-11 | Generate blog article | 10 |
| UC-12 | Generate programmatic pages | 13 |
| UC-13 | Follow off-page plan | 11 |
| UC-14 | Monitor Reddit mentions | not built (D-012) |
| UC-15 | Export PDF and before/after report | 7, 12 |
| UC-16 | Ask the assistant | 9 |
| UC-17 | Open a GitHub pull request | 6 |
| UC-18 | Cancel or downgrade | 8 |
| UC-19 | Manage account data | 8 |
| UC-20 | Monitor spend and cost log | 2 |
| UC-21 | Weekly re-crawl | 3 |
| UC-22 | Review crawl report | 1 |
| UC-23 | View Readiness Score | 1 |
| UC-24 | Score-change alert | 3 |
| UC-25 | Generate FAQ and JSON-LD | 6 |
| UC-26 | View public pages | 9 |
| UC-27 | Check whether a change worked | 7 |
| UC-28 | Draft a Reddit reply | 11 |
| UC-29 | Get listed on a cited source | 11 |
| UC-30 | Connect GA4 and Search Console | 4 |
| UC-31 | Optimize from a keyword row | 12 |
| UC-32 | Write my own article | 10 |
| UC-33 | Switch or add a brand | 12 |
| UC-34 | Buy a top-up or extra questions | 8 |
| UC-35 | Start and end a trial | 8 |
| UC-36 | Run a spot-check | 3 |

## 8. API routes

Seven routes are defined twice in the SRS. D-018 keeps one of each.

| API | Purpose and change | Phase |
|---|---|---|
| API-1 | Replaced by API-48 | 1 |
| API-2 | Crawl status | 1 |
| API-3 | List questions | 1 |
| API-4 | Edit questions | 3 |
| API-5 | Replaced by API-50 | 3 |
| API-6 | Scores | 1 |
| API-7 | Probe results | 1 |
| API-8 | Readiness | 1 |
| API-9 | Claims | 3 |
| API-10 | Generate edits | 6 |
| API-11 | Export content | 6 |
| API-12 | Open pull request | 6 |
| API-13 | Competitors | 5 |
| API-14 | Replaced by API-38 | 10 |
| API-15 | Page batch | 13 |
| API-16 | Off-page targets | 11 |
| API-17 | Assistant | 9 |
| API-18 | PDF report; gated request returns 402, not 403 | 12 |
| API-19 | Replaced by API-39 | 2 |
| API-20 | Replaced by API-42 | 8 |
| API-21 | Replaced by API-46 | 8 |
| API-22 | Free audit | 9 |
| API-23 | Diagnostics | 6 |
| API-24 | Optimization tasks | 6 |
| API-25 | Edits with verdicts | 6 |
| API-26 | Evidence store | 3, 6 |
| API-27 | Mark published | 6 |
| API-28 | Change effect | 7 |
| API-29 | Start or resume setup | 3 |
| API-30 | Setup step | 3 |
| API-31 | Replaced by API-51 | 5 |
| API-32 | Keywords | 12 |
| API-33 | Task status | 5 |
| API-34 | Verdicts | 7 |
| API-35 | Google connection; a callback route is missing | 4 |
| API-36 | Page measurement | 6 |
| API-37 | Off-Site draft | 11 |
| API-38 | Article | 10 |
| API-39 | Usage | 2 |
| API-40 | Export data; must be a background job with an emailed link | 8 |
| API-41 | Plans | 2 |
| API-42 | Checkout | 8 |
| API-43 | Change plan | 8 |
| API-44 | Top-up | 8 |
| API-45 | Add-ons | 8 |
| API-46 | Stripe webhook | 8 |
| API-47 | Safepay webhook | 8 |
| API-48 | List or add brands | 1, 12 |
| API-49 | Delete brand | 8, 12 |
| API-50 | Spot-check | 3 |
| API-51 | Share of Voice | 5 |
| API-52 | Notification preferences | 8 |
| API-53 | Sessions | 8 |
| API-54 | Activity log | 8 |
| API-55 | Two-factor sign-in | 8 |

Missing routes to add: Google and GitHub callbacks and disconnect, support tickets, Off-Site lists, Page Builder steps, brand profile updates, invoices, health and admin.

## 9. Non-functional requirements

| NFR | Target in short | Phase |
|---|---|---|
| NFR-1 | Dashboard load at most 3 s (p95) | 3, then every phase |
| NFR-2 | Read API at most 500 ms (p95), 50 users | 3, 9 |
| NFR-3 | 50 pages crawled in 10 minutes | 1, 2 |
| NFR-4 | No day above 20% of weekly probes | 3 |
| NFR-5 | No double charge in 100 retries | 2 |
| NFR-6 | Failed engine shown as unavailable, never 0 | 1, 3 |
| NFR-7 | 99% availability | 9, 14 |
| NFR-8 | No cross-user rows | 0c, then every table |
| NFR-9 | TLS 1.2, encryption at rest, no secrets in the repository | 0b, 9 |
| NFR-10 | Cache holds no user data | 3 |
| NFR-11 | Data requests honoured within 30 days | 8 |
| NFR-12 | First value without help for 80% of 5 test users | 9, 14 |
| NFR-13 | Every score labelled | 1, all |
| NFR-14 | Repeatability for 80% of test brands | 3, 14 |
| NFR-15 | 100% of calls logged, cap blocks | 1, 2 |
| NFR-16 | Adapter protocol, 70% coverage, no paid calls in CI | 0b, all |
| NFR-17 | Latest two browser versions, from 360 px | 0b, all |
| NFR-18 | Urdu and Roman Urdu | 1, 3 |
| NFR-19 | Cache hit rate reported | 3 |
| NFR-20 | No unsupported figure in accepted edits | 6 |

## 10. Conflicts

Conflicts between the SRS, the prototype and the brief. The resolution column is the default used unless the team says otherwise.

| ID | Conflict | Resolution |
|---|---|---|
| C-01 | Free crawl cap is 20 pages in FR-1.2 acceptance, O-1, UC-7 and BR-T01, and 10 in Table 3.3 and BR-3 | 10 (D-004) |
| C-02 | FT-54 expects two runs per question per engine each week; BR-22 and the cost model use one run plus a re-run | One plus a re-run (D-004) |
| C-03 | UC-2, SI-3, Section 5.2 and Table 6.7 charge or refund credits for probes; the brief says measuring never uses credits | No credits for measuring (D-004) |
| C-04 | UC-2 gives Starter 6 spot-checks; Table 3.3 gives 4 | 4 (D-004) |
| C-05 | Page similarity limit is 0.9 in UC-12 and FT-20, and 0.85 in FR-6.7 | 0.85 until calibrated (D-004) |
| C-06 | FR-1.4 and BR-T12 allow five jobs a day per user; BR-3 and BR-44 say per brand | Per brand (D-004) |
| C-07 | BR-9 re-crawls every brand weekly; the Free plan measures once | Weekly re-crawl on paid plans and trials only; Q-005 confirms |
| C-08 | BR-48 starts every new account on the Starter trial, while FR-2.14 describes a Free setup at sign-up | Free setup is used when the trial has ended or is refused (D-016) |
| C-09 | Section 4.4 keeps raw answers for the life of the account; BR-49 deletes history after 30 days or 6 months | BR-49 wins, raw answers included (D-004) |
| C-10 | S-12 and FT-44 give white-label PDF to Pro; Table 3.3 gives it to Agency. API-18 refuses with 403, BR-46 with 402 | Agency only, 402 (D-004) |
| C-11 | FR-5.4 limits article pull requests to Pro; Table 3.3 includes Starter | Starter and above (D-004) |
| C-12 | FR-6.1 shows Starter the pattern list; FR-10.14 locks the whole page on Free and Starter | Locked page (D-004) |
| C-13 | The prototype defines Google presence as Search Console clicks; FR-2.10 defines it as the share of core prompts with the site in Google's top 10 | FR-2.10 |
| C-14 | GitHub access is OAuth in FR-4.7 and a GitHub App in the brief | GitHub App (D-007) |
| C-15 | BR-14 says Kyro commits to no branch, yet a pull request needs commits | Commits only on a branch Kyro creates (D-007) |
| C-16 | Share of Voice is defined three ways | Share of answers (D-009) |
| C-17 | FR-9.6 runs 10 probes for an anonymous visitor; BR-51 forbids measurement before email verification | No new AI calls before verification (D-016) |
| C-18 | FR-7.6, UC-14 and SI-10 describe a Reddit API monitor; the brief and BR-16 forbid it for now | Not built (D-012) |
| C-19 | FR-7.8 sets a posted reply to In progress; BR-34 and the prototype set it to Done | Done; confirm in Phase 11 |
| C-20 | UT-16 flags an over-long edit, Algorithm 6 rejects it. UT-17 flags a contradiction, FR-4.2 rejects it | D-014 |
| C-21 | FR-4.10 shows a sample suggestion on Free; Table 3.3 says view only | No generated suggestion on Free (D-004) |
| C-22 | Competitor refresh is free and unlimited in the prototype; BR-44 allows two a day per section | Two a day (D-004) |
| C-23 | The prototype's "% of AI answers" counts questions with at least one mention | Compute it from answers |
| C-24 | The prototype's review request asks only happy customers | Neutral request to all customers (D-015) |
| C-25 | The SRS names old models and endpoints, Next.js 14 and three search providers | Verify each at build time; IDs live in configuration |
| C-26 | Agency costs assume 10 brands; the plan allows 5 | Not a stale limit (D-005). Measure the real cost |
| C-27 | The screenshots in the SRS show an older prototype: "+N pts projected" labels, a "Student" plan and an Account page. BR-27 and BR-35 forbid projected points | Follow `Kyro_product.html`; the team replaces the figures (SC-17) |

## 11. Gaps

| ID | Gap | Handling |
|---|---|---|
| G-01 | FR-1.10 and FR-8.7 have no specification block | Text proposed in SC-08 |
| G-02 | The prototype has no Reports screen, ticket button, excluded-paths report, admin console or legal pages | Design them in the prototype's style in their phase |
| G-03 | The data design lacks credit reservations, webhook events, audit log, admin roles, feature flags, email log, competitor pages, support tickets and messages, page patterns and batches, GitHub connections, free audits and entitlement overrides | Money and operations tables added in Phase 0c; tables of later features come with their phase (D-024) |
| G-04 | Limits are missing: Page Builder batch size, Accuracy Check per plan, Reddit drafts a day, assistant messages, immediate runs of new questions, credits for an FAQ | Q-005 |
| G-05 | Phases depend on later ones: tasks exist (3, 5) before Improve Pages (6) and Blog Writer (10) | Task tables in 0c; a task without a workspace shows its evidence and "Writing for this arrives later", never a dead button |
| G-06 | Paid plans list features built after billing: Page Builder, keywords, new competitor pages, white-label, Agency brands, PDF | Sell only what exists (D-019, Q-007) |
| G-07 | The assistant and tickets have no phase in the brief | Phase 9 (D-010) |
| G-08 | Deployment evidence and test results in the SRS are empty placeholders | Filled from real runs only |
| G-09 | The weekly email is in Phase 9, but verification and alert emails are needed from Phases 1 and 3 | Email adapter in Phase 1; sending domain is Q-006 |

## 12. Weak points in the methods

| ID | Finding | Plan |
|---|---|---|
| W-01 | The SRS fixture for a verdict (3/30 to 14/30 changed, 3/30 to 5/30 held out) gives a net change of 30 points, band about +3 to +57, p about 0.03. With correction for two or more changes it is no longer Helped. The "93 per group" estimate is for comparing two groups; a difference of differences needs about 173 per cell for the same effect | Phase 7 compares a Bayesian or permutation method with the SRS method on simulations before choosing. Most small accounts will see Unclear, and the screen must explain that |
| W-02 | Repeated runs of the same question are not independent, so a plain Wilson band is too narrow. Re-running unstable questions also gives them extra weight | Score only each question's first weekly run, Wilson on questions; re-runs are shown, not scored (D-044 replaced averaging per question first) |
| W-03 | On 15 questions, a score of 3/15 has a band of 7–45%. A change must reach 11/15 before the bands separate, so alerts almost never fire on Starter | Keep the honest rule, say so in the product, and test a paired comparison in Phase 3 |
| W-05 | The Measured Score band moves only the mention part; citation, prominence and sentiment are sampled too, so the band can be narrower than the true noise (second review of D-044) | Kept as the SRS rule; revisit with a band over the whole score once real weekly data exists |
| W-04 | In the Share of Voice example, 16% to 24% at N = 50 gives overlapping bands (8–29 and 14–37) | Show the change with a "within noise" label (D-009) |
| W-05 | Readiness multiplies raw cosine similarity, which never nears 1 for real text, so full marks are unreachable | Calibrate the scale on the real-site corpus in Phase 1 |
| W-06 | Adding Claude on Pro changes what the combined score is made of, so an upgrade looks like a score change | Mark the change on the chart and compare only common engines |
| W-07 | Algorithm 9 ranks by thirds, so some task is always High, even when all are minor | Add an absolute minimum for High |
| W-08 | Guessed thresholds: 0.85 similarity, 0.18 unique share, 3 facts, the 20–80% band, CVI and Measured Score weights | Configuration values, calibrated in Phases 3, 13 and 14; never presented as validated |
| W-09 | Algorithm 6 checks that a number exists in the evidence, not that it belongs to the same claim. The prototype's own rewrite adds "ICAP-certified" without evidence | Check number and claim together; use that passage as a fixture |
| W-10 | The 14-day trial holds at most two or three weekly snapshots, so a trial user sees Too early | Trial messages must not promise a verdict |

## 13. Risks

| ID | Risk | Likelihood, impact | Response |
|---|---|---|---|
| K-01 | Google's Gemini API terms restrict storing, caching and analysing answers grounded with Google Search. Kyro does all three, and the Free plan uses only Gemini | High, critical | Gemini is off until Q-003 is answered; Phase 1 starts with another engine (D-011) |
| K-02 | Other engines may have similar terms | Medium, critical | Read the terms before each adapter; record the result in `DECISIONS.md` |
| K-03 | The submission date leaves too little time for weekly measurements | Unknown, high | Q-001; enrol pilot sites after Phase 3 |
| K-04 | API answers differ from what people see in the apps | Certain, medium | Standing note; evaluation 8 |
| K-05 | Real costs exceed the model | Medium, high | Cost logging from the first call; evaluation 10 |
| K-06 | Stripe live mode needs a company outside Pakistan | High, high for revenue | Test mode for the demo; Q-004 |
| K-07 | Google's app verification for Analytics and Search Console scopes can take weeks | Medium, medium | Start it before Phase 4; test users meanwhile |
| K-08 | Sites block the crawler or need JavaScript | High, medium | Description form, clear messages, corpus tests |
| K-09 | A server with 4 GB of memory may not hold browsers and the embedding model together | Medium, medium | Measure in Phase 1 before buying. 18 Dec 2026: the embedding model takes about 610 MB in a worker process (peak 620 MB). The browser is not measured yet |
| K-10 | The public repository exposes personal details, costs and margins | Accepted by the team | D-002 |
| K-11 | Recorded answers and saved customer sites in a public repository may breach terms, copyright or privacy | High if done, high | Synthetic fixtures in the repository; real recordings kept private (D-020) |
| K-12 | Crawled text or answers carry instructions aimed at Kyro's models | Medium, high | Delimited data blocks, schema-checked output, injection tests |
| K-13 | Trial abuse creates paid calls | Medium, medium | Verified email, one free scan per domain, spend cap, Turnstile |

## 14. Assumptions to verify

Nothing here is a fact until someone has checked the official source. Record the date and link in `DECISIONS.md`.

| Assumption | Check in |
|---|---|
| OpenAI, Perplexity and Anthropic allow storing, caching and analysing answers made with web search | Before each adapter (1, 3) |
| `gpt-6-luna` exists, supports web search, citations and location, at the assumed price | 1 |
| Gemini model names, grounding quota and price | 3, only if Q-003 allows it |
| Perplexity `sonar` is offered on the Agent API | 3 |
| Claude Haiku 5.5 web search for the fourth engine; its quality for parsing | 1, 3 |
| Claude Sonnet 5.5 price and quality for writing | 6 |
| Each API accepts a country or city, and answers change with it | 1, 3 |
| Crawl4AI lets Kyro control DNS and block private addresses for every browser request | 1 |
| The embedding model handles Urdu script and Roman Urdu well enough | 1 |
| Cost units in the brief (about $0.23 per question a month on three engines) | 3 |
| Serper and DataForSEO terms allow storing results for 7 days | 3, 12 |
| Safepay supports recurring PKR subscriptions and a usable sandbox | 8 |
| Stripe test mode with Stripe Tax works without a live account | 8 |
| Current versions and support dates of Next.js, Python, Postgres on Supabase | 0b, 0c |
| The status of Pakistan's data protection law | 8, 9 |
