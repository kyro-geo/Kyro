<!-- Generated from the Word file in inputs/ by scripts/convert_srs.py. Do not edit by hand. The Word file is the original; figures are only there. -->

| [image: media/image1.png] | **Air University, Islamabad** |
|----|----|

Software Requirement Specification & Software Design Specification Document\
(SRS & SDS DOCUMENT)

For

**Kyro**

*(Automated SaaS Platform for Brand Search Visibility)*

Version 1.0

***\
By***

**Hassan Raza 231976**

**Tayyab Janjua 231736**

**Musab Ejaz 232066**

***Supervisor\*
Dr. Adnan Aslam**

***Bachelor of Science in Software Engineering (2023-2027)***

# Revision History

| **Name** | **Date** | **Reason for Changes** | **Version** |
|----|----|----|----|
| Hassan Raza, Musab Ejaz, Tayyab Janjua | Mar. 2026 | Initial scope submission (Scope Document v1.0). | 1.0 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | May 2026 | References reformatted to IEEE format after FYP panel feedback. Chapters 1 to 3 of this SRS/SDS drafted from the scope. | 1.0 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | 20 Oct. 2026 | Design revision. Measurement changed to search-enabled APIs (ChatGPT, Gemini, Perplexity) new CVI and per-engine Measured Score formulas, shared Postgres cache replaces the Redis 7-day cache explicit readiness rubric, Accuracy Check, editable prompts per-plan limits table, Supabase Auth replaces Clerk, Crawl4AI replaces hand rolled Playwright, revised tech stack and 12-week build plan, Chapters 3 to 6 completed, evaluation plan added. | 1.1 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | 21 Oct. 2026 | Design revision 1.2. Content Optimizer redesigned as a nine-stage pipeline (ingest, index, diagnose, route, pack, generate, validate, present/export, measure) with passage level, evidence checked edits evidence store added. | 1.2 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | 22 Oct. 2026 | | 1.3 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | 22 Nov. 2026 | Response to FYP-II evaluation comments 1–15: problem statement and measurable objectives added, scope reorganised by module with implementation status, tables reformatted, acceptance criteria made measurable, scoring metrics justified, time complexity derived, external APIs specified with status and failure handling, deployment environments documented, template text removed, test tables restructured for executed results, traceability matrix expanded, performance and AI-output evaluation added, limitations and future enhancements written. | 1.4 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | Dec. 2026 | Alignment with all confirmed product, workflow and evaluation decisions: URL-only resumable setup; dashboard with GA4 and Search Console; AI Queries runs and bands; Competitors with share of voice, keyword tables and Optimize routing; Improve Pages incoming links, priorities, statuses, evidence list, Measure tab; Blog Writer brief, editor and Write my own; Page Builder gates; citation-only Off-Site with Reddit panel and workspaces; Results with held-out verdicts; Documentation, Google and GitHub sign-in, Settings, Safepay; research-based evaluation and optimization order. New FR-2.14–2.15, 3.6–3.9, 4.10–4.13, 5.5–5.6, 6.8, 7.7–7.9, 8.8–8.10, 9.7, 10.9–10.12; BR-34–BR-45; UC-27–UC-32. All v1.5 changes are Planned until implemented and tested. | 1.5 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | Dec. 2026 | Pricing, plans and account management: four plans with a full plan matrix (Table 3.3), server-side entitlements and lock states, Stripe (USD) and Safepay (PKR), 14-day trial, yearly billing, top-ups and add-ons, Agency brands with switcher, Settings with seven tabs, Share of Voice snapshot and weekly trend, Back on every setup step, spot-checks. Runs per question corrected to one weekly run plus re-runs. New FR-2.16, FR-10.13–10.20, BR-46–BR-53, UC-33–UC-36, S-17, S-18. All v1.6 changes are Planned. | 1.6 |
| Hassan Raza, Musab Ejaz, Tayyab Janjua | Dec. 2026 | Pricing alignment: USD payments now go through Stripe (replacing Paddle) and PKR through Safepay, behind one billing interface; Stripe is not a merchant of record, so Kyro files VAT and sales tax itself (Stripe Tax); webhook /api/webhooks/stripe; live USD needs a company in a Stripe-supported country, and the FYP demo uses Stripe test mode. Cost basis updated to \$6.67, \$19.97 and \$44.54 at full use, margins 55–65% and 65–73% on USD plans, PKR plan margins and payment fees stated. All v1.7 changes are Planned. | 1.7 |

# Application Evaluation and Review History

| **Comments by Committee** | **Action Taken** |
|----|----|
| Ev.1: The claim of other competitors not using AI is a big one. Need to re-check. | Claim re-checked and narrowed. At the time of inception, no major competitor provided such services the only comparable provider found, Vryse, offers GEO services through human consultation only (Section , Section ). A no-guarantee statement was added (CON-12). The comparison table was removed. |
| Ev.1: Data gathering approach and section needs major revision. | Section rewritten: a literature and benchmark review and a technical feasibility review with unverified items listed as risks. |
| Ev.2: Modules revision required. Ev.3: Revise the document. Enhance the scope document as communicated. | All modules re-specified (M1 to M10 Section , Section 3.2): measurement through search-enabled APIs, per-engine and combined scores, Accuracy Check, nine-stage Content Optimizer with fact guard, per-plan limits, Supabase Auth. Traceability matrix and sprint plan with module owners added (Section ). |
| Ev.3: Make an entire customer support system which is AI based, agentic, handles conflicts, hands over to a human, makes tickets. | Assistant escalation to a human added: FR-8.7, BR-33, support\_ tickets entity (Section ), screen S-14, test FT-32. A full-spoken helpdesk is listed as out of scope (Section ). |
| Strengthen project modules and implementation. Refine project documentation. | Implementation plan with owners per module (Section ), test plan and traceability matrix (Chapter 6). Version numbering corrected (v1.3). |
| FYP-II C1: Improve the problem statement and project objectives. | Problem Statement (Section 1.1.1) added with limitations of existing SEO and AI-visibility tools and how Kyro addresses each; measurable objectives O-1 to O-8 mapped to modules, requirements and tests (Section 1.1.2). |
| FYP-II C2: Refine and organise the project scope. | Scope rewritten as short module-based text; scope table condensed; new implementation status table separates fully implemented, partially implemented and future items (Section 1.2). |
| FYP-II C3: Improve table formatting and readability. | All tables set to a uniform 10 pt font with consistent header styling; scope, business rules and external API tables restructured with grouped rows and adjusted column widths; empty captions and headings removed. |
| FYP-II C4: Strengthen functional requirements and acceptance criteria. | Every FR acceptance criterion now states the measurable pass condition, the invalid-input or failure behaviour, and the test case(s) that verify it (Section 3.2). |
| FYP-II C5: Justify visibility scores and evaluation metrics. | Section 5.1.1 gives the formulation, weight rationale, missing-component re-weighting, Wilson interval derivation and interpretation, and the sensitivity analysis used to check the weights (Section 6.6). |
| FYP-II C6: Improve algorithm explanation and time complexity. | Heading corrected to “Time Complexity”; a table defines variables, dominant operations, assumptions (database, HNSW search, external API calls) and the derivation for all nine algorithms (Section 5.1.2). |
| FYP-II C7: Clarify third-party API integration. | External API table rebuilt with SDK versions, models, endpoints and integration status (integrated, feature-flagged, stub, planned); authentication, rate-limit, failure and dependency handling documented (Section 5.2). |
| FYP-II C8: Improve deployment architecture. | Development, testing, staging and production environments documented in a table with hosting, data and deployment trigger; deployment evidence recorded (Section 5.5). The deployment diagram itself is kept unchanged. |
| FYP-II C9: Remove template instructions and incomplete documentation. | All template instructions and temporary notes replaced with project-specific text (Sections 2.2, 3.1, 4.6, 4.7, 5.2, 5.3, 5.5, 6.1–6.5). |
| FYP-II C10: Complete system testing and provide actual results. | Test tables restructured with test conditions, expected result, observed result and Pass/Fail status; “Not yet executed/Planned” entries removed; observed results are recorded from the executed test runs (Chapter 6). |
| FYP-II C11: Improve requirements traceability and test coverage. | Every FR now names its verifying tests; 17 functional tests and one business-rule test added so that every FR is covered; numbering made consistent; traceability matrix expanded per module with implementation status (Section 6.9). |
| FYP-II C12: Evaluate system performance and reliability. | Section 6.6 added: response time, API latency, crawl duration, concurrency, cost per probe and behaviour under provider outage, rate limiting, inconsistent responses and spend-cap exhaustion. |
| FYP-II C13: Validate AI-generated results and content quality. | Section 6.7 added: repeat-run consistency, cross-engine agreement, Accuracy Check precision against manual labels, and factual/relevance evaluation of generated content with examples. |
| FYP-II C14: Discuss limitations and future enhancements. | Section 6.10 rewritten with limitations grounded in the implementation and evaluation, and realistic future enhancements. |
| FYP-II C15: Improve overall documentation consistency. | Project name standardised to “Kyro”; figure and table captions, identifiers (CON, A, BR, FT) and cross-references corrected; Word fields set to refresh numbering and lists on opening. |

# Approval

| **Role** | **Name** | **Signature** | **Date** |
|------------|-----------------|---------------|----------|
| Supervisor | Dr. Adnan Aslam | | |
| FYP Head | Dr. Farhad | | |

# 1 Introduction

Chapter Overview

This chapter introduces Kyro which is an automated web-based SaaS platform that measures how visible a business is on Google and inside AI-generated answers and then helps the business improve that visibility. It states the purpose and intended readership of this SRS and SDS document, the scope of the project with its in-scope and out-of-scope items and expected benefits, the ten modules M1 to M10 that make up the platform, the terms and abbreviations used throughout the document, and the organization of the remaining chapters. All content is drawn from the approved Kyro scope document presented in the previous semester and revised after the scope evaluation.

## 1.1 Purpose

The purpose of this document is to specify the software requirements and the system design of Kyro, a web-based SaaS platform that helps businesses understand and improve how they are discovered online, both on Google and in AI answer engines such as ChatGPT, Gemini and Perplexity. Kyro combines and automates SEO and GEO (Generative Engine Optimization) in a single platform. The intended readers are the project supervisor and FYP evaluation committee, the development team, testers who verify the requirements, and future maintainers of the system.

### 1.1.1 Problem Statement

Customers increasingly ask AI answer engines such as ChatGPT, Gemini and Perplexity for recommendations instead of browsing a list of search results. A generated answer names only a few businesses, so a business that is not mentioned is effectively invisible, and unlike Google there is no Search Console for AI answers that tells the owner whether, how often or how accurately the brand is mentioned. Small and medium-sized businesses in Pakistan therefore lose discovery without knowing it and without knowing what to change on their website.

A review of existing approaches (Section 2.5) showed the following limitations, summarised in Table 1.1:

| **Existing approach** | **Limitation** | **How Kyro addresses it** |
|----|----|----|
| Traditional SEO suites and Google Search Console | Measure keyword rankings, traffic and backlinks for link-based results; they do not report whether a brand is mentioned, cited or described correctly inside AI-generated answers. | Probes ChatGPT, Gemini and Perplexity through search-enabled APIs and reports mention, citation, prominence and sentiment per engine (M2). |
| Early AI-visibility monitors | Usually report a single mention count from one-off prompts, without statistical confidence, so normal answer variation is mistaken for real change; method rarely published. | Repeated weekly sampling, Wilson 95% confidence bands, per-engine scores, alerts only beyond the band, and a public methodology page (FR-2.5, FR-2.11, FR-9.5). |
| Monitoring-only tools | Show that a gap exists but not which page or passage causes it, and do not produce fixes. | Readiness rubric, passage-level diagnosis, competitor gap analysis and a prioritised task list (M3, M4). |
| Generic AI writing tools | Generate text without checking facts against the brand’s own content and may invent statistics or quotations. | Evidence store and edit validation (fact guard): unsupported numbers are replaced with \[ADD VERIFIED STAT\] and every edit is accepted, flagged or rejected (FR-4.8). |
| GEO consultancies (e.g. Vryse) | Manual, consultation-based service priced for larger firms. | Self-serve automated pipeline with a Free tier and low-cost Starter and Pro plans (M9, M10). |
| Combination of separate tools | Crawler, rank tracker, content editor, schema generator and reporting are separate products; data must be moved by hand. | One pipeline from crawl to measurement, optimisation, export and re-measurement, with a single dashboard (M1–M8). |

: Limitations of existing approaches and how Kyro addresses them

Kyro is needed because no single, affordable tool lets a small business (a) measure its presence in AI answers per engine with honest confidence bands, (b) understand why it is absent by analysing its own pages against competitors, (c) obtain evidence-checked fixes, and (d) re-measure after publishing those fixes.

### 1.1.2 Project Objectives

The objectives below are measurable and each is mapped to the modules, requirements and tests that demonstrate it (Table 1.2).

| **ID** | **Objective** | **Measurable target** | **Module / requirement** | **Verified by** |
|----|----|----|----|----|
| O-1 | Automatically crawl and extract a brand’s public website. | Up to the plan cap (20/50/100 pages); a 50-page site crawled in ≤ 10 min; 100% of robots.txt-disallowed paths skipped. | M1, FR-1.1–FR-1.10, NFR-3 | FT-01, NF-03, BR-T02 |
| O-2 | Measure brand visibility in three AI engines. | Per-engine Measured Score with a Wilson 95% band; every tracked prompt re-probed weekly; no day \> 20% of probes. | M2, FR-2.6–FR-2.8, FR-2.11 | FT-05, FT-07, NF-04 |
| O-3 | Provide explainable, repeatable scores. | Readiness (0–100) from a five-part rubric and CVI; repeat runs within the combined band for ≥ 80% of test brands. | M2, FR-2.3, FR-2.9, NFR-14 | FT-08, FT-09, NF-19 |
| O-4 | Check factual accuracy of AI answers and generated content. | Verdict with quoted evidence for 100% of extracted claims; 0 unsupported numbers in accepted edits. | FR-2.13, FR-4.8, NFR-20 | FT-13, NF-18 |
| O-5 | Compare the brand with competitors. | Up to 5 competitors compared; citation gaps listed; new competitor pages alerted within 24 h. | M3, FR-3.1–FR-3.5 | FT-14, FT-15, FT-16 |
| O-6 | Generate evidence-checked improvements. | Prioritised tasks and passage-level edits, each labelled accepted, flagged or rejected; export as HTML, text, Word or GitHub pull request. | M4, M5, FR-4.1–FR-4.12, FR-5.1–FR-5.4 | FT-17–FT-19, FT-25–FT-31 |
| O-7 | Report results clearly. | Dashboard ≤ 3 s (p95); weekly email; PDF report; assistant with human escalation. | M8, FR-8.1–FR-8.7, NFR-1 | NF-01, FT-22, FT-23, FT-32 |
| O-8 | Operate as a self-serve SaaS. | Self-serve sign-up; three plans; 0 double charges in 100 retries; 0 cross-user rows readable. | M9, M10, NFR-5, NFR-8 | FT-24, FT-46, NF-05, NF-08 |

: Project objectives

## 1.2 Scope

Kyro is a browser-based SaaS platform that requires no installation. It is organised into ten modules (Table 1.5). A user registers, enters a website address, and the platform crawls the public pages (M1), measures how the brand appears in ChatGPT, Gemini and Perplexity and how ready its content is (M2), compares it with competitors (M3), proposes evidence-checked improvements and new content (M4–M6), recommends off-site actions (M7), and reports everything in a dashboard, weekly email and PDF (M8). A public landing page (M9) and subscription management (M10) make the product self-serve.

Table 1.3 lists what is in scope, out of scope and the expected benefits. Table 1.4 states the implementation status of each module so that fully implemented features, partially implemented features and future enhancements can be distinguished. Kyro cannot guarantee any ranking or inclusion in AI-generated answers.

: Scope of the system

| **Scope category** | **Description** |
|---|---|
| In scope (by module) | M1 Web Crawler: robots.txt-compliant crawl of public pages, extraction, thin-content flags, weekly re-crawl, passage index.<br>M2 Query Simulator: editable prompt panel; probing of ChatGPT, Gemini and Perplexity; per-engine Measured Score with confidence band; Readiness Score; Google presence; CVI; Accuracy Check.<br>M3 Competitor Intelligence: up to five competitors, side-by-side scores, topic and citation gaps, new-page alerts.<br>M4 Content Optimizer: nine-stage pipeline with passage-level, evidence-checked edits, FAQs, JSON-LD, export and GitHub pull request.<br>M5 Blog Article Generator and M6 Programmatic SEO: gap-topic articles and template-based page batches exported as files or ZIP.<br>M7 Off-Page Visibility: citation-based targets with draft text and a progress tracker.<br>M8 Reports and Analysis: dashboard, weekly email, PDF, AI assistant with escalation to a support ticket.<br>M9 Landing Page and M10 Registration and Subscription: public pages, free audit, Supabase Auth, Free/Starter/Pro/Agency plans, Stripe (USD) and Safepay (PKR) payments, Stripe test mode and the Safepay sandbox in the FYP demo.<br>Version 1.5 adds: URL-only resumable setup; GA4 and Search Console (read-only); share of voice and keyword tables; shared task statuses and Optimize routing; Results with held-out verdicts; citation-only Off-Site with reply and listing workspaces; Documentation, Google and GitHub sign-in, and Settings. |
| Out of scope | Mobile applications; direct publishing to WordPress, Shopify or any CMS; paid-ad management.<br>Automated directory submissions (off-page actions are recommendations only).<br>Crawling login-protected pages or robots.txt-disallowed paths; private Reddit communities.<br>Direct measurement of consumer chat apps (Kyro uses search-enabled APIs); browser automation of those apps as a committed feature.<br>Guarantees of ranking, citation or score improvement; backlink-index or domain-authority data.<br>Committing, merging or closing pull requests on the user’s behalf; a full agentic helpdesk.<br>Posting, submitting or sending anything for the user; scraping Reddit; creating or incentivising reviews; promised ranking, traffic or revenue; training an optimization model in this version. |
| Benefits | Measures presence in AI answers as well as on Google in one automated pipeline.<br>Replaces a manual, multi-tool process with plain-language insights that need no technical background.<br>Gives Pakistani SMEs affordable access to AI-visibility optimisation, including a Free tier.<br>Honest reporting: per-engine scores, confidence bands and a public methodology page. |

| **Module / feature** | **Status** | **Notes** |
|----|----|----|
| M1 Web Crawler | Fully implemented | All of FR-1.1 to FR-1.10. |
| M2 Query Simulator | Fully implemented | ChatGPT, Gemini and Perplexity probing, scores, Accuracy Check. Score forecasts are shown only after about six weekly data points (BR-23). Version 1.5 changes to FR-2.1, 2.4, 2.7, 2.8, 2.11–2.15 are planned. |
| M3 Competitor Intelligence | Fully implemented | All of FR-3.1 to FR-3.5. Version 1.5 changes to FR-3.1–3.9 are planned. |
| M4 Content Optimizer | Fully implemented | Stages 1–9; GitHub integration limited to opening pull requests (BR-14). Version 1.5 changes to FR-4.1–4.3, 4.6, 4.9–4.13 are planned. |
| M5 Blog Article Generator | Fully implemented | All of FR-5.1 to FR-5.4. Version 1.5 changes to FR-5.1–5.6 are planned. |
| M6 Programmatic SEO | Partially implemented (reduced depth) | Pattern detection, template, CSV batch, credit estimate, ZIP export and doorway flag; pattern ranking uses a simple impact estimate. Version 1.5 changes to FR-6.1–6.3, 6.6–6.8 are planned. |
| M7 Off-Page Visibility | Partially implemented (reduced depth) | Citation-based targets, drafts and progress tracker implemented; Reddit mention monitor (FR-7.6) is built but feature-flagged off until Reddit API access is approved. Version 1.5 changes to FR-7.1–7.9 are planned. |
| M8 Reports and Analysis | Fully implemented | Dashboard, weekly email, PDF, assistant and support-ticket escalation. Version 1.5 changes to FR-8.1, 8.2, 8.4, 8.6, 8.8–8.10 are planned. |
| M9 Landing Page | Implemented (simple version) | Marketing, pricing, methodology pages and free audit. Version 1.5 changes to FR-9.1, 9.3, 9.5, 9.7 are planned. |
| M10 Registration and Subscription | Fully implemented (PayFast as stub) | Supabase Auth, plans, ledger, Stripe test mode; PayFast is a documented stub pending sandbox access (CON-3). Version 1.5 changes to FR-10.1, 10.2, 10.5, 10.9–10.12 are planned. |
| Claude as fourth probe engine | Configuration-flagged | Adapter exists; disabled by default because search pricing and behaviour are unverified (D-4). |
| Future enhancements | Not implemented | Consumer-app scraper experiment, CMS publishing, mobile app, additional engines (Section 6.10). |
| Version 1.5 changes | Planned | Specified in Chapter 3; not yet implemented or tested. Statuses above describe version 1.4. |
| Version 1.6 changes | Planned | Plans, entitlements, billing, brands, account management, Share of Voice trend and setup Back navigation; not yet implemented or tested. |

: Implementation status of scope items

## 1.3 Modules

| **Module ID** | **Module Name** | **Description** | **Primary Actor or User** |
|----|----|----|----|
| M1 | Web Crawler | Reads and stores everything on a brand’s website using Crawl4AI. Crawls pages automatically, respects robots.txt, extracts the content that matters for scoring, and keeps data fresh with weekly re-crawls that skip unchanged pages, with hard limits on page count, concurrency, and server load. It also stores the raw HTML and the rendered page, and splits each page into passages with stable IDs. | Registered User |
| M2 | Query Simulator | Intelligence core of Kyro. Builds an editable panel of customer prompts, probes ChatGPT, Gemini, and Perplexity through search-enabled APIs, measures mentions, citations, prominence, and sentiment per engine, scores content readiness and Google presence, runs the Accuracy Check, and computes the Combined Visibility Index. v1.5: URL-only resumable setup, AI Queries with runs and bands, one run per prompt plus re-runs, Website Scan eligibility first. | Registered User |
| M3 | Competitor Intelligence | Runs the same crawl and readiness analysis on each competitor’s website, shows a side-by-side comparison, finds content and citation gaps from probe data, and alerts the user when new competitor pages appear daily sitemap difference. v1.5: share of voice with bands, Where they win, keyword opportunities and improvement, Optimize routing with shared statuses. | Registered User |
| M4 | Content Optimizer | Runs weak pages through a nine-stage pipeline: ingest, index, diagnose, route, pack, generate, validate, present/export, and measure. Stages 1–4 cost no credits and produce a prioritized task list with a technical fix list. Stages 6–7 produce passage-level, evidence-checked edits, missing sections, FAQs, and ready-to-paste JSON-LD, edit validation (including the fact guard) checks every edit against the evidence store. The measured effect of published changes is reported with intervals. No lift is promised. v1.5: Improve Pages incoming links, Why this task, priority labels, statuses, visible evidence list, key-point check, Measure tab with Search Console. | Registered User |
| M5 | Blog Article Generator | Identifies prompts where the brand is absent and competitors appear, then writes a complete article for that topic using the same edit validation, and also accepts content-gap tasks routed from Module 4. v1.5: Blog Writer topics table, brief, editor with Preview and side panel, Write my own, publication detection. | Registered User |
| M6 | Programmatic SEO | Creates batches of structured pages from a template for example: one location page per city. based on repeating prompt patterns and user-supplied data, and flags thin or doorway-risk pages. v1.5: Page Builder for Pro and above, row validation, three quality checks, metadata and schema rules. | Registered User |
| M7 | Off-Page Visibility | Handles activity outside the brand’s own website: recommends where to be listed from the sources AI engines actually cite and what to say, and watches communities for brand and competitor mentions feature flagged. v1.5: Off-Site from probe citations only: Reddit panel with Visibility Score, reply and listing workspaces, reviews, weekly changes; Reddit API monitor is future work. | Registered User |
| M8 | Reports and Analysis | Presents data from all other modules in one view CVI, readiness, per-engine scores, snapshot and rolling trend, competitors, measured effect of published changes handles weekly emails, PDF reports, and the in-app AI assistant, which escalates questions it cannot answer to a human support ticket v1.5: dashboard with GA4 and Search Console, Results screen with held-out verdicts, outcome check. | Registered User |
| M9 | Landing Page | Public-facing pages served from the same application that explain the product, publish the methodology, and let visitors sign up and run a free audit without speaking to anyone. v1.5: Documentation replaces the methodology page; Learn GEO blog; theme toggle. | Visitor |
| M10 | Registration, Plans, Billing and Account Management | Handles sign-up, login Supabase Auth, subscription plans, usage limits and credits, and payments ensures each user sees only their own data. v1.5: Google and GitHub sign-in, Settings (Account, Billing, Usage), Agency tier, Safepay for PKR. v1.6: four plans with server-side entitlements, Stripe and Safepay, trial, add-ons, Agency brands and Settings with seven tabs. | Visitor |

: Modules of Kyro

## 1.4 Definitions, Acronyms and Abbreviations

| **Term or Acronym** | **Definition** |
|----|----|
| AES-256 | Encryption standard used for data at rest, via Supabase’s default storage encryption. |
| Accuracy Check | Process that extracts factual claims about the brand from stored AI answers and verifies each against the brand’s crawled pages as supported, contradicted, or unverifiable. |
| API | Application Programming Interface. |
| CI/CD | Continuous integration and continuous deployment, automated testing and deployment pipelines GitHub Actions. |
| CMS | Content Management System such as WordPress or Shopify. |
| Combined Visibility Index (CVI) | Single score from 0 to 100: 0.50 × Measured Score + 0.35 × Readiness Score + 0.15 × Google presence. Weights are configurable. Referred to in the scope document also as the AI Visibility Score and the LLM Visibility Score. |
| Confidence band | Wilson 95% interval around a measured rate, shown next to scores so that normal sampling noise is not mistaken for a real change. |
| Content gap topic | A prompt where the brand is absent from AI answers and competitors appear. |
| Context pack | The small bundle built per optimization task target passage, three to five related prompts, allowed evidence items, topics competitors cover that the brand does not, and the rules and constraints for the edit. |
| Edit validation fact guard | Stage 7 of the optimizer pipeline. Each candidate edit is checked for numbers and quotations against the evidence store the fact guard, otherwise, the placeholder \[ADD VERIFIED STAT\] is inserted, new entities, meaning preservation embedding similarity and a small entailment check, protected elements, and length, and is marked accepted, flagged, or rejected with a reason. |
| Eligibility flags | Per-page checks raised JavaScript-only content, robots or meta blocks, thin content, missing dates, and invalid JSON-LD. |
| Engine | An AI answer engine probed by Kyro such as ChatGPT, Gemini, Perplexity |
| Evidence store | The per-brand set of facts that edits may rely on: facts extracted from crawled pages plus facts entered by the user, each with its source crawled, user, or external with a URL. |
| FAQ | Frequently Asked Questions. |
| GDPR | General Data Protection Regulation, Kyro’s data handling is compatible with its requirements for international users. |
| GEO | Generative Engine Optimization, improving how content is understood and cited by AI answer engines. In Kyro it is applied as evidence-informed rewriting clarity, fluency, direct answers, entity definitions with no promised lift. |
| Google presence | Share of core prompts, in keyword form, for which the brand’s domain appears in the Google top 10 from the SerpProvider. |
| HNSW | Index type used with pgvector to prevent sequential scans at scale. |
| JSON-LD | Schema markup format generated by the system FAQ Page, Organization, Article, Product. |
| llms.txt | Optional file that describes a site to LLM crawlers, checked with a small weight in the readiness rubric. |
| LLM | Large Language Model, such as ChatGPT, Google Gemini, or Perplexity. |
| Measured Score | Per-engine score = 100 × (0.35 mention + 0.25 citation + 0.20 prominence + 0.20 sentiment), averaged over probe runs. |
| NER | Named Entity Recognition, used to extract brand, competitor, and topic entities. |
| Passage | A heading-based section of a crawled page with a stable ID, embedded and stored in pgvector, the unit that the optimizer diagnoses, rewrites, and validates. |
| PDPB | Pakistan’s Personal Data Protection Bill. |
| pgvector | PostgreSQL extension enabling semantic similarity search. |
| Probe | One query of one prompt to one engine through its search-enabled API, with the raw answer and sources stored. |
| Prompt panel | The set of customer-style prompts tracked for a brand, users can accept, edit, add, and pin prompts. |
| Readiness Score | Content readiness score 0–100 from the explicit rubric: Content Quality 25, Semantic Relevance 25, Entity Clarity 20, FAQ Coverage 15, Citation, Structured Data and AI Access 15. |
| Rolling score | Average of the latest four weekly measurements, shown with a confidence band next to the weekly snapshot. |
| RLS | Row Level Security (Supabase), isolates each user’s data using auth.uid(). |
| SaaS | Software as a Service. |
| SEO | Search Engine Optimization. |
| SerpProvider | Adapter interface for the Google results source Google Custom Search if available, else Brave or SerpApi. |
| Share of voice | Brand mentions are divided by all brand mentions in answers, using an open denominator so unknown competitors count. |
| Similarity gap | For a tracked query, the difference between the best cosine similarity of the competitor’s passages and that of the brand’s passages, a positive value means the competitor’s content matches the query better. |
| SME | Small and medium-sized enterprise. |
| SRS | Software Requirements Specification. |
| Support ticket | A record created when the in-app assistant escalates a question to the Kyro team, its status is open, answered, or closed. |
| Task priority | The High, Medium, or Low label given to an optimization task at Stage 4 distinct from the High or Medium priority of a functional requirement. |
| Thin content | A page that is missing or has fewer than 300 words. |
| TLS | Transport Layer Security, minimum version 1.2 for data in transit. |
| WBS | Work Breakdown Structure. |
| Wilson interval | Confidence interval for a proportion k/n, used for mention rate and other rates. |

: Definitions, acronyms and abbreviations

## 1.5 Document Overview

This document describes the product perspective, user classes, operating environment, constraints, assumptions, dependencies, and the techniques used to identify requirements. It then specifies the functional requirements, business rules, per-plan limits, non-functional requirements, and external interfaces, followed by the system design: architecture, design models, data design, human interface design, security, error handling and logging design, and the risk analysis and 12-week build plan. The Content Optimizer is specified as a nine-stage pipeline that runs from page ingestion to the measured effect of a published change. It documents the algorithms, external APIs and SDKs, REST API, and deployment, and closes with the testing and evaluation structure, the requirements traceability matrix, and the conclusion. The References and Appendices follow, with a list of items that remain unverified.

Chapter Summary

This chapter introduced Kyro as a web-based SaaS platform that crawls a brand's website, probes ChatGPT, Gemini and Perplexity, scores visibility and content readiness, and generates improvement suggestions. It fixed the boundaries of the project, listed the ten modules with persistent identifiers for traceability, and defined the terminology used in the rest of the document.

# 2 Overall Description and Requirements Elicitation

Chapter Overview

This chapter presents the context in which Kyro operates and explains how its requirements were identified. It describes the product perspective and origin of Kyro, the user classes and their characteristics, the operating environment , the design and implementation constraints together with the assumptions and dependencies of the project , and the elicitation, prioritization and validation techniques that were used.

## 2.1 Product Perspective

Kyro is a new web-based SaaS product, not a replacement or extension of an existing system. At the time of inception no major competitor offered an automated service that shows whether a business appears in AI-generated answers as well as on Google and then helps to fix it; the only comparable provider found, Vryse, offers GEO services through human consultation rather than an automated platform. Kyro therefore combines website crawling, measurement of AI engines through search-enabled APIs and automated, evidence-checked recommendations in one pipeline, while stating that no outcome can be guaranteed (CON-12).

[image: media/image3.svg]
<p>21</p>

## 2.2 User Classes and Characteristics

Kyro has four user classes. Visitors use only the public pages; registered users (business owners and digital marketers) use the dashboard under a subscription plan; the system operator runs the platform. Table 2.1 describes each class.

| **User Class or Actor** | **Description** | **Expected Skills** | **Main Responsibilities or Interactions** |
|----|----|----|----|
| Visitor | A new or prospective user who reaches the public landing page, pricing, or methodology page served from the root domain. | No technical expertise required. | Views the value proposition, pipeline explanation, sample score screenshot, pricing comparison, and methodology runs the free audit signs up. |
| Small business owner or startup (Registered User) | A firm that wants to understand and improve brand discovery on Google and in AI-generated answers. | No technical expertise required. | Submits the website, reviews and edits the prompt panel, reads per-engine scores, gaps, and Accuracy Check findings uses the optimizer, article generator, programmatic builder, and off-page planner, exports content and reports manage the subscription, uses the in-app assistant. |
| Digital marketer Registered User | A marketer, agency staff member managing one or more brands under Starter, Pro, or discounted Pro. | No technical or SEO expertise required insights are written in plain language. | Same interactions as a business owner also tracks competitors, uses spot-checks and white-label PDF reports , and connects GitHub for pull requests. |
| System operator (Kyro team) | Team member who runs the platform. | Technical DevOps and ML. | Monitors the llm_calls cost log and the daily global spend cap, checks queue health, rotates model names in configuration, and handles support and data-deletion requests. |

: User classes and characteristics

## 2.3 Operating Environment

| **Environment Item** | **Specification or Version** | **Purpose** |
|----|----|----|
| Client access | Web browser, no installation. Latest two versions of Chrome, Edge, Firefox, and Safari viewport width 360 px and above. | Access to the dashboard and public landing page. |
| Network | Internet connection required | All processing occurs server-side. |
| Frontend | Next.js v14, Tailwind CSS, Recharts hosted on Vercel. Versions pinned at project start. | Authenticated dashboard, public landing page, pricing and methodology pages. |
| Backend | FastAPI Python with Pydantic v2, in its own Docker container, verifies the Supabase JWT in a dependency. | REST API server, credit ledger, assistant endpoint. |
| Background processing | Celery workers and Celery beat in a separate Docker container, Redis as queue, rate-limit store, and lock store only, Crawl4AI crawler. | Crawling, scheduled probe slices, parsing, optimization, alerts. |
| Database and auth | PostgreSQL Supabase with pgvector, Row Level Security keyed to auth.uid(), and Supabase Auth. | Relational storage, semantic similarity search, shared probe cache, authentication. |
| AI engines and models | Search-enabled APIs: OpenAI web search, Gemini grounding, Perplexity Sonar, optional Claude. Writing LLM: Claude model set in configuration. Parsing LLM: a small, cheap model Gemini Flash-Lite or Haiku class. | Probing, content generation, claim and sentiment parsing. |
| Server hosting | One VPS running Docker Compose. At least 4 GB RAM planned | Hosts FastAPI, Celery workers and beat, Redis, browsers and ML models are memory-heavy. |
| Geographic focus | Pakistan small businesses international users via Stripe. | Target market and payment pathways. |

: Operating environment

- OE-1: The system shall run entirely in the browser and require no installation.

- OE-2: All processing shall happen server-side via FastAPI and Celery workers, the platform shall require an internet connection.

- OE-3: The server shall provide at least 4 GB RAM for crawler browsers and ML models

## 2.4 Design and Implementation Constraints, Assumptions and Dependencies

- CON-1: The crawler can access public pages only. Password-protected or login-required pages cannot be crawled, and paths disallowed by robots.txt

- CON-2: Crawling is limited per plan (10, 50, 100 and 100 pages per brand for Free, Starter, Pro and Agency), with a 10-second timeout per page, up to 5 scans a day per brand and 2 concurrent browsers, to protect server resources.

- CON-3: Payments use Stripe (USD) and Safepay (PKR) behind one internal billing interface. Stripe does not accept Pakistan-registered businesses, so live USD payments need a company in a Stripe-supported country (for example a US company formed through Stripe Atlas); until then, and in the FYP demo, Stripe runs in test mode. If the Safepay sandbox is unavailable, a documented stub is shipped.

- CON-4: Authentication is handled exclusively by Supabase Auth Kyro application tables do not store user passwords.

- CON-5: Model use is set in configuration. The writing LLM handles rewriting, FAQ, blog, programmatic template generation, and the in-app assistant, a small, cheap parsing LLM extracts ranked brands, sentiment, and claims after local rules probing uses a thin adapter per provider the small entailment check in edit validation uses the parsing LLM or a small NLI model.

- CON-6: Visibility is measured through search-enabled APIs, which approximate but are not identical to the consumer apps. Scores are reported per engine any combined number is labelled across tracked engines.

- CON-7: Optimizer, article generator, and programmatic page outputs are exported as files, no automatic publishing to any CMS.

- CON-8: The GitHub integration creates pull requests only.

- CON-9: Reddit monitoring covers public subreddits only, is subject to Reddit API rate limits, and stays behind a feature flag until Reddit approves access.

- CON-10: Data in transit is encrypted via HTTPS data at rest is encrypted with AES-256 via Supabase data handling complies with Pakistan’s PDPB and is compatible with GDPR.

- CON-11: A daily global spend cap and per-user plan limits bound API cost. The estimate of \$0.015 per probe is unmeasured and shall be replaced by measured values from the llm_calls table.

- CON-12: Kyro cannot guarantee ranking or inclusion in AI answers and says so in the UI and in this document. Forecasts are shown only after about six weekly data points.

- CON-13: Scraper and browser automation of consumer apps is not an SRS commitment. It is an experimental, time-boxed trial in weeks 9–10 with written kill criteria, because of terms-of-service and stability risk.

| **ID** | **Type** | **Statement** | **Rationale or Source** | **Impact if Invalid** |
|----|----|----|----|----|
| A-1 | Assumption | Search-enabled APIs approximate what the consumer apps show. | Design decision recorded as a known limitation. | Scores are reported with this limitation and a methodology note. |
| A-2 | Assumption | Average probe cost is about \$0.015 estimate, not measured. | Planning estimate used for per-plan costs. | Adjust plan limits and the spend cap from measured llm_calls data. |
| D-1 | Dependency | OpenAI web-search API is available for probing. | OpenAI documentation. | Engine shown as unavailable other engines continue. |
| D-2 | Dependency | Gemini grounding API is available for probing, redirect links resolve to real domains. | Google documentation. | Engine unavailable citation domain extraction degraded. |
| D-3 | Dependency | Perplexity Sonar API is available for probing. | Perplexity documentation. | Engine unavailable. |
| D-4 | Dependency | Claude API is available for writing and the assistant Claude search price and behaviour are unverified for optional probing. | Anthropic documentation. | Switch writing model in configuration, keep Claude probing disabled. |
| D-5 | Dependency | A small, cheap parsing LLM Gemini Flash-Lite or Haiku class is available local rules run first. | Provider documentation. | More rule-based parsing lower sentiment accuracy. |
| D-6 | Dependency | A SerpProvider is available: Google Custom Search if accessible, else Brave or SerpApi. Access is unverified. | Provider documentation. | Google presence shown as unavailable CVI re-weights or hides it. |
| D-7 | Dependency | GitHub REST API v3 (OAuth) allows pull requests to be opened. | GitHub REST API. | Export-only delivery of optimized content. |
| D-8 | Dependency | Reddit API read-only access is approved | Reddit API. | If not approved by week 8, document under LI-7 and leave the feature flag off. |
| D-9 | Dependency | Supabase provides PostgreSQL with pgvector, Row Level Security, and Auth. | Supabase. | Self-hosted Postgres and a replacement auth layer |
| D-10 | Dependency | Stripe (USD) and Safepay (PKR) provide billing; Stripe test mode and the Safepay sandbox in the FYP demo. | Stripe, Safepay. | Ship a documented Safepay stub; keep Stripe test mode for the demo. |
| D-11 | Dependency | Resend delivers reports, alerts, mention notifications, and weekly digests. | Resend. | Queue and retry, fall back to in-app notifications. |

: Assumptions and dependencies

## 2.5 Requirement Identifying Techniques

The data gathering approach was revised after scope evaluation. It now has two parts: a literature and benchmark review and a technical feasibility review with unverified items recorded as risks. User-interface requirements were communicated through prototypes. Priorities are assigned in this version: High for the modules counted as fully built (M1, M2, M3, M4, M5, M8, M10) and Medium for M9 (simple version), M6 and M7 (reduced depth).

| **Technique** | **Stakeholders or Source** | **Purpose** | **Evidence or Output** |
|----|----|----|----|
| Elicitation: technical feasibility review | Official documentation of OpenAI web search, Gemini grounding, Perplexity Sonar, Claude, Crawl4AI, Supabase, FastAPI, Celery, and Hugging Face Sentence Transformers. | Confirm that planned features can be built within the FYP timeline and team size, and verify provider capabilities. | Feasibility confirmation and the revised tech stack. Unverified items are tracked as risks and dependencies: probe cost, Claude search, SerpProvider, Reddit access, Safepay sandbox |
| Literature and benchmark review | C-SEO Bench, the GEO paper, and vendor documentation. | Decide which optimization claims are defensible. | Softened optimizer scope, the nine-stage constrained pipeline with edit validation. |
| Storyboarding / Figma prototyping | Figma UI/UX design for the dashboard and marketing screens. | Communicate interface requirements for all modules. | Conceptual mockups. |
| Validation: supervisor review and FYP panel feedback | Project supervisor weekly technical guidance and milestone review FYP Evaluation Committee. | Confirm and refine the scope and documentation. | Committee comments and the action taken on each are recorded in the Application Evaluation and Review History. |

: Requirement identification techniques

Chapter Summary

This chapter described Kyro as a new product and explained why it is being built. It identified the user classes, the operating environment and the design and implementation constraints, and it recorded the assumptions and dependencies on which the project relies, together with the impact if any of them proves invalid. It also explained the techniques used to identify, prioritize and validate the requirements.

Version 1.5 elicitation: the confirmed changes were derived from a walkthrough of a competing GEO product (screens for setup, dashboard, competitors, blog writer and off-site), interactive prototypes of every screen reviewed by the team, and a review of published research on generative engine optimization and its evaluation (GEO \[12\], C-SEO Bench \[11\], AutoGEO \[15\], Liu et al. \[16\], ALCE \[17\]). The research review decided the evaluation design (held-out comparison with bands) and the optimization order (BR-43), and the decision not to train a model in this version (ADR-10).

# 3 Software Requirements Specification

Chapter Overview

This chapter specifies what Kyro shall do. It catalogues the functional requirements of every module, specifies each requirement in detail together with the use cases , states the business rules that govern functional behavior, defines measurable non-functional requirements, and describes the external interfaces. Every requirement carries a unique identifier so that it can be traced to design, implementation and tests.

## 3.1 Functional Requirement Catalogue

Table 3.1 catalogues the functional requirements by module. Each requirement keeps the same identifier in the design, the traceability matrix (Table 6.12) and the test cases. Priority High marks requirements of the fully built modules; Medium marks the reduced-depth modules M6 and M7 and the simple landing page M9.

| **FR ID** | **Feature or Module** | **Requirement Title** | **Priority** | **Dependencies** |
|----|----|----|----|----|
| FR-1.1 | M1: Web Crawler | Crawl website pages | High | FR-1.3 |
| FR-1.2 | M1: Web Crawler | Crawl page limit and timeout | High | --- |
| FR-1.3 | M1: Web Crawler | URL validation | High | --- |
| FR-1.4 | M1: Web Crawler | Crawl concurrency limit | High | --- |
| FR-1.5 | M1: Web Crawler | Real-time queue position | High | FR-1.4 |
| FR-1.6 | M1: Web Crawler | Extract and store content | High | FR-1.1 |
| FR-1.7 | M1: Web Crawler | Thin content flagging | High | FR-1.6 |
| FR-1.8 | M1: Web Crawler | Weekly automatic re-crawl | High | FR-1.1, FR-1.6 |
| FR-1.9 | M1: Web Crawler | robots.txt compliance and excluded-path report | High | FR-1.1 |
| FR-1.10 | M1: Web Crawler | Passage indexing and rendered-page storage | High | FR-1.6 |
| FR-2.1 | M2: Query Simulator | URL-only setup, business profile and prompt generation | High | FR-1.6 |
| FR-2.2 | M2: Query Simulator | Shared Postgres cache for generic prompts | High | FR-2.1 |
| FR-2.3 | M2: Query Simulator | Combined Visibility Index computation | High | FR-2.7, FR-2.9, FR-2.10 |
| FR-2.4 | M2: Query Simulator | AI Queries results table | High | FR-2.6, FR-2.8 |
| FR-2.5 | M2: Query Simulator | Score-change email alert | High | FR-2.3, FR-2.11 |
| FR-2.6 | M2: Query Simulator | Search-enabled engine probing | High | FR-2.1, FR-2.2 |
| FR-2.7 | M2: Query Simulator | Measured Score per engine | High | FR-2.6 |
| FR-2.8 | M2: Query Simulator | Probe sampling and scheduling | High | FR-2.6 |
| FR-2.9 | M2: Query Simulator | Readiness scoring rubric | High | FR-1.6 |
| FR-2.10 | M2: Query Simulator | Google presence signal | High | FR-2.1 |
| FR-2.11 | M2: Query Simulator | Weekly snapshot and 4-week rolling score | High | FR-2.7 |
| FR-2.12 | M2: Query Simulator | Editable prompt panel | High | FR-2.1 |
| FR-2.13 | M2: Query Simulator | Accuracy Check | High | FR-1.6, FR-2.6 |
| FR-2.14 | M2: Query Simulator | Setup run rules, Back navigation and first analysis | High | FR-2.1, FR-2.12 |
| FR-2.15 | M2: Query Simulator | Website Scan: eligibility first | High | FR-2.9, FR-1.10 |
| FR-2.16 | M2: Query Simulator | Spot-checks | Medium | FR-2.12 |
| FR-3.1 | M3: Competitor Intelligence | Your competitors: suggestion, acceptance and crawl | High | FR-1.1, FR-2.3 |
| FR-3.2 | M3: Competitor Intelligence | AI visibility and Share of Voice (snapshot and weekly trend) | High | FR-3.1 |
| FR-3.3 | M3: Competitor Intelligence | Competitor topic and entity gaps | High | FR-3.1 |
| FR-3.4 | M3: Competitor Intelligence | Citation gaps | High | FR-3.1, FR-2.6 |
| FR-3.5 | M3: Competitor Intelligence | New competitor pages | High | FR-3.1 |
| FR-3.6 | M3: Competitor Intelligence | Keyword opportunities | Medium | FR-3.1 |
| FR-3.7 | M3: Competitor Intelligence | Keyword improvement | Medium | FR-8.9, FR-3.1 |
| FR-3.8 | M3: Competitor Intelligence | Optimize routing and task status | High | FR-3.6, FR-3.7, FR-4.1, FR-5.1 |
| FR-3.9 | M3: Competitor Intelligence | Competitors page controls and data labels | Medium | FR-3.1 |
| FR-4.1 | M4: Content Optimizer | Task routing and prioritization | High | FR-2.3, FR-4.10, FR-3.8 |
| FR-4.2 | M4: Content Optimizer | Passage-level evidence-informed rewrite | High | FR-4.1, FR-4.11 |
| FR-4.3 | M4: Content Optimizer | FAQ pair generation | High | FR-2.4 |
| FR-4.4 | M4: Content Optimizer | Heading and entity description suggestions | High | FR-4.1 |
| FR-4.5 | M4: Content Optimizer | JSON-LD schema generation | High | --- |
| FR-4.6 | M4: Content Optimizer | One-click content export | High | FR-4.2–4.5 |
| FR-4.7 | M4: Content Optimizer | GitHub pull request of optimized content | High | FR-4.2–4.5 |
| FR-4.8 | M4: Content Optimizer | Edit validation (fact guard) | High | FR-4.2, FR-4.12 |
| FR-4.9 | M4: Content Optimizer | Version history, simulated prediction and Measure tab | High | FR-4.2, FR-2.8 |
| FR-4.10 | M4: Content Optimizer | Page diagnosis and Diagnostics tab | High | FR-1.10, FR-2.4 |
| FR-4.11 | M4: Content Optimizer | Context pack | High | FR-4.10, FR-4.12 |
| FR-4.12 | M4: Content Optimizer | Evidence store and visible evidence list | High | FR-1.6, FR-1.10 |
| FR-4.13 | M4: Content Optimizer | Shared task status, apply detection and stale-edit check | High | FR-4.9, FR-1.8 |
| FR-5.1 | M5: Blog Article Generator | Topics table | High | FR-2.4, FR-3.1, FR-4.1 |
| FR-5.2 | M5: Blog Article Generator | Brief step and article generation | High | FR-5.1 |
| FR-5.3 | M5: Blog Article Generator | Article editor, preview and side panel | High | FR-5.2, FR-4.12 |
| FR-5.4 | M5: Blog Article Generator | Article output | High | FR-5.2 |
| FR-5.5 | M5: Blog Article Generator | Write my own mode | Medium | FR-5.3 |
| FR-5.6 | M5: Blog Article Generator | Article publication detection and verification | Medium | FR-5.2, FR-1.8 |
| FR-6.1 | M6: Programmatic SEO | Pattern detection (Page Builder: service and area pages) | Medium | FR-2.4 |
| FR-6.2 | M6: Programmatic SEO | Reusable page template generation | Medium | FR-6.1 |
| FR-6.3 | M6: Programmatic SEO | Batch page generation from variable data | Medium | FR-6.2 |
| FR-6.4 | M6: Programmatic SEO | Batch size and credit enforcement | Medium | FR-10.2, FR-10.3 |
| FR-6.5 | M6: Programmatic SEO | Credit usage estimate | Medium | FR-6.4 |
| FR-6.6 | M6: Programmatic SEO | ZIP export of generated pages | Medium | FR-6.3 |
| FR-6.7 | M6: Programmatic SEO | Page quality checks (similarity, unique share, unique facts) | Medium | FR-6.3 |
| FR-6.8 | M6: Programmatic SEO | Page Builder preview, metadata, schema and verification | Medium | FR-6.3, FR-6.6 |
| FR-7.1 | M7: Off-Page Visibility | Citation gaps and Listing workspace | Medium | FR-2.6 |
| FR-7.2 | M7: Off-Page Visibility | Reviews | Medium | --- |
| FR-7.3 | M7: Off-Page Visibility | Subreddits cited | Medium | --- |
| FR-7.4 | M7: Off-Page Visibility | Drafting with live checks | Medium | FR-7.1 |
| FR-7.5 | M7: Off-Page Visibility | Off-page progress tracker | Medium | FR-7.1–7.4 |
| FR-7.6 | M7: Off-Page Visibility | Reddit mention monitor (future work) | Medium | FR-7.3 |
| FR-7.7 | M7: Off-Page Visibility | Reddit panel from cited posts | Medium | FR-2.6, FR-7.3 |
| FR-7.8 | M7: Off-Page Visibility | Fix Reddit reply workspace | Medium | FR-7.7, FR-4.12 |
| FR-7.9 | M7: Off-Page Visibility | Weekly changes | Low | FR-2.6 |
| FR-8.1 | M8: Reports and Analysis | Main dashboard | High | FR-2.3, FR-3.2, FR-8.9 |
| FR-8.2 | M8: Reports and Analysis | Automated weekly email | High | FR-2.3, FR-3.5 |
| FR-8.3 | M8: Reports and Analysis | Exportable PDF audit report | High | FR-2.3 |
| FR-8.4 | M8: Reports and Analysis | Before/after report with Search Console | High | FR-4.2, FR-4.9 |
| FR-8.5 | M8: Reports and Analysis | Floating in-app AI assistant | High | FR-8.6 |
| FR-8.6 | M8: Reports and Analysis | Assistant live-data context injection | High | FR-8.5 |
| FR-8.8 | M8: Reports and Analysis | Results: did each change work? | High | FR-4.13, FR-2.11 |
| FR-8.9 | M8: Reports and Analysis | Google Analytics 4 and Search Console connection | High | FR-8.1 |
| FR-8.10 | M8: Reports and Analysis | Outcome check and niche-ranked advice (experiment) | Low | FR-8.8, FR-8.9 |
| FR-8.7 | M8: Reports and Analysis | Assistant human escalation and support tickets | Medium | FR-8.5 |
| FR-9.1 | M9: Landing Page | Public marketing page | Medium | --- |
| FR-9.2 | M9: Landing Page | Regional SME query optimization | Medium | --- |
| FR-9.3 | M9: Landing Page | Self-serve sign-up flow | Medium | FR-10.1 |
| FR-9.4 | M9: Landing Page | Pricing section with currency and billing toggles | Medium | --- |
| FR-9.5 | M9: Landing Page | Documentation pages | Medium | --- |
| FR-9.6 | M9: Landing Page | Free audit | Medium | FR-1.1, FR-2.9 |
| FR-9.7 | M9: Landing Page | Learn GEO blog | Low | FR-9.1 |
| FR-10.1 | M10: Registration and Subscription Management | User registration and login | High | --- |
| FR-10.2 | M10: Registration and Subscription Management | Plans, limits and feature gates | High | FR-10.1 |
| FR-10.3 | M10: Registration and Subscription Management | Per-billing-cycle usage tracking | High | FR-10.2 |
| FR-10.4 | M10: Registration and Subscription Management | Upgrade prompt at plan limit | High | FR-10.2, FR-10.3 |
| FR-10.5 | M10: Registration and Subscription Management | Payments (USD and PKR) | High | --- |
| FR-10.6 | M10: Registration and Subscription Management | Upgrade, downgrade, cancel | High | FR-10.2 |
| FR-10.7 | M10: Registration and Subscription Management | Credit reservation, charge and refund | High | FR-10.3 |
| FR-10.8 | M10: Registration and Subscription Management | Spend caps | High | FR-10.3 |
| FR-10.9 | M10: Registration and Subscription Management | Settings: Profile | High | FR-10.1 |
| FR-10.10 | M10: Registration and Subscription Management | Settings: Plan & billing | High | FR-10.5, FR-10.6 |
| FR-10.11 | M10: Registration and Subscription Management | Settings: Usage | High | FR-10.3 |
| FR-10.12 | M10: Registration and Subscription Management | Theme toggle | Low | FR-9.1 |
| FR-10.13 | M10: Registration and Subscription Management | Brands and brand switcher | High | FR-2.14 |
| FR-10.14 | M10: Registration and Subscription Management | Plan entitlements and lock states | High | FR-10.2 |
| FR-10.15 | M10: Registration and Subscription Management | Trial and yearly billing | Medium | FR-10.2 |
| FR-10.16 | M10: Registration and Subscription Management | Top-ups and add-ons | Medium | FR-10.7 |
| FR-10.17 | M10: Registration and Subscription Management | Settings: Connections | Medium | FR-8.9 |
| FR-10.18 | M10: Registration and Subscription Management | Settings: Notifications | Low | FR-8.2 |
| FR-10.19 | M10: Registration and Subscription Management | Settings: Security & data | High | FR-10.1 |
| FR-10.20 | M10: Registration and Subscription Management | History retention by plan | Low | FR-10.2 |

: Functional requirement catalogue

## 3.2 Functional Requirement Specification

Each requirement is specified in the table format of the template. The acceptance criteria state (1) the measurable pass condition for a valid input, (2) the required behaviour for invalid input or a failure, and (3) the test cases in Chapter 6 that verify the requirement.

### 3.2.1 M1: Web Crawler

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.1 |
| Title | Crawl website pages |
| Requirement | The system shall crawl the public pages of a submitted website URL breadth-first as a background task using Crawl4AI. |
| Source | Scope Document, Module 1 (Web Crawler), LI-2, LI-6 |
| Rationale | Every analysis in Kyro depends on the stored content of the brand’s own site. |
| Business Rule | BR-3, BR-4 |
| Dependencies | FR-1.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** Given a valid public URL, a crawl job is queued within 2 s, its status moves queued → running → completed, and every fetched page is stored with its depth in breadth-first order.<br>**Invalid input / failure:** If the site is unreachable (DNS error, HTTP 5xx on the home page) the job ends with status failed and a plain-language reason; no partial score is shown.<br>**Verified by:** FT-01, IT-02 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.2 |
| Title | Crawl page limit and timeout |
| Requirement | The system shall enforce the per-plan page cap per scan (10, 50, 100, or 100 per brand on Agency) and a 10-second timeout per page. |
| Source | Scope Document, Module 1 (Web Crawler), LI-6, Design revision 1.1 (change 13); updated in v1.6 |
| Rationale | Hard limits protect server stability and match the plan the user pays for. |
| Business Rule | BR-3 |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** A Free job stores at most 20 pages, Starter 50 and Pro 100; the job report shows pages stored versus the cap.<br>**Invalid input / failure:** A page that does not load within 10 s is skipped, logged with reason timeout and listed in the crawl report; the job continues.<br>**Verified by:** FT-01, BR-T01 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.3 |
| Title | URL validation |
| Requirement | The system shall validate every submitted URL before starting the job. |
| Source | Scope Document, Module 1 (Web Crawler) |
| Rationale | Bad input must be rejected before it consumes crawler capacity or reaches internal addresses. |
| Business Rule | --- |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** https://example.com is accepted and queued.<br>**Invalid input / failure:** ftp://x, http://localhost, private IP ranges (10.x, 192.168.x, 127.x) and malformed strings are rejected with HTTP 400 and the message “Please enter a valid public website address”; no job is created.<br>**Verified by:** UT-10 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.4 |
| Title | Crawl concurrency limit |
| Requirement | The system shall limit crawl concurrency to two concurrent browsers and five jobs per user per day to prevent system crashes. |
| Source | Scope Document, Module 1 (Web Crawler), LI-6 |
| Rationale | Browsers are memory-heavy, unbounded concurrency would crash the single VPS. |
| Business Rule | BR-3 |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** With ten queued jobs, never more than two browsers run at the same time (worker log), and a user's first five jobs in a day are accepted.<br>**Invalid input / failure:** The sixth job from the same user on the same day is refused with HTTP 429 and the message stating the daily limit and reset time.<br>**Verified by:** BR-T12, NF-03 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.5 |
| Title | Real-time queue position |
| Requirement | The system shall display a queue position, derived from the queue length, to users whose jobs are waiting. |
| Source | Scope Document, Module 1 (Web Crawler) |
| Rationale | Waiting users should know the system is working, not stuck. This is the first feature cut if the schedule slips. |
| Business Rule | --- |
| Dependencies | FR-1.4 |
| Priority | High |
| Acceptance Criteria | **Pass:** A waiting job shows its queue position (for example 3 of 5), and the number decreases by one each time a job ahead of it finishes.<br>**Invalid input / failure:** If the queue length cannot be read, the screen shows “Waiting in queue” without a number instead of an error.<br>**Verified by:** FT-33 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.6 |
| Title | Extract and store content |
| Requirement | The system shall extract and store page text, headings, FAQ blocks, meta tags, and JSON-LD (via extruct and trafilatura) in the database. |
| Source | Scope Document, Module 1 (Web Crawler) |
| Rationale | Scoring, gap analysis and optimization all need clean structured content. |
| Business Rule | --- |
| Dependencies | FR-1.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** For every stored page, text, headings (H1–H6), FAQ blocks, meta title and description and JSON-LD are saved and visible in the page detail view.<br>**Invalid input / failure:** A page with invalid JSON-LD is still stored; the invalid block is recorded with a parse error flag rather than discarded silently.<br>**Verified by:** FT-01 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.7 |
| Title | Thin content flagging |
| Requirement | The system shall flag pages that are missing or have fewer than 300 words as thin content. |
| Source | Scope Document, Module 1 (Web Crawler) BR-2 |
| Rationale | Thin pages are unlikely to be cited and should be fixed first. |
| Business Rule | BR-2 |
| Dependencies | FR-1.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** A page with 299 words or no content is flagged “Too little text”; a page with 300 words is not flagged.<br>**Invalid input / failure:** A page whose text cannot be extracted is flagged thin and marked “content not readable”.<br>**Verified by:** UT-12 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.8 |
| Title | Weekly automatic re-crawl |
| Requirement | The system shall automatically re-crawl all selected brand websites every week, skipping pages whose content hash is unchanged, to detect changes and refresh scores. |
| Source | Scope Document, Module 1 (Web Crawler), Design revision 1.1 |
| Rationale | Sites change, stale data gives misleading scores. Skipping unchanged pages saves cost. |
| Business Rule | BR-9 |
| Dependencies | FR-1.1, FR-1.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** The weekly scheduled job re-crawls each active brand without user action; with 3 of 50 pages changed, exactly 3 pages are re-processed (content hash comparison).<br>**Invalid input / failure:** If the weekly crawl fails, the previous data is kept, the failure is logged and the job is retried at the next scheduled run.<br>**Verified by:** FT-02 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-1.9 |
| Title | robots.txt compliance and excluded-path report |
| Requirement | The system shall check robots.txt under its own user agent (urllib.robotparser) before crawling, skip disallowed paths, and report the excluded paths to the user. |
| Source | LI-2, BO-6 Design revision 1.1 |
| Rationale | Respecting site owners’ rules is an ethical and legal requirement and builds trust. |
| Business Rule | BR-4 |
| Dependencies | FR-1.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Paths disallowed for the Kyro user agent are never requested (verified from the request log) and are listed in the excluded-paths report.<br>**Invalid input / failure:** If robots.txt cannot be fetched (timeout or 5xx), the crawl proceeds conservatively on the home page only and the user is informed.<br>**Verified by:** UT-11, BR-T02 |

### 3.2.2 M2: Query Simulator

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.1 |
| Title | URL-only setup, business profile and prompt generation |
| Requirement | The system shall start setup from the website URL alone (button “Analyze”). A collapsed “Advanced details (optional)” section shall accept business name, city and country, services, target customers, year founded, known competitors, language and goal (leads, calls or sales); fields left empty are detected from the site, and entered facts are stored in the evidence store labelled “owner-provided information” and used by Accuracy Check. While the crawl runs, progress (robots.txt, readiness checks) shall be shown. The system shall then show an editable “Here’s what we found” card (category, services, city, brand name variations) with a one-click “Looks right, continue”, together with the readiness preview, which needs no AI calls. The system shall generate about 50 prompts grouped by topic across informational, consideration and transactional intents, each tagged with a funnel stage and an optional persona. If the site cannot be crawled, a short description form shall build the profile instead. Once competitors are known, optional “X vs Y” comparison prompts shall be offered under “Add more topics”. |
| Source | Scope Document, Module 2 Query Simulator Design revision 1.1; updated in v1.5 |
| Rationale | Prompts model what real customers ask, without them nothing can be measured. |
| Business Rule | BR-28, BR-40 |
| Dependencies | FR-1.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** Entering only a URL produces an editable profile and about 50 prompts grouped by topic; owner-provided facts appear in the evidence store with that label; an uncrawlable site shows the description form and still produces a profile.<br>**Invalid input / failure:** A malformed URL is rejected inline and no setup run is created.<br>**Verified by:** FT-01, FT-50, FT-51 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.2 |
| Title | Shared Postgres cache for generic prompts |
| Requirement | The system shall check a shared Postgres cache keyed by normalized prompt, engine, model, week for generic prompts before any engine call, and shall never share brand-specific prompts or user data through the cache. Redis shall not be used for this cache. |
| Source | Design revision 1.1 |
| Rationale | A shared cache of generic answers keeps cost tied to niches rather than users, without hiding real changes key includes the week. |
| Business Rule | BR-5 |
| Dependencies | FR-2.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** A generic prompt probed twice in one week by two different users causes exactly one engine call; the second request is served from the shared cache.<br>**Invalid input / failure:** A brand-specific prompt or any row with a user identifier is never written to the shared cache (cache-content audit returns zero such rows).<br>**Verified by:** FT-06, BR-T03, NF-10 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.3 |
| Title | Combined Visibility Index computation |
| Requirement | The system shall compute the Combined Visibility Index (0–100) as 0.50 × Measured Score + 0.35 × Readiness Score + 0.15 × Google presence, with tunable weights. Before any probe exists the system shall display “Readiness estimate only. Any combined number across engines shall be labelled across tracked engines. |
| Source | Design revision 1.1 Scope Document, Module 2 (Query Simulator) |
| Rationale | Gives the user one headline number that combines observed outcomes with content readiness. |
| Business Rule | BR-1, BR-21 |
| Dependencies | FR-2.7, FR-2.9, FR-2.10 |
| Priority | High |
| Acceptance Criteria | **Pass:** With M = 60, R = 50, G = 20 the CVI shown is 50.5; with no probe data only “Readiness (estimate)” is shown; combined numbers carry the label “across tracked engines”.<br>**Invalid input / failure:** If Google presence is unavailable, its weight is redistributed proportionally (CVI = (0.50M + 0.35R)/0.85) and the CVI is marked “Google presence unavailable”.<br>**Verified by:** UT-06, FT-08 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.4 |
| Title | AI Queries results table |
| Requirement | The system shall display the AI Queries table. For each tracked question it shall show the funnel stage; Mentioned (Yes or No, with the number of engines that named the brand and a “re-run” marker); who appeared instead, labelled brand or source; Impact (High, Medium or Low, from funnel stage and competitor presence); a Pin action; and an expandable row with the answer text, cited sources, rank and sentiment per engine. The engine filter shall list only the engines in the user’s plan and update the summary rate and its Wilson 95% band. The summary shall state the probes this week and the plan’s question limit. A lost prompt routes to Improve Pages or Blog Writer. On the Free plan the page is a one-time snapshot: adding questions, pins and spot-checks are locked. |
| Source | Scope Document, Module 2 (Query Simulator); updated in v1.5; updated in v1.6 |
| Rationale | Users need to see the evidence behind scores, not only the numbers. |
| Business Rule | BR-10, BR-22, BR-35 |
| Dependencies | FR-2.6, FR-2.8 |
| Priority | High |
| Acceptance Criteria | **Pass:** A Starter user sees ChatGPT, Gemini and Perplexity only; a Pro user also sees Claude; filtering changes the summary and band.<br>**Invalid input / failure:** On Free, Test new query, Pin and Spot-check are disabled with an upgrade prompt.<br>**Verified by:** FT-05, FT-52, FT-99 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.5 |
| Title | Score-change email alert |
| Requirement | The system shall send an automated email alert only when a change in a score exceeds its confidence band. |
| Source | Scope Document, Module 2 Query Simulator Design revision 1.1 |
| Rationale | Small movements are sampling noise alerting on them would erode trust. |
| Business Rule | BR-10 |
| Dependencies | FR-2.3, FR-2.11 |
| Priority | High |
| Acceptance Criteria | **Pass:** A score change whose new Wilson interval overlaps the previous interval sends no email; a change outside the band sends exactly one email within the next scheduled run.<br>**Invalid input / failure:** If email delivery fails, the alert is retried with back-off and shown as an in-app notification.<br>**Verified by:** FT-12, IT-08 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.6 |
| Title | Search-enabled engine probing |
| Requirement | The system shall probe the engines included in the user’s plan through search-enabled APIs, using one thin adapter per provider that returns a common ProbeResult (engine, exact model ID, prompt, answer text, sources with resolved domains, timestamp, raw JSON). Free uses Gemini only; Starter uses ChatGPT, Gemini and Perplexity; Pro and Agency add Claude. Gemini redirect links shall be resolved to real domains. |
| Source | Design revision 1.1; updated in v1.6 |
| Rationale | A non-browsing model cannot show whether a brand is really recommended, search-enabled APIs get closer to what users see. |
| Business Rule | BR-21, BR-22, BR-46 |
| Dependencies | FR-2.1, FR-2.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** Probing one prompt returns one ProbeResult per enabled engine containing the exact model ID, answer text, timestamp and sources resolved to real domains.<br>**Invalid input / failure:** A failing engine is retried up to 3 times with back-off and then shown as “unavailable”, never as a score of 0; other engines are unaffected.<br>**Verified by:** FT-05, IT-03, NF-06 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.7 |
| Title | Measured Score per engine |
| Requirement | The system shall compute, for each engine, Measured Score = 100 × (0.35 · mention + 0.25 · citation + 0.20 · prominence + 0.20 · sentiment) from per-run values defined in BR-20, averaged over all runs, so that a brand never mentioned scores 0. The system shall also compute detection rate, top-3 visibility, average position and share of voice. Share of voice is each tracked brand’s share of all tracked-brand mentions across non-branded tracked prompts, per engine and across tracked engines, with a Wilson 95% interval. It is a share of AI answers, not of traffic, and is shown on the Competitors page and as “% of AI answers” on the dashboard’s Top 5 Competitors card. |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | The scope had no formula for measured visibility weights are adapted from geoptimizer.io with credit. |
| Business Rule | BR-20, BR-21 |
| Dependencies | FR-2.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** For recorded fixture runs the per-engine Measured Score equals a hand calculation to two decimal places; share of voice and its interval for a fixture of 20 answers equal a hand calculation; branded prompts are excluded from share of voice.<br>**Invalid input / failure:** A never-mentioned brand scores 0 and has share of voice 0 with its interval shown.<br>**Verified by:** UT-01, FT-53 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.8 |
| Title | Probe sampling and scheduling |
| Requirement | The system shall ask each tracked question once a week on every engine in the plan, slicing questions across the week (day = hash(prompt_id) mod 7), and shall run one more time when an answer flips (the brand appears or disappears) or when the question’s recent mention rate is between 20% and 80%, which averages about 1.3 runs a week. The number of runs behind every rate shall be stored and shown. New questions stay out of the score until a full weekly snapshot exists. Generic prompts are answered from the shared cache where possible (BR-5). |
| Source | Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Controls cost and smooths load while still re-checking every prompt weekly. |
| Business Rule | BR-22 |
| Dependencies | FR-2.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** Over seven days every question runs once per plan engine; a question with mention rate 0.5 or a flipped answer gets one extra run, one at 0.1 does not.<br>**Invalid input / failure:** If an engine fails, runs are retried with back-off and only completed runs are counted.<br>**Verified by:** UT-04, FT-54 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.9 |
| Title | Readiness scoring rubric |
| Requirement | The system shall compute a Readiness Score (0–100) from the explicit rubric: Content Quality 25, Semantic Relevance 25, Entity Clarity 20, FAQ Coverage 15, and Citation, Structured Data and AI Access 15, with sub-checks, bands (Critical, Foundation, Good, Excellent), and checks marked informational only. |
| Source | Design revision 1.1 |
| Rationale | The scope’s formula had no concrete checks, an explicit rubric makes the readiness score explainable. |
| Business Rule | BR-24 |
| Dependencies | FR-1.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** The readiness view shows each sub-check, its points and the band; the five category maxima sum to 100 (25/25/20/15/15) and informational checks are shown as unscored.<br>**Invalid input / failure:** If a page cannot be analysed for one check, that check scores 0 with the reason shown, and the rest of the rubric is still computed.<br>**Verified by:** FT-09 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.10 |
| Title | Google presence signal |
| Requirement | The system shall compute Google presence as the share of core prompts, in keyword form, for which the brand’s domain is in the top 10 results returned by the SerpProvider. |
| Source | Design revision 1.1 |
| Rationale | Google remains a major discovery channel and complements AI measurement. |
| Business Rule | BR-1 |
| Dependencies | FR-2.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** For a fixture of 10 keyword-form prompts where the brand domain appears in the top 10 for 4, Google presence = 40.<br>**Invalid input / failure:** If the SerpProvider is unavailable, Google presence is shown as “unavailable” and handled as in FR-2.3.<br>**Verified by:** FT-10 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.11 |
| Title | Weekly snapshot and 4-week rolling score |
| Requirement | The system shall report a weekly snapshot and a 4-week rolling score with a Wilson 95% confidence band, each clearly labelled, and shall mark model changes on the trend chart. When the new and previous bands overlap, the weekly change shall be labelled “within noise”. The probes behind each engine’s score shall be shown, with an estimate of the probes needed to detect a change of a given size (for example about 93 probes per group to detect a rise from 30% to 50% at 80% power). Forecasts shall appear only after about six weekly points. |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | One scan is noisy and a silent model change looks like a real drop. |
| Business Rule | BR-23 |
| Dependencies | FR-2.7 |
| Priority | High |
| Acceptance Criteria | **Pass:** After five weekly snapshots the dashboard shows the labelled weekly and rolling values with bands; overlapping bands show “within noise”; probe counts per engine are shown.<br>**Invalid input / failure:** With fewer than six weekly points no forecast is shown.<br>**Verified by:** FT-07, FT-55 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.12 |
| Title | Editable prompt panel |
| Requirement | The system shall let users review the generated questions grouped by topic with Select All, Deselect All, add topic, add custom question and Back, pre-selected up to the plan limit with a counter. Limits are 10 (Free, recommended only, no review screen), 15 (Starter), 40 (Pro) and 75 (Agency, one pool shared across brands). Only active questions count; pausing a question frees its slot at once. The extra-questions add-on raises the limit by 25. Users can later accept, edit, add, pin and pause questions and tag them by funnel stage and persona. |
| Source | Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Users know their customers best editable prompts add trust and relevance. |
| Business Rule | BR-28, BR-40, BR-47, BR-53 |
| Dependencies | FR-2.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** The counter never exceeds the plan limit; pausing a question frees a slot; on Agency the pool counts every brand’s active questions.<br>**Invalid input / failure:** Selecting beyond the limit is blocked with an upgrade or add-on prompt.<br>**Verified by:** FT-08, FT-56, FT-100 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.13 |
| Title | Accuracy Check |
| Requirement | The system shall extract factual claims about the brand (price, service, location, hours, contact) from stored answers, retrieve the most similar crawled pages and owner-provided facts from the evidence store by pgvector similarity, and judge each claim as supported, contradicted or unverifiable with a quoted evidence line. Contradicted and unverifiable claims shall be shown as fixes, limited per plan; a contradicted claim shall create a High-priority Improve Pages task. The dashboard shall show “N claims AI makes about you are contradicted by your website”. The Accuracy Check tab shall show the checker’s measured quality (precision and recall of “contradicted” on the labelled set, Section 6.7) once it has been measured. |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | It reuses stored data and gives SMEs concrete fixes when AI engines state wrong facts. |
| Business Rule | BR-26, BR-35 |
| Dependencies | FR-1.6, FR-2.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** For an answer stating one correct and one wrong price, the check returns supported and contradicted verdicts with quoted evidence; the contradicted claim appears as a High task in Improve Pages.<br>**Invalid input / failure:** With no matching evidence the verdict is “unverifiable”, never “contradicted”.<br>**Verified by:** FT-11, FT-57 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.14 |
| Title | Setup run rules, Back navigation and first analysis |
| Requirement | The setup flow runs once per brand: Add website, Scan and confirm profile, Review questions, Analysis, Competitors, Complete. No AI measurement runs until the account’s email address is verified. Every step shall offer Back: step 1 returns to the previous screen (or to Settings › Brands when adding a brand); step 2 cancels the scan and returns to the URL, keeping a finished scan unless the URL changes; step 4 returns to the questions (to the profile on Free) and keeps finished analysis results; steps 5 and 6 return one step. Analysis shows staged progress for each engine in the plan; the user may leave and receives an email when it finishes. Competitor suggestions are limited to the plan’s competitor count. A user who leaves resumes at the saved step; returning users go to the dashboard. On Free only the URL is asked and the question review is skipped. When adding a brand on Agency, the header reads “Add a brand · n of 5” and the new brand starts in a “first measurement in progress” state. GA4 and Search Console are offered after the dashboard loads. |
| Source | Confirmed change set v1.5 (setup flow); updated in v1.6 |
| Rationale | A short, resumable setup gets the user to a real first result with few clicks. |
| Business Rule | BR-31, BR-40, BR-51 |
| Dependencies | FR-2.1, FR-2.12 |
| Priority | High |
| Acceptance Criteria | **Pass:** Back works on every step without losing a finished scan or analysis; an unverified email blocks measurement; reloading resumes at the saved step.<br>**Invalid input / failure:** Accepting more competitors than the plan allows shows the limit.<br>**Verified by:** FT-50, FT-77, FT-101 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.15 |
| Title | Website Scan: eligibility first |
| Requirement | The Website Scan screen shall list Eligibility checks (AI crawler access, XML sitemap, HTTPS, readable without JavaScript, canonical tags, Organization and LocalBusiness schema, pages indexed in Google from Search Console) before Content checks (unique titles, heading structure, contact and about pages, FAQ content, pricing and timelines stated, verified statistics or sources on service pages, answer-first summary at the top of key pages, dates on articles, thin pages). Each failed check offers “Fix in Improve Pages”. Coverage shall be shown as “pages the crawler could read”; no figure claiming what AI engines have indexed shall be shown. llms.txt is informational only. |
| Source | Confirmed change set v1.5 (research review: GEO, C-SEO Bench, AutoGEO) |
| Rationale | An unreachable page cannot be cited, so eligibility is fixed first; the new content checks follow the published evidence. |
| Business Rule | BR-24, BR-43 |
| Dependencies | FR-2.9, FR-1.10 |
| Priority | High |
| Acceptance Criteria | **Pass:** Eligibility checks appear above content checks; each failed check opens the matching Improve Pages task.<br>**Invalid input / failure:** Without Search Console the indexing check shows “Connect Search Console”.<br>**Verified by:** FT-78 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-2.16 |
| Title | Spot-checks |
| Requirement | The system shall let the user re-run up to 5 pinned questions immediately on every engine in the plan, limited to 4 spot-checks a month on Starter, 8 on Pro and 10 on Agency, resetting monthly. Spot-checks use no credits and are counted in the usage ledger. They are locked on Free. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Gives a quick check after a change without waiting for the weekly run. |
| Business Rule | BR-46 |
| Dependencies | FR-2.12, FR-2.6 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A spot-check with 3 pinned questions on Pro runs 3 × 4 engines and decrements the monthly count.<br>**Invalid input / failure:** With no pinned questions or no spot-checks left the action is refused with the reason.<br>**Verified by:** FT-112 |

### 3.2.3 M3: Competitor Intelligence

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.1 |
| Title | Your competitors: suggestion, acceptance and crawl |
| Requirement | The system shall show competitor chips for competitors the user added and those suggested from AI answers, each with accept, reject or remove, and an Add competitor box with a counter against the plan limit: 0 on Free, 2 on Starter, 5 on Pro and 5 per brand on Agency (BR-6). Only brands are listed; directories, media and marketplaces appear in Off-Site. Competitors are measured from the same answers, so they add no probe cost. |
| Source | Scope Document, Module 3 Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Competitor comparison needs the same measurements as the user’s own site. |
| Business Rule | BR-4, BR-6 |
| Dependencies | FR-1.1, FR-2.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** A Starter user can accept two competitors and the third is refused with the limit shown.<br>**Invalid input / failure:** On Free the Competitors page is locked with an upgrade path.<br>**Verified by:** FT-12, FT-58 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.2 |
| Title | AI visibility and Share of Voice (snapshot and weekly trend) |
| Requirement | The Share of Voice section shall show, for the selected engine (All, ChatGPT, Gemini, Perplexity, and Claude on Pro and Agency): the brand’s share of AI answers with its change over the last 8 weekly snapshots; its rank among tracked brands; and the leader with its share. A snapshot panel lists each brand, sorted by share, with a bar for its share of the N tracked answers that name it, a bracket for the Wilson 95% band, and the change in points over 8 weeks. A trend panel shows the last 8 weekly snapshots per brand with a Chart / Table toggle; the chart marks model changes (for example “Gemini model update”) and labels each line’s latest value. Below, “Where they win” lists prompts where a competitor appears and the brand does not, and a footnote defines Share of Voice as the share of tracked AI answers that name each brand, not website traffic, with branded questions excluded. A change or gap is called only when the brackets do not overlap. |
| Source | Scope Document, Module 3; updated in v1.5; updated in v1.6 |
| Rationale | A side-by-side view turns scores into a competitive picture. |
| Business Rule | BR-21, BR-36 |
| Dependencies | FR-2.7, FR-3.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** For the fixture (You 16%→24%, Lahore Tax Advisors 30%→28% over 8 weeks, N = 50) the section shows 24%, ▲ 8 pts, rank #2 of 4, leader 28%, and the table matches the stored weekly values; switching engine updates all panels.<br>**Invalid input / failure:** With fewer than 2 weekly snapshots the trend shows “Trend appears after the second weekly snapshot”.<br>**Verified by:** FT-13, FT-59, FT-102 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.3 |
| Title | Competitor topic and entity gaps |
| Requirement | The system shall cluster page embeddings (KMeans) and list, in a Topic gaps table, the topics, FAQ categories and entity types that competitors cover on their sites and the brand does not. Columns: Topic, Competitors covering it, Your coverage, Action (“Optimize”, which opens Blog Writer pre-filled with the topic). |
| Source | Scope Document, Module 3; updated in v1.5 |
| Rationale | Shows what competitors cover that the brand does not. |
| Business Rule | --- |
| Dependencies | FR-3.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Each listed topic is present on at least one competitor’s pages and absent from the brand’s; Optimize opens Blog Writer with the topic pre-filled.<br>**Invalid input / failure:** With too few pages to cluster, the section shows an explanatory empty state.<br>**Verified by:** FT-14, FT-60 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.4 |
| Title | Citation gaps |
| Requirement | The system shall identify, from stored probe citations, the sources cited in answers that name a competitor but not the user’s brand. Directories, review sites, media and video are shown in Off-Site citation gaps (FR-7.1); Reddit and forum threads are shown in the Off-Site Reddit panel (FR-7.7). |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | Citation data is real and avoids paid backlink APIs. |
| Business Rule | BR-29 |
| Dependencies | FR-3.1, FR-2.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every listed source was cited in at least one answer that names a competitor but not the brand, and the citing prompt is shown; threads and other sources appear in their separate Off-Site sections.<br>**Invalid input / failure:** With no citation data, Off-Site shows an empty state.<br>**Verified by:** FT-21 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.5 |
| Title | New competitor pages |
| Requirement | The system shall detect new competitor URLs by a daily sitemap diff, list them in a “New competitor pages” section (Pro), and send an email alert to the user. |
| Source | Scope Document, Module 3, Design revision 1.1; updated in v1.5 |
| Rationale | Early warning of competitor content lets the user respond between weekly re-crawls. |
| Business Rule | BR-9 |
| Dependencies | FR-3.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** A URL added to a competitor sitemap appears in the section and triggers one email after the next daily diff.<br>**Invalid input / failure:** If a sitemap is missing or invalid, the competitor is skipped and the reason is logged.<br>**Verified by:** FT-15 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.6 |
| Title | Keyword opportunities |
| Requirement | The system shall list keywords that competitors rank for and the brand does not, with the subtitle “High-priority keywords and gaps for on-page content”, a row of “Analyzed competitors” chips, tabs All (n), Top 20 and Top 10, a search box for keywords or competitors, and columns Keyword, Volume, Intent (informational, commercial, local, transactional), Competitor, Their position and Action (Optimize). The footer reads “Showing n of n opportunities · Data cached for 7 days”. Data comes from a keyword data provider (to be selected). Where volume is unavailable the column is hidden. Starter sees the top 10 rows; Pro sees full tables. |
| Source | Confirmed change set v1.5 (Competitors specification) |
| Rationale | Shows search demand the brand is missing, next to AI visibility. |
| Business Rule | BR-37, BR-42 |
| Dependencies | FR-3.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Tabs, search and the footer count match the stored rows; a Starter user sees at most 10 rows.<br>**Invalid input / failure:** Without a provider the section shows an explanatory empty state, never placeholder numbers.<br>**Verified by:** FT-79 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.7 |
| Title | Keyword improvement |
| Requirement | The system shall list keywords where the brand is absent or ranks weakly, with the subtitle “Keywords where your domain doesn’t appear in the top results”, the same tabs, search and count badge, and columns Keyword, Volume, Current position (badge such as #12, or “Not ranking”) and Action (Optimize). Data comes from the user’s Search Console queries plus search-result checks. Where position is unknown it shows “Not ranking” or “Connect Search Console”. |
| Source | Confirmed change set v1.5 (Competitors specification) |
| Rationale | Turns weak rankings into concrete page tasks. |
| Business Rule | BR-37, BR-42 |
| Dependencies | FR-8.9, FR-3.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Positions match the Search Console fixture; rows without a position show the right label.<br>**Invalid input / failure:** Without Search Console the section shows the connect prompt.<br>**Verified by:** FT-79 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.8 |
| Title | Optimize routing and task status |
| Requirement | Optimize shall route a keyword the brand does not rank for to Blog Writer pre-filled with the keyword; a keyword ranking about #11 to #30 to Improve Pages for the ranking URL; and a topic gap to Blog Writer pre-filled with the topic. The row then leaves the open list and moves through In progress, Done and Verified (after the next measurement); a “Show completed” toggle brings completed rows back. |
| Source | Confirmed change set v1.5 (Competitors specification) |
| Rationale | One action per gap, with the same statuses everywhere. |
| Business Rule | BR-34 |
| Dependencies | FR-3.6, FR-3.7, FR-4.1, FR-5.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Each routing case opens the correct target pre-filled; the row status changes and the row is hidden until “Show completed” is on.<br>**Invalid input / failure:** If the target page no longer exists, the row routes to Blog Writer.<br>**Verified by:** FT-80 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-3.9 |
| Title | Competitors page controls and data labels |
| Requirement | The Competitors page shall show the title “Competitors” with “Discover what your competitors win that you don’t”, a banner with the domain and data date, Collapse All and Expand All, and per-section Collapse, Refresh and a count badge. Refresh is limited to 2 a day per section and counts toward plan usage. Each section shows its source and “data as of”. Starter shows the top 10 keyword rows; Pro and Agency show full tables and New competitor pages. The dashboard shows only the compact Top 5 Competitors card. |
| Source | Confirmed change set v1.5 (Competitors specification); updated in v1.6 |
| Rationale | Makes each number traceable to its source and date. |
| Business Rule | BR-42, BR-44, BR-46 |
| Dependencies | FR-3.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Every section shows its source and date; Refresh within the cooldown is refused.<br>**Invalid input / failure:** A refresh over the plan limit shows the upgrade prompt.<br>**Verified by:** FT-81 |

### 3.2.4 M4: Content Optimizer

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.1 |
| Title | Task routing and prioritization |
| Requirement | The system shall create Improve Pages tasks from page diagnosis and from incoming links: Optimize on a Competitors keyword-improvement row ranking about #11 to #30 (opens the ranking URL), a lost prompt in AI Queries, a contradicted claim in Accuracy Check, a failed Website Scan check, and the dashboard’s “Fix first”. New-topic gaps go to Blog Writer. Each task shall carry a priority label (High, Medium or Low; contradicted claims are always High) computed from readiness deficit × relevance to prompts where the brand is absent, plus the keyword’s position and the page’s Search Console impressions when available. Tasks follow the fix order in BR-43. Each task shall show a “Why this task” box with the keyword or prompt, the competitor who appeared and the current position. No projected point or traffic gain shall be shown. |
| Source | Scope Document, Module 4; updated in v1.5 |
| Rationale | Effort should go to pages that matter most for missing prompts. |
| Business Rule | BR-27, BR-35, BR-43 |
| Dependencies | FR-2.3, FR-4.10, FR-3.8 |
| Priority | High |
| Acceptance Criteria | **Pass:** Each incoming link opens the correct page with a “Why this task” box; a contradicted claim is High; ordering matches a manual calculation on the fixture site; no “+N pts” appears.<br>**Invalid input / failure:** A task without evidence is not shown above Medium.<br>**Verified by:** FT-16, FT-61 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.2 |
| Title | Evidence-informed content rewrite |
| Requirement | The system shall rewrite weak passages with the writing LLM using a structured prompt (clarity, fluency, direct answer first, entity definitions, comparison tables and FAQs where relevant), and shall display the original and improved versions in a split-screen before/after view. It shall use only verified statistics, quotations and sources from the evidence store and shall never invent them; where support is missing it inserts [ADD VERIFIED STAT]. The result shall show a key-point check: each key fact of the original is marked kept, contradicted or blocked, and an edit that drops or contradicts a key point is rejected. When the task came from a keyword row, the keyword is included in the context pack. The system shall not promise any ranking or visibility lift. The user-facing subtitle is “Diagnose, rewrite, check, export, measure”. |
| Source | Scope Document, Module 4, Design revision 1.1; updated in v1.5 |
| Rationale | Research shows most rewriting tricks are ineffective, so Kyro limits itself to clarity, fluency and answer-first structure and promises no lift. |
| Business Rule | BR-7, BR-27 |
| Dependencies | FR-4.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** The editor shows original and rewritten text side by side with the key-point check; numbers in the rewrite all resolve to evidence items; the screen states that no lift is promised.<br>**Invalid input / failure:** If the writing LLM fails, the credit is refunded and the original is kept.<br>**Verified by:** FT-17, FT-62 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.3 |
| Title | FAQ pair generation |
| Requirement | The system shall generate FAQ question-and-answer pairs per page, based on prompts that the current page content does not address, and shall show which lost prompt each FAQ answers. |
| Source | Scope Document, Module 4; updated in v1.5 |
| Rationale | FAQs mirror how users ask AI engines and are easy to cite. |
| Business Rule | BR-7 |
| Dependencies | FR-2.4 |
| Priority | High |
| Acceptance Criteria | **Pass:** For each prompt that the page does not address, one FAQ pair is produced from page or evidence-store facts and labelled with that prompt.<br>**Invalid input / failure:** A prompt with no supporting evidence produces an FAQ with [ADD VERIFIED STAT].<br>**Verified by:** FT-18 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.4 |
| Title | Heading and entity description suggestions |
| Requirement | The system shall suggest improved heading structures and entity descriptions so AI systems can identify what the brand does and who it serves. |
| Source | Scope Document, Module 4 |
| Rationale | Clear structure and entities help engines identify what the brand does. |
| Business Rule | --- |
| Dependencies | FR-4.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Each analysed page shows suggested headings and an entity description that the user can accept, edit or dismiss.<br>**Invalid input / failure:** A page with no headings receives a suggested H1/H2 outline instead of an error.<br>**Verified by:** FT-37 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.5 |
| Title | JSON-LD schema generation |
| Requirement | The system shall generate ready-to-paste JSON-LD for FAQPage, Organization, Article, and Product from Pydantic templates, the LLM shall write only the text fields. |
| Source | Scope Document, Module 4 |
| Rationale | Schema markup is technical and error-prone for non-technical users. |
| Business Rule | --- |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** Generated FAQPage, Organization, Article and Product JSON-LD parses as valid JSON-LD and passes schema.org type checks; only text fields come from the LLM.<br>**Invalid input / failure:** If a required field cannot be filled from the evidence store, the field is left as a marked placeholder and the block is labelled incomplete.<br>**Verified by:** FT-38 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.6 |
| Title | One-click content export |
| Requirement | The system shall allow one-click export of optimized content as an HTML file, plain text or Word document, and shall show copy-ready blocks with placement hints (for example “place under heading X”) next to the export buttons. |
| Source | Scope Document, Module 4, LI-4; updated in v1.5 |
| Rationale | Kyro does not publish to CMSs, so export must be effortless. |
| Business Rule | BR-19 |
| Dependencies | FR-4.2–4.5 |
| Priority | High |
| Acceptance Criteria | **Pass:** One click downloads .html, .txt or .docx matching the accepted edits; each copy block shows its placement hint.<br>**Invalid input / failure:** If export fails, an error is shown and no partial file is offered.<br>**Verified by:** FT-19 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.7 |
| Title | GitHub pull request of optimized content |
| Requirement | The system shall allow users to connect a GitHub account via OAuth and open a pull request containing optimized content against a selected repository and branch, with a Kyro-generated branch name, a descriptive title, and a file diff. |
| Source | Scope Document, Module 4, LI-10 |
| Rationale | Lets developers review changes in their normal workflow. |
| Business Rule | BR-14 |
| Dependencies | FR-4.2–4.5 |
| Priority | High |
| Acceptance Criteria | **Pass:** After GitHub OAuth, a pull request is opened on a Kyro-named branch with a descriptive title and file diff; nothing is committed to the default branch or merged.<br>**Invalid input / failure:** If authorization is revoked or the repository is protected, the user sees the GitHub error (HTTP 403/502) and file export is offered instead.<br>**Verified by:** FT-18 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.8 |
| Title | Fact guard |
| Requirement | The system shall verify that every number or quotation in generated output appears in the source page or the user’s fact bank, and otherwise insert the placeholder [ADD VERIFIED STAT]. |
| Source | Design revision 1.1 |
| Rationale | Invented statistics damage trust and accuracy. |
| Business Rule | BR-25 |
| Dependencies | FR-4.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every number or quotation in accepted output appears in the source page or evidence store; others are replaced with [ADD VERIFIED STAT].<br>**Invalid input / failure:** An edit in which a placeholder was inserted is marked flagged, not accepted.<br>**Verified by:** UT-09, UT-13, BR-T09, NF-18 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.9 |
| Title | Version history, simulated prediction and Measure tab |
| Requirement | The system shall keep versioned generated content with a difflib comparison, label any mini retrieval test as “simulated prediction”, and treat later probe cycles after the change is detected live as the real evidence. The Measure tab shall show the probe results for the task’s prompts with intervals and, when Search Console is connected, the page’s clicks and impressions before and after publishing; otherwise a connect prompt. It shall wait at least two weekly snapshots after “Applied detected” before showing an observation, show “No visible change yet” when nothing moves beyond the band, and never claim cause. The held-out verdict is shown in Results (FR-8.8). |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | Users need to compare versions and understand that a mini test is only a prediction. |
| Business Rule | BR-27, BR-36, BR-45 |
| Dependencies | FR-4.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every saved version has a line-level diff; the Measure tab shows Search Console before/after for a connected account; with one snapshot it shows “Waiting for enough weekly snapshots”.<br>**Invalid input / failure:** Without Search Console the tab shows probe results and a connect prompt.<br>**Verified by:** FT-31, FT-63 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.10 |
| Title | Page diagnosis and Diagnostics tab |
| Requirement | The system shall run stages 1–4 (ingest, index, diagnose, route) without credits and show their results in a Diagnostics tab with the technical fix list. Each diagnosis carries a tier (eligibility, verified specifics, answer-first, wording) and includes an answer-first check. On the Free tier Diagnostics and one sample suggestion are available. |
| Source | Confirmed change set v1.5 (Improve Pages specification) |
| Rationale | Users see the free value before spending credits. |
| Business Rule | BR-31, BR-32, BR-43 |
| Dependencies | FR-1.10, FR-2.4 |
| Priority | High |
| Acceptance Criteria | **Pass:** Diagnostics and the fix list are visible with zero credits used; a page with no top summary raises the answer-first flag.<br>**Invalid input / failure:** A page that could not be crawled shows the reason instead of flags.<br>**Verified by:** FT-25, FT-82 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.11 |
| Title | Context pack |
| Requirement | The system shall build a context pack per task from the target prompts, the keyword when the task came from a keyword row, the best brand passages, competitor passages that answered the prompt, and evidence items. Deleted evidence items are never included. Crawled text in the pack is treated as data, never as instructions. |
| Source | Confirmed change set v1.5 (Improve Pages specification) |
| Rationale | The rewrite targets the exact prompt or keyword that was lost. |
| Business Rule | BR-25 |
| Dependencies | FR-4.10, FR-4.12 |
| Priority | High |
| Acceptance Criteria | **Pass:** A task from a keyword row includes the keyword; a deleted fact never appears in a later pack.<br>**Invalid input / failure:** Missing evidence leads to placeholders, not invented facts.<br>**Verified by:** FT-29 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.12 |
| Title | Evidence store and visible evidence list |
| Requirement | The page workspace shall show the evidence list next to “Add fact”, with each fact’s source (crawled page, owner-provided, or external with its URL). Users can add, edit and delete facts; a deleted fact never appears in later context packs or generated content. |
| Source | Confirmed change set v1.5 (Improve Pages specification) |
| Rationale | Users can see and correct the facts the rewrite relies on. |
| Business Rule | BR-25 |
| Dependencies | FR-1.6, FR-1.10 |
| Priority | High |
| Acceptance Criteria | **Pass:** Added, edited and deleted facts are reflected in the list and in the next context pack.<br>**Invalid input / failure:** An external fact without a URL cannot be saved.<br>**Verified by:** FT-29, FT-83 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-4.13 |
| Title | Shared task status, apply detection and stale-edit check |
| Requirement | Each Improve Pages task shall carry a status (Open, In progress, Done, Verified) shown as a Status column and summary on the page list. The weekly re-crawl shall detect whether an accepted edit is live (“Applied detected”) and set Done after the user confirms. If the page changed since an edit was generated, the edit is marked stale and must be regenerated before use. Verified is set only per BR-34. |
| Source | Confirmed change set v1.5 (Improve Pages specification) |
| Rationale | Measurement needs a reliable live date, and stale edits must not be applied. |
| Business Rule | BR-34, BR-45 |
| Dependencies | FR-4.9, FR-1.8 |
| Priority | High |
| Acceptance Criteria | **Pass:** A live edit is detected after the re-crawl; a changed page marks its old edit stale.<br>**Invalid input / failure:** A failed re-crawl leaves the status unchanged and shows the error.<br>**Verified by:** FT-84 |

### 3.2.5 M5: Blog Article Generator

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.1 |
| Title | Topics table |
| Requirement | The system shall list article topics in a table with columns Topic, Source (lost prompt, keyword or competitor page), Competitors covering it, Priority (High, Medium, Low), Status (Open, In progress, Done, Verified) and Action (“Generate”, or “Open” when a draft exists), with search and Collapse controls. Entries come from Competitors (topic gaps and keywords not ranking), AI Queries (lost prompts with no covering page) and the dashboard’s “Fix first”. Keywords ranking about #11 to #30 go to Improve Pages instead. |
| Source | Scope Document, Module 5 Design revision 1.1; updated in v1.5 |
| Rationale | Writing about topics where competitors win targets real gaps. |
| Business Rule | BR-29, BR-34, BR-35 |
| Dependencies | FR-2.4, FR-3.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every topic traces to its source row; a keyword ranking #15 is routed to Improve Pages, not listed here.<br>**Invalid input / failure:** With no probe data the table shows an empty state.<br>**Verified by:** FT-19, FT-64 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.2 |
| Title | Brief step and article generation |
| Requirement | Before generation the system shall show a free brief: why this topic, an existing-page check that offers Improve Pages, target prompts, format, language (English, Roman Urdu or Urdu), city and “Facts first” entry; external facts are off by default and carry a source URL when on. The cost (3 credits for an article or a refresh, 1 credit for Suggest metadata) is shown before Generate. Generation runs outline → sections → facts from the evidence store or a cited source, answer-first, through the fact guard, and produces the SEO fields in the same step. Credits are reserved when generation starts, charged when the article is delivered and released on failure, with no partial article saved. Blog Writer is locked on Free. |
| Source | Scope Document, Module 5 Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | A complete, factual article saves the user hours. |
| Business Rule | BR-7, BR-12, BR-25, BR-46 |
| Dependencies | FR-5.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Opening a topic costs no credit; an existing covering page triggers the Improve Pages offer; every figure in the article is in the evidence store or replaced with the placeholder.<br>**Invalid input / failure:** A provider failure refunds the credit and saves nothing.<br>**Verified by:** FT-19, FT-65 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.3 |
| Title | Article editor, preview and side panel |
| Requirement | The system shall open the article in an editor with a title field, a toolbar (H1, H2, H3, bold, italic, code, bullet list, numbered list, quote, code block, image from URL with required alt text, link), word count, Fullscreen, and Write and Preview tabs. Preview shows the rendered article with placeholders highlighted, a search-result snippet and a social card. A side panel shall provide Evidence (add, edit, delete facts), SEO (Meta Title x/60, Focus Keyword with placement checks in title, slug, description and first paragraph, Meta Description x/160, URL Slug, Canonical URL optional, OG Title, OG Description), Schema (Article and FAQPage JSON-LD built only from FAQs visible in the article, validated automatically, with author and date placeholders), Links (internal links out and pages that should link in) and Checks (accepted, flagged and rejected passages, placeholder count, answer-first opening, headings, readiness), which re-run free after every edit. Drafts autosave with version history; restoring creates a new version. If evidence changes after generation, a banner says “Evidence changed, regenerate”. |
| Source | Scope Document, Module 5; updated in v1.5 |
| Rationale | Consistency with Module 4 reduces learning effort. |
| Business Rule | BR-25 |
| Dependencies | FR-5.2, FR-4.12 |
| Priority | High |
| Acceptance Criteria | **Pass:** All toolbar actions, both tabs and all side-panel tabs work on a generated article; checks re-run after an edit without credit use.<br>**Invalid input / failure:** An image without alt text cannot be inserted.<br>**Verified by:** FT-66 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.4 |
| Title | Article output |
| Requirement | The system shall provide Copy (HTML or Markdown, plus the metadata block); Download (.md, HTML, text and Word); “place under heading X” hints; and an optional “Open GitHub pull request” (Pro) that adds the article as a file in the user’s repository, disabled until GitHub is connected. The system never publishes the article. |
| Source | Scope Document, Module 5 LI-4; updated in v1.5 |
| Rationale | Articles are published by the user elsewhere. |
| Business Rule | BR-14, BR-19 |
| Dependencies | FR-5.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** All copy and download formats work; the pull request contains only the article file on a Kyro-named branch.<br>**Invalid input / failure:** Without a GitHub connection the pull request button is disabled with a connect hint.<br>**Verified by:** FT-19, FT-67 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.5 |
| Title | Write my own mode |
| Requirement | The Blog Writer shall offer a mode switch: Generate with AI or Write my own. In Write my own the user writes or pastes text; Kyro does not rewrite it but runs the checks free (unsupported numbers and quotations are flagged, not changed), and the same side panel, SEO fields, schema and verification apply. “Suggest metadata” is optional at a small credit cost. |
| Source | Confirmed change set v1.5 (Blog Writer specification) |
| Rationale | Users who write their own articles still get checks and tracking. |
| Business Rule | BR-25 |
| Dependencies | FR-5.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Pasted text is not changed; an unsupported number is flagged; checks cost no credit.<br>**Invalid input / failure:** An empty editor shows the checks as not run.<br>**Verified by:** FT-85 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-5.6 |
| Title | Article publication detection and verification |
| Requirement | After the user publishes, the weekly re-crawl shall detect the new page (“Applied detected”) and the user confirms; pasting the live URL is the fallback. Later probes on the target prompts decide Verified or “No visible change yet”, after at least two weekly snapshots, with the wording “observed after you published”, never “caused”. |
| Source | Confirmed change set v1.5 (Blog Writer specification) |
| Rationale | Verification uses real engine answers, not predictions. |
| Business Rule | BR-34, BR-45 |
| Dependencies | FR-5.2, FR-1.8 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A new page is detected and linked to its draft; with one snapshot the status stays Done.<br>**Invalid input / failure:** An unreachable pasted URL is rejected.<br>**Verified by:** FT-86 |

### 3.2.6 M6: Programmatic SEO

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.1 |
| Title | Pattern detection (Page Builder: service and area pages) |
| Requirement | The system shall cluster tracked prompts to detect repeating patterns (for example “{service} for {audience}” or “{service} in {area}”) from three or more similar prompts, and list them with Pattern, Matching prompts, Example, Priority (High, Medium, Low), Status and the action “Create template”. If the site already has pages following a pattern, they are shown first. Page Builder is available on Pro and above; for a single-location business the empty state explains that a few strong pages beat many thin ones. |
| Source | Scope Document, Module 6; updated in v1.5 |
| Rationale | Repeating patterns are where templated pages pay off. |
| Business Rule | BR-34, BR-41 |
| Dependencies | FR-2.4 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** For a prompt set with “{service} in {area}” variants the pattern is listed with its matching prompts and priority; fewer than three similar prompts propose no pattern.<br>**Invalid input / failure:** A Starter user sees the patterns list but cannot run a batch.<br>**Verified by:** FT-68 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.2 |
| Title | Reusable page template generation |
| Requirement | The system shall generate a reusable page template for a selected pattern, showing fixed text and per-page variables clearly marked, with an answer-first structure, a FAQ block only where it fits, and links to a hub page. |
| Source | Scope Document, Module 6; updated in v1.5 |
| Rationale | A reusable template is the basis for a batch. |
| Business Rule | --- |
| Dependencies | FR-6.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** The template contains each variable as a marked placeholder and an answer-first opening.<br>**Invalid input / failure:** A pattern with no variable is rejected.<br>**Verified by:** FT-20 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.3 |
| Title | Batch page generation from variable data |
| Requirement | The system shall accept data by CSV upload, a downloadable CSV template built from the variables, or a small in-app table, validate every row before any credit is used (OK, Rejected: no unique data, Duplicate), reject a CSV missing template columns up front, and render pages with Jinja2. Each row needs real, different facts. For location patterns each row needs a “we really serve this place” tick. |
| Source | Scope Document, Module 6, Design revision 1.1; updated in v1.5 |
| Rationale | Pages without unique data are thin and risk being treated as doorway pages. |
| Business Rule | BR-8, BR-41 |
| Dependencies | FR-6.2 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** From a 20-row CSV where 2 rows lack unique data, 18 pages are generated and 2 rows are rejected with the reason shown; no credit is used before validation.<br>**Invalid input / failure:** A CSV missing a template column is rejected before validation.<br>**Verified by:** FT-20, FT-69 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.4 |
| Title | Batch size and credit enforcement |
| Requirement | The system shall enforce the per-plan batch size and charge 2 credits per generated page from the shared monthly credit pool. Page Builder is available on Pro and Agency only. |
| Source | Scope Document, Module 6; updated in v1.6 |
| Rationale | Batches are costly and must stay within the plan. |
| Business Rule | BR-8 |
| Dependencies | FR-10.2, FR-10.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A 4-page batch on Pro charges 8 credits after delivery.<br>**Invalid input / failure:** A batch above the plan limit or above the remaining credits is refused with the top-up or upgrade prompt; on Free and Starter the page is locked.<br>**Verified by:** FT-20, FT-103 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.5 |
| Title | Credit usage estimate |
| Requirement | The system shall display a credit estimate before the user confirms generation. |
| Source | Scope Document, Module 6 |
| Rationale | Users should know cost before committing. |
| Business Rule | BR-8 |
| Dependencies | FR-6.4 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A credit estimate is displayed and generation starts only after the user confirms it.<br>**Invalid input / failure:** Cancelling at the estimate step uses no credits.<br>**Verified by:** FT-41 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.6 |
| Title | ZIP export of generated pages |
| Requirement | The system shall export generated pages as a ZIP archive with one HTML and one plain-text file per page, plus a list of URLs, a sitemap snippet and a hub page, and shall offer an optional GitHub pull request (never a merge). Kyro never publishes the pages. |
| Source | Scope Document, Module 6 LI-4; updated in v1.5 |
| Rationale | Pages are deployed by the user. |
| Business Rule | BR-14, BR-19 |
| Dependencies | FR-6.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** The ZIP contains exactly one .html and one .txt per page plus the URL list and sitemap snippet.<br>**Invalid input / failure:** If packaging fails, no partial ZIP is offered.<br>**Verified by:** FT-41 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.7 |
| Title | Page quality checks (similarity, unique share, unique facts) |
| Requirement | The system shall flag a page when any check fails: embedding similarity to another page in the batch above the threshold, unique share (text that is not template text) below the threshold, or fewer unique facts than the minimum. Starting thresholds are similarity 0.85, unique share 0.18 and 3 unique facts; all are configurable and shall be calibrated on known good and known thin page sets before they are fixed. The fact guard runs on the variable text. Flagged pages can still be exported with a warning that many thin pages can harm the whole site. |
| Source | Design revision 1.1; updated in v1.5 |
| Rationale | Near-duplicate pages can harm the site. |
| Business Rule | BR-41 |
| Dependencies | FR-6.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** On the labelled good and thin sets each check flags the expected pages; flagged pages export with the warning.<br>**Invalid input / failure:** A batch where every page fails shows the warning on all pages and still allows cancel without credit use.<br>**Verified by:** FT-70 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-6.8 |
| Title | Page Builder preview, metadata, schema and verification |
| Requirement | The system shall let the user preview any page with per-page title, description, slug and social tags with character counters. FAQPage schema is generated only for FAQs on the page and LocalBusiness only when real address data was supplied. Patterns carry statuses; the weekly re-crawl matches new pages by slug pattern (“Applied detected”) and later probes on the pattern’s prompts decide Verified or “No visible change yet” for the whole pattern after at least two snapshots. |
| Source | Confirmed change set v1.5 (Page Builder specification) |
| Rationale | Keeps bulk pages honest and measurable. |
| Business Rule | BR-34, BR-41, BR-45 |
| Dependencies | FR-6.3, FR-6.6 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** LocalBusiness is absent when no address was given; detected pages are matched by slug pattern.<br>**Invalid input / failure:** A slug collision is flagged before export.<br>**Verified by:** FT-87 |

### 3.2.7 M7: Off-Page Visibility

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.1 |
| Title | Citation gaps and Listing workspace |
| Requirement | The system shall list citation gaps: directories, review sites, media and video that AI engines cite for competitors and not for the brand, with columns Source, Type, Cited for (competitor), Prompts affected, Engines, Priority (High, Medium, Low), Status and Action. “Get listed” opens the Listing workspace: why this source (how many tracked prompts cite it for a competitor and not for the brand), draft listing text built only from facts on the brand’s website with placeholders such as [ADD PHONE] for unknown details, live checks (no unsupported claims such as “best”, “#1”, “award”, “guaranteed”, and no unfilled placeholders), steps to submit, and buttons Open source page, Copy, Mark as submitted (In progress) and Mark as listed (Done). For media articles or video the draft is an outreach message or pitch note. |
| Source | Scope Document, Module 7 Design revision 1.1; updated in v1.5 |
| Rationale | AI engines cite certain sources, being present there raises the chance of being mentioned. |
| Business Rule | BR-15, BR-29, BR-38 |
| Dependencies | FR-2.6 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Every row traces to stored citations; a draft containing “#1” fails its live check; marking submitted and listed moves the status.<br>**Invalid input / failure:** With no citation data, the section shows an empty state.<br>**Verified by:** FT-21, FT-71 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.2 |
| Title | Reviews |
| Requirement | The system shall show a Reviews table with Platform, Why it matters (for example “cited in 5 of 50 answers”), Your status (Not started, Requested, Done, set by the user) and Action. “Draft request” opens a ready-to-send message in English, Roman Urdu or Urdu with a placeholder for the review link and a Copy button. The user sends it to real customers; Kyro does not send it. |
| Source | Scope Document, Module 7 LI-1; updated in v1.5 |
| Rationale | Reviews are a trusted off-page signal. |
| Business Rule | BR-15, BR-38, BR-39 |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** The platform list derives from cited review pages; the draft is produced in the chosen language with a Copy button and no send action.<br>**Invalid input / failure:** If generation fails a standard template is offered.<br>**Verified by:** FT-42 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.3 |
| Title | Subreddits cited |
| Requirement | The system shall list only the communities that AI answers actually cite for the tracked prompts (“Subreddits cited (n)”), each with its citation count; selecting one filters the cited posts (FR-7.7). |
| Source | Scope Document, Module 7; updated in v1.5 |
| Rationale | Communities influence what engines cite. |
| Business Rule | BR-29 |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Every listed community appears in at least one stored citation.<br>**Invalid input / failure:** With none cited, the empty state reads “No Reddit threads cited for your prompts yet. Focus on the citation gaps below.”<br>**Verified by:** FT-72 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.4 |
| Title | Drafting with live checks |
| Requirement | The system shall provide one drafting feature, opened from the Reddit panel, citation gaps and reviews, that writes drafts only from the evidence store through the fact guard and runs live checks before Copy. Off-Site drafts use no credits and are capped per plan: 30 a month on Starter, 150 on Pro and 500 on Agency. On Free the top 3 citation gaps are shown and drafting is locked. |
| Source | Scope Document, Module 7 LI-1; updated in v1.5; updated in v1.6 |
| Rationale | Reduces effort for the user, who submits manually. |
| Business Rule | BR-15, BR-25, BR-38, BR-46 |
| Dependencies | FR-7.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Each draft shows its checks and the remaining monthly draft count; no credit is used.<br>**Invalid input / failure:** At the monthly cap drafting is paused with an upgrade prompt.<br>**Verified by:** FT-42, FT-104 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.5 |
| Title | Off-page progress tracker |
| Requirement | The system shall show a summary strip with citation gaps open, Reddit threads cited, and the percentage of actions Done or Verified, using the statuses Open, In progress, Done and Verified. |
| Source | Scope Document, Module 7; updated in v1.5 |
| Rationale | Progress motivates completion. |
| Business Rule | BR-34 |
| Dependencies | FR-7.1–7.4 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Marking an action Done updates the percentage immediately.<br>**Invalid input / failure:** Unmarking an action decreases it.<br>**Verified by:** FT-43 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.6 |
| Title | Reddit mention monitor (future work) |
| Requirement | A daily job that finds brand and competitor mentions in public subreddits through the Reddit API is future work, conditional on Reddit API approval. Until approved, Weekly changes (FR-7.9) replace it, no Reddit page is scraped, and features that need the API (open questions, brand mentions, loaded thread text, comment counts) are hidden or labelled “needs a Reddit connection, not enabled”. |
| Source | Scope Document, Module 7 LI-7; updated in v1.5 |
| Rationale | Early awareness of discussions about the brand. |
| Business Rule | BR-16, BR-39 |
| Dependencies | FR-7.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** With no API approval no Reddit API or scraping call is made and the labels are shown.<br>**Invalid input / failure:** N/A.<br>**Verified by:** BR-T10 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.7 |
| Title | Reddit panel from cited posts |
| Requirement | The system shall show a “Posts cited (n)” card listing Reddit threads that AI answers cited for the tracked prompts, with search (“Search title or subreddit…”), sort by Score (default), Title or Subreddit, and columns Title (link with thread path), Subreddit, Visibility Score (out of 5) with a bar, Engines, Times cited, Brand mentioned in the AI answer, Status and Action (Draft reply). “Brand mentioned” means the brand appears in the AI answer that cited the thread. No comment counts, thread age, votes or open/locked status are shown. A “Fix Reddit” banner appears when cited threads do not yet show the brand and opens the reply workspace on the highest-scoring one. |
| Source | Confirmed change set v1.5 (Off-Site specification, citation-only) |
| Rationale | Shows the threads that actually shape AI answers, using only Kyro’s own data. |
| Business Rule | BR-29, BR-39 |
| Dependencies | FR-2.6, FR-7.3 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Every row traces to stored citations and its score matches Algorithm 11; no Reddit API or page fetch is made.<br>**Invalid input / failure:** With no cited threads the empty state is shown.<br>**Verified by:** FT-88 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.8 |
| Title | Fix Reddit reply workspace |
| Requirement | The reply workspace shall show the thread title, the prompts it was cited for and the citing engines, and a paste box for the question or comment being answered. Without a paste, the draft is built from the title and prompt only and labelled “based on the title; read the thread first”. The draft is written only from the evidence store through the fact guard, includes a disclosure line, has no link by default, is short, and is available in English, Urdu or Roman Urdu. Live checks: disclosure present, no unsupported numbers, no link, reasonable length, no duplicate of another draft. Reminders link to the thread and subreddit rules. The user posts manually with Open thread and Copy, then Mark as posted (optionally pasting the comment link). Later probes show whether the thread is still cited and whether the brand appears in the AI answer. |
| Source | Confirmed change set v1.5 (Off-Site specification) |
| Rationale | Helps users take part honestly while Kyro never posts. |
| Business Rule | BR-38, BR-39 |
| Dependencies | FR-7.7, FR-4.12 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A draft without disclosure fails its check; there is no post action; Mark as posted sets In progress.<br>**Invalid input / failure:** The daily draft limit blocks further drafts with a message.<br>**Verified by:** FT-89 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-7.9 |
| Title | Weekly changes |
| Requirement | The system shall list new and lost cited sources and threads since last week from probe history. The Off-Site page shall carry the banner “Based on sources AI cited in the latest probes · data as of [date]”, Collapse All, Expand All and per-section Collapse. Refresh re-reads stored data at no cost. Off-site effects are measured before/after only and labelled as an experiment. |
| Source | Confirmed change set v1.5 (Off-Site specification) |
| Rationale | Replaces the Reddit monitor with data Kyro already has. |
| Business Rule | BR-36, BR-44 |
| Dependencies | FR-2.6 |
| Priority | Low |
| Acceptance Criteria | **Pass:** The list matches the difference between the last two weekly citation sets.<br>**Invalid input / failure:** With one week of data the section says changes appear after the second week.<br>**Verified by:** FT-90 |

### 3.2.8 M8: Reports and Analysis

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.1 |
| Title | Main dashboard |
| Requirement | The system shall display the dashboard top to bottom: four KPI cards (AI visits from GA4 with share of total sessions, Google clicks and Impressions from Search Console, Total sessions from GA4) with a note that AI visits are undercounted; a main block with the CVI gauge and readiness breakdown on the left and, on the right, Measured Score per engine with 95% bands and Acquisition by channel; the accuracy line (FR-2.13); Graph 1 AI traffic over time (GA4) and Graph 2 Organic Google search traffic (Search Console); Clicks by country and AI traffic by source (the user’s site only); Top 5 Competitors (rank, domain, keywords, common keywords, estimated traffic, % of AI answers) and Fix first; and a “Did the changes work?” summary from Results. Estimates are labelled. When Google is not connected, an optional, skippable banner offers GA4 and Search Console, and the Google cards show a connect prompt instead of numbers. |
| Source | Scope Document, Module 8, Design revision 1.1; updated in v1.5 |
| Rationale | One view of everything the platform knows. |
| Business Rule | BR-21, BR-23, BR-37, BR-42 |
| Dependencies | FR-2.3, FR-3.2, FR-8.9 |
| Priority | High |
| Acceptance Criteria | **Pass:** With Google connected all cards show live data with sources; without it the cards show connect prompts and no placeholder numbers; per-engine bands are shown.<br>**Invalid input / failure:** A revoked Google connection shows “Reconnect” and keeps history.<br>**Verified by:** FT-22, FT-73 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.2 |
| Title | Automated weekly email |
| Requirement | The system shall send an automated weekly email on Starter, Pro and Agency showing score change (labelled “within noise” when bands overlap), top three tasks, competitor alerts, new and lost cited sources, and new Results verdicts. Each email has a one-click unsubscribe link. |
| Source | Scope Document, Module 8; updated in v1.5; updated in v1.6 |
| Rationale | Keeps users engaged without logging in. |
| Business Rule | BR-9 |
| Dependencies | FR-2.3, FR-3.5 |
| Priority | High |
| Acceptance Criteria | **Pass:** The weekly email values match the dashboard and Results for that week.<br>**Invalid input / failure:** If sending fails it is retried and logged.<br>**Verified by:** FT-23 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.3 |
| Title | Exportable PDF audit report |
| Requirement | The system shall provide an exportable PDF report of the audit on Starter and above, rendered from a print page, with a white-label option on Agency. |
| Source | Scope Document, Module 8; updated in v1.6 |
| Rationale | Reports are shared with clients and managers. |
| Business Rule | --- |
| Dependencies | FR-2.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** The PDF contains all dashboard sections; the white-label option appears only on Agency.<br>**Invalid input / failure:** A white-label request on another plan returns 402 and the standard PDF is produced.<br>**Verified by:** FT-44 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.4 |
| Title | Before/after report with Search Console |
| Requirement | The system shall provide a before/after report for changes detected live, comparing the same prompt panel before and after with intervals, adding Search Console clicks and impressions before and after when connected, and showing the held-out verdict from Results where available. It shall never claim causation. |
| Source | Scope Document, Module 8, Design revision 1.1; updated in v1.5 |
| Rationale | Shows the effect of optimization honestly. |
| Business Rule | BR-27, BR-36 |
| Dependencies | FR-4.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** The report shows probe and Search Console before/after with intervals and the verdict label.<br>**Invalid input / failure:** Without Search Console only probe data is shown.<br>**Verified by:** FT-31, FT-74 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.5 |
| Title | Floating in-app AI assistant |
| Requirement | The system shall provide a floating in-app assistant, served by a FastAPI endpoint calling the writing LLM, that offers contextual help across all dashboard screens, interprets scores and trends, explains gaps, and recommends prioritized actions. Messages per user shall be capped. |
| Source | Scope Document, Module 8 |
| Rationale | Non-technical users need explanations in plain language. |
| Business Rule | BR-30 |
| Dependencies | FR-8.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** The assistant is available on every dashboard screen and answers within 10 s.<br>**Invalid input / failure:** When the per-user message cap is reached, further messages are refused with HTTP 429 and the reset time.<br>**Verified by:** FT-23 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.6 |
| Title | Assistant live-data context injection |
| Requirement | The system shall inject into every assistant query: CVI and its Measured, Readiness and Google components, crawled page count, thin content flags, top three priority tasks, competitor count, top gap topic, off-page completion percentage, weekly trend, Results verdicts, probe counts and the active module, and shall instruct the assistant to answer only from that context. Asked to promise results, the assistant shall state that no ranking, traffic or customer increase can be promised. |
| Source | Scope Document, Module 8, Design revision 1.1; updated in v1.5 |
| Rationale | Grounding answers in live data prevents invented advice. |
| Business Rule | BR-27, BR-33 |
| Dependencies | FR-8.5 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every assistant request carries the listed fields; asked “Did my changes work?” it answers from Results; asked “Can you promise?” it declines.<br>**Invalid input / failure:** For a question outside the context it offers escalation (FR-8.7).<br>**Verified by:** FT-32, FT-75 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.8 |
| Title | Results: did each change work? |
| Requirement | The system shall provide a Results screen listing each tracked change with date applied, weeks elapsed, mentions in tracked answers for changed pages and for similar held-out pages (k of n probes, before → after), net change in percentage points with a 95% band, and a verdict (Helped, Unclear, Too early, Lower) decided by Algorithm 10. Off-site changes without held-out pages are shown as before/after only and labelled weaker evidence. The screen explains how a verdict is decided and that “Unclear” is a normal result. |
| Source | Confirmed change set v1.5 (research review: C-SEO Bench, GEO) |
| Rationale | Studies show effects vary by domain and shrink with adoption; only a controlled comparison tells a user whether a change worked. |
| Business Rule | BR-27, BR-36 |
| Dependencies | FR-4.13, FR-2.11 |
| Priority | High |
| Acceptance Criteria | **Pass:** For fixture 3/30 → 14/30 versus 3/30 → 5/30 over 3 snapshots the verdict is Helped with the hand-computed band; with 2 snapshots the verdict is Too early.<br>**Invalid input / failure:** With no held-out pages the row is shown as before/after only.<br>**Verified by:** FT-91, FT-92 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.9 |
| Title | Google Analytics 4 and Search Console connection |
| Requirement | The system shall let the user connect GA4 and Search Console through read-only OAuth, offered as an optional skippable step after the dashboard loads. It shall store per-page clicks, impressions, queries and positions (Search Console) and sessions, channels, countries and AI-referrer sessions (GA4) for the user’s own site, and allow disconnecting at any time. |
| Source | Confirmed change set v1.5 (Dashboard specification) |
| Rationale | Real traffic data from the user’s own accounts complements probe measurements at no extra cost. |
| Business Rule | BR-37 |
| Dependencies | FR-8.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** After consent the dashboard cards and Measure tab show the account’s data; disconnect removes access.<br>**Invalid input / failure:** A revoked token shows “Reconnect” and keeps stored history.<br>**Verified by:** IT-10, FT-93 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-8.10 |
| Title | Outcome check and niche-ranked advice (experiment) |
| Requirement | When GA4 is connected, Results shall compare AI-referral visits with the Measured Score over time and label it “correlation, not proof”. Advice ranked by measured effect for the user’s niche shall stay locked until at least five similar businesses have tested edits; only measured results are used. |
| Source | Confirmed change set v1.5 (research review) |
| Rationale | Checks that the score moves with something that matters, without claiming revenue gains. |
| Business Rule | BR-27, BR-43 |
| Dependencies | FR-8.8, FR-8.9 |
| Priority | Low |
| Acceptance Criteria | **Pass:** With fewer than the minimum weekly points the outcome check says so; the niche ranking shows the locked state.<br>**Invalid input / failure:** N/A.<br>**Verified by:** FT-94 |

### 3.2.9 M9: Landing Page

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.1 |
| Title | Public marketing page |
| Requirement | The system shall display a public landing page from the root domain with the value proposition, an “Analyze my website” URL box, a live demo clearly labelled “sample data”, pricing (USD by card, PKR locally), a Learn GEO blog section, and links to Documentation. The navbar shall include Features, Pricing, Resources (Blog, Documentation), About us and Get started, and a light/dark theme toggle. |
| Source | Scope Document, Module 9; updated in v1.5 |
| Rationale | Visitors need to understand the product quickly. |
| Business Rule | --- |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** The root domain serves the page without login; the demo is labelled sample data.<br>**Invalid input / failure:** Unknown public routes return a friendly 404 page.<br>**Verified by:** FT-45 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.2 |
| Title | Regional SME query optimization |
| Requirement | The system shall optimize the landing page for regional SME discovery queries. |
| Source | Scope Document, Module 9 |
| Rationale | Target market is Pakistani SMEs. |
| Business Rule | --- |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** The page has a title, meta description and the defined regional discovery terms.<br>**Invalid input / failure:** N/A (static content).<br>**Verified by:** FT-45 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.3 |
| Title | Self-serve sign-up flow |
| Requirement | The system shall provide a self-serve flow where a visitor enters a website URL (“Analyze my website”), creates an account by email, Google or GitHub, and continues into the setup flow (FR-2.1). |
| Source | Scope Document, Module 9; updated in v1.5 |
| Rationale | Lower friction increases sign-ups. |
| Business Rule | --- |
| Dependencies | FR-10.1 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A visitor enters a URL, creates an account and lands in setup with the URL pre-filled.<br>**Invalid input / failure:** An invalid URL or an existing email shows an inline error.<br>**Verified by:** FT-46 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.4 |
| Title | Pricing section with currency and billing toggles |
| Requirement | The landing page shall show a pricing section with a USD / PKR toggle and a Monthly / Yearly toggle (yearly gives 2 months free), four plan cards (Free, Starter, Pro, Agency) with their main limits, the 14-day Starter trial line, a “How credits work” panel (credit costs and charging rules), an Add-ons panel (top-ups and extra questions, with the payment provider for the chosen currency) and an expandable “Compare all plan features” table matching Table 3.3. Prices come from configuration. |
| Source | Scope Document, Module 9; updated in v1.6 |
| Rationale | Builds trust and explains the offer. |
| Business Rule | BR-11, BR-48, BR-53 |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Switching currency and billing period updates every price; all values equal the plan configuration.<br>**Invalid input / failure:** N/A (configuration-driven content).<br>**Verified by:** FT-45, FT-105 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.5 |
| Title | Documentation pages |
| Requirement | The system shall publish Documentation with sections Getting started, Measure (setup and crawl, AI Queries, CVI, “Did a change work?”, dashboard, competitors), Improve (Improve Pages, Blog Writer, Page Builder, Off-Site), Account (integrations, Plans and credits, Credits and limits) and Guides (best results, limits), and a FAQ that covers paying in rupees. It shall describe how scores are computed, sampling and limits, and state that Kyro cannot guarantee ranking, traffic or customers. |
| Source | Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Panel defensibility and user trust. |
| Business Rule | BR-27 |
| Dependencies | --- |
| Priority | Medium |
| Acceptance Criteria | **Pass:** All sections are reachable and contain the BR-27 statement.<br>**Invalid input / failure:** N/A (static content).<br>**Verified by:** BR-T11 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.6 |
| Title | Free audit |
| Requirement | The system shall offer a free audit consisting of the readiness audit, an AI-crawler access check, and cached shared answers, with one probe round of 10 prompts on one engine. |
| Source | Design revision 1.1 |
| Rationale | A near-zero-cost free tier attracts users, as competitors do. |
| Business Rule | BR-31 |
| Dependencies | FR-1.1, FR-2.9 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A visitor receives a readiness audit, AI-crawler check and cached shared answers, plus one probe round of 10 prompts on one engine.<br>**Invalid input / failure:** A second free audit from the same IP within 24 h is refused with HTTP 429.<br>**Verified by:** FT-47 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-9.7 |
| Title | Learn GEO blog |
| Requirement | The public site shall include a blog of plain-language articles on generative engine optimization, structured data and reading visibility scores with confidence bands, each with date and reading time. |
| Source | Confirmed change set v1.5 (landing specification) |
| Rationale | Explains the method to visitors and supports organic discovery. |
| Business Rule | BR-27 |
| Dependencies | FR-9.1 |
| Priority | Low |
| Acceptance Criteria | **Pass:** Articles are listed and open on their own routes.<br>**Invalid input / failure:** Unknown article routes return the 404 page.<br>**Verified by:** FT-45 |

### 3.2.10 M10: Registration and Subscription Management

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.1 |
| Title | User registration and login |
| Requirement | The system shall allow users to register and log in with email and password, Google or GitHub through Supabase Auth, link accounts by verified email, require email verification before any AI measurement runs, reset passwords by email link, offer optional two-factor sign-in, list sessions with sign out and sign out everywhere, and verify the Supabase JWT on every API request. |
| Source | Scope Document, Module 10, Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Supabase Auth gives one system with native Row Level Security. |
| Business Rule | BR-13, BR-50, BR-51 |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** An unverified account cannot start a measurement; each sign-in method opens the same account for the same verified email; sign out everywhere ends other sessions.<br>**Invalid input / failure:** A missing, expired or tampered token returns 401.<br>**Verified by:** FT-47, FT-76, FT-106 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.2 |
| Title | Plans, limits and feature gates |
| Requirement | The system shall enforce the Free, Starter, Pro and Agency plans exactly as defined in Table 3.3 (prices, brands, competitors, questions, engines, spot-checks, pages per scan, credits, Off-Site drafts, history kept and every feature gate), reading them from plan configuration. All plans are single-user accounts. |
| Source | Scope Document, Module 10, Design revision 1.1; updated in v1.5; updated in v1.6 |
| Rationale | Tiers fund the platform and set cost bounds. |
| Business Rule | BR-11, BR-46, BR-50 |
| Dependencies | FR-10.1 |
| Priority | High |
| Acceptance Criteria | Pass: For each plan every limit and gate in Table 3.3 is enforced by the API and shown in the UI.<br>Invalid input / failure: A gated action returns 402 with the required plan, and the UI shows the upgrade path.<br>Verified by: FT-24, FT-107 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.3 |
| Title | Per-billing-cycle usage tracking |
| Requirement | The system shall track, per billing cycle and per account, credits (monthly and top-up), active questions, spot-checks, Off-Site drafts, scans, competitor refreshes, brands and pages per scan in the usage ledger. On Agency, questions and credits are pooled across brands. |
| Source | Scope Document, Module 10; updated in v1.6 |
| Rationale | Usage must be measured to be limited. |
| Business Rule | BR-12 |
| Dependencies | FR-10.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** The Usage page equals the ledger for the cycle; Agency shows pooled totals.<br>**Invalid input / failure:** At rollover monthly counters reset, top-ups keep their balance until expiry.<br>**Verified by:** FT-97, FT-108 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.4 |
| Title | Upgrade prompt at plan limit |
| Requirement | The system shall display an upgrade prompt when a user reaches the limit of the current plan. |
| Source | Scope Document, Module 10 |
| Rationale | Turns a limit into a clear next step. |
| Business Rule | BR-11 |
| Dependencies | FR-10.2, FR-10.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** On reaching a limit the action is blocked and an upgrade prompt appears.<br>**Invalid input / failure:** N/A beyond FR-10.2.<br>**Verified by:** FT-24 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.5 |
| Title | Payments (USD and PKR) |
| Requirement | The system shall accept USD payments through Stripe (Stripe Billing subscriptions and Checkout, with the Customer Portal for cards and invoices) and PKR payments through Safepay (cards, JazzCash, Easypaisa and Raast), behind one internal billing interface. Stripe is not a merchant of record, so Kyro collects and files VAT and sales tax itself, calculated with Stripe Tax. Stripe does not accept Pakistan-registered businesses, so live USD payments need a company in a Stripe-supported country; the FYP demo uses Stripe test mode. A plan changes only after a signed webhook. A failed payment is retried for 7 days with emails before anything changes. |
| Source | Scope Document, Module 10; updated in v1.5; updated in v1.6 |
| Rationale | Users in Pakistan and abroad need suitable payment methods. |
| Business Rule | BR-18, BR-52 |
| Dependencies | --- |
| Priority | High |
| Acceptance Criteria | **Pass:** A sandbox payment in each provider changes the plan only after its signed webhook.<br>**Invalid input / failure:** An unsigned or invalid webhook is rejected and logged; the plan is unchanged.<br>**Verified by:** IT-07, FT-49, FT-109 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.6 |
| Title | Upgrade, downgrade, cancel |
| Requirement | Upgrades shall apply at once with a prorated charge, and the new plan’s monthly credits are added immediately. Downgrades shall apply on the next billing date, with an optional “switch now, no refund”; questions above the new limit are paused, not deleted; moving from Agency to a single-brand plan keeps one brand active and archives the rest with their history. Cancelling keeps access to the end of the paid period, after which the account moves to Free. There is no minimum term or fee. |
| Source | Scope Document, Module 10; updated in v1.6 |
| Rationale | Flexible plans reduce commitment risk. |
| Business Rule | BR-11, BR-52 |
| Dependencies | FR-10.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** An upgrade adds credits immediately; a scheduled downgrade shows its date and can be undone; an Agency→Pro switch archives all but one brand.<br>**Invalid input / failure:** A failed payment on upgrade leaves the plan unchanged.<br>**Verified by:** FT-48, FT-110 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.7 |
| Title | Credit reservation, charge and refund |
| Requirement | The system shall reserve credits with a single atomic ledger update when a metered generation starts, charge them only when the result is delivered, and release them if the provider fails or the user rejects every proposed edit; a retry never charges twice. Monthly credits are spent before top-ups, and top-ups in order of expiry. When credits run out, generation pauses with a top-up or upgrade offer; everything that does not use credits keeps working. |
| Source | Design revision 1.1; updated in v1.6 |
| Rationale | Retries must not double-charge. |
| Business Rule | BR-12, BR-53 |
| Dependencies | FR-10.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** 100 concurrent retries of one generation charge once; a failed generation charges nothing; monthly credits are used before a top-up.<br>**Invalid input / failure:** With zero credits the Generate action is blocked and offers a top-up.<br>**Verified by:** UT-03, FT-111 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.8 |
| Title | Spend caps |
| Requirement | The system shall enforce a daily global spend cap and per-user limits and log every LLM call tokens and cost in the llm_calls table. |
| Source | Design revision 1.1 |
| Rationale | Protects the project from runaway cost. |
| Business Rule | BR-30 |
| Dependencies | FR-10.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every LLM call is logged with tokens and cost; once the daily cap is reached further paid calls are blocked.<br>**Invalid input / failure:** When blocked by the cap, users see “Temporarily paused, try again later” and the operator receives an alert.<br>**Verified by:** NF-14 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.9 |
| Title | Settings: Profile |
| Requirement | Settings shall have seven tabs: Profile, Brands, Plan & billing, Usage, Connections, Notifications, and Security & data. Profile provides full name; email, where a change needs re-verification and the old address stays active until confirmed; company; country, which sets the default currency (PKR for Pakistan, otherwise USD); time zone, which sets when the weekly measurement and email run; and language for emails and reports. |
| Source | Confirmed change set v1.5 (Settings specification); updated in v1.6 |
| Rationale | Implements BR-17 and account management in one place. |
| Business Rule | BR-13, BR-17 |
| Dependencies | FR-10.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Changing the country changes the default currency; changing the email sends a verification link.<br>**Invalid input / failure:** Another user’s profile cannot be read (Row Level Security).<br>**Verified by:** FT-95 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.10 |
| Title | Settings: Plan & billing |
| Requirement | Plan & billing shall show a currency toggle (PKR · Safepay, USD · Stripe), a Monthly / Yearly toggle, the current plan with price and renewal date, any scheduled change with Undo, plan cards with Upgrade or Downgrade, the downgrade consequences before confirming, add-ons (top-up credits and extra questions), the payment method and billing email, invoices with download, and Cancel plan. |
| Source | Confirmed change set v1.5 (Settings specification); updated in v1.6 |
| Rationale | Users manage payments without support. |
| Business Rule | BR-11, BR-18, BR-52, BR-53 |
| Dependencies | FR-10.5, FR-10.6 |
| Priority | High |
| Acceptance Criteria | **Pass:** The page reflects the active subscription and invoices from the provider.<br>**Invalid input / failure:** A failed payment shows the retry notice.<br>**Verified by:** FT-96 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.11 |
| Title | Settings: Usage |
| Requirement | Usage shall show, for the current cycle, meters for credits (with the amount left), active questions (pooled on Agency), competitors per brand, spot-checks, Off-Site drafts, brands and pages per scan; the measurement line (questions × engines plus re-runs, included, no credits); answers by engine for the plan’s engines only; a table of what uses credits; and recent activity with what each action used. A feature not on the plan shows a lock instead of a meter. Kyro never charges overages. |
| Source | Confirmed change set v1.5 (Settings specification); updated in v1.6 |
| Rationale | Makes cost and limits transparent. |
| Business Rule | BR-12, BR-30, BR-46 |
| Dependencies | FR-10.3 |
| Priority | High |
| Acceptance Criteria | **Pass:** Every value equals the usage ledger for the cycle.<br>**Invalid input / failure:** At cycle rollover values reset and history is kept.<br>**Verified by:** FT-97 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.12 |
| Title | Theme toggle |
| Requirement | The public site and the application shall offer light and dark themes with the same toggle and remember the choice. |
| Source | Confirmed change set v1.5 (UI decision) |
| Rationale | Consistent look across public and signed-in pages. |
| Business Rule | --- |
| Dependencies | FR-9.1 |
| Priority | Low |
| Acceptance Criteria | **Pass:** The choice persists after reload.<br>**Invalid input / failure:** With storage blocked the system theme is used.<br>**Verified by:** FT-98 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.13 |
| Title | Brands and brand switcher |
| Requirement | Agency accounts can hold up to 5 brands. Each brand has its own questions, competitors, scores and Google and GitHub connections; questions (75) and credits (200) are pooled. The header shall show a brand switcher listing the brands, “+ Add brand” while slots remain (locked with an upgrade path on other plans) and “Manage brands”. Adding a brand runs the setup flow for it; a new brand shows a “first measurement in progress” state on every page until its first results arrive. Settings › Brands lists brands with status, questions and competitors, and allows switching and deleting a brand after typing its domain. Brands archived after a downgrade return on re-upgrade. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Agencies manage several clients without separate accounts. |
| Business Rule | BR-47 |
| Dependencies | FR-2.14, FR-10.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** An Agency account adds a second brand through setup and switches between brands; a Pro account sees Add brand locked.<br>**Invalid input / failure:** Deleting a brand requires the exact domain; a sixth brand is refused.<br>**Verified by:** FT-113 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.14 |
| Title | Plan entitlements and lock states |
| Requirement | Every limit and gate shall be checked on the server by an entitlement check before the action runs; a gated request returns HTTP 402 with the required plan. The UI shows three lock states: a locked page with an explanation and “Compare plans” (Competitors and Results on Free, Page Builder on Free and Starter), a locked card that is blurred with an Upgrade button (for example Google data cards on Free), and a locked button marked with a lock (for example Generate on Free). The sidebar marks locked pages. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Limits protect cost and must not be bypassable from the browser. |
| Business Rule | BR-46 |
| Dependencies | FR-10.2 |
| Priority | High |
| Acceptance Criteria | **Pass:** For each plan, each gated page, card and action shows the correct state, and the API returns 402 for direct calls.<br>**Invalid input / failure:** Changing the plan in the browser has no effect on API decisions.<br>**Verified by:** FT-107, FT-114 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.15 |
| Title | Trial and yearly billing |
| Requirement | New accounts shall receive a 14-day Starter trial with no card. On day 15 the account moves to Free unless a plan is chosen, and data and history are kept (history then follows the Free retention). Yearly billing gives 2 months free (Starter $190, Pro $490, Agency $990; PKR equal to 10 monthly payments). Annual plans receive the monthly credit allowance every month. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Lets users see weekly results before paying. |
| Business Rule | BR-48 |
| Dependencies | FR-10.2, FR-10.5 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A new account shows Starter features for 14 days, then Free; a yearly plan receives credits every month.<br>**Invalid input / failure:** A second trial for the same verified email is refused.<br>**Verified by:** FT-115 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.16 |
| Title | Top-ups and add-ons |
| Requirement | Paid plans can buy 10 credits for $5 or Rs 1,400, valid 12 months, and 25 extra tracked questions for $15 or Rs 2,999 a month. Top-ups are spent after the monthly allowance. Add-ons are not available on Free. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Lets users go past a limit without changing plan. |
| Business Rule | BR-53 |
| Dependencies | FR-10.7, FR-10.10 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** A top-up adds 10 credits with an expiry date and is used after the monthly credits.<br>**Invalid input / failure:** On Free the add-on buttons are locked.<br>**Verified by:** FT-116 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.17 |
| Title | Settings: Connections |
| Requirement | Connections shall list Google Search Console and Google Analytics 4 (read-only, showing the connected account and property, with Disconnect) and GitHub (connected account, Choose repositories, Disconnect; pull requests only). On Agency connections are per brand. Numbers from these accounts are tagged “Your accounts”. Google connections are locked on Free. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | One place to manage data sources. |
| Business Rule | BR-37, BR-46 |
| Dependencies | FR-8.9 |
| Priority | Medium |
| Acceptance Criteria | **Pass:** Connect and disconnect update the dashboard sources.<br>**Invalid input / failure:** A revoked token shows Reconnect.<br>**Verified by:** FT-93, FT-117 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.18 |
| Title | Settings: Notifications |
| Requirement | Notifications shall provide toggles for the weekly email and PDF report (Starter and above), and alerts for a real change detected, a fix verified, a new competitor page (Pro and above), a broken connection and usage near a limit (80%). Billing emails (payment succeeded, payment failed with 7-day grace, renewal reminder) are always sent on paid plans. Every email has a one-click unsubscribe. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Users control what reaches their inbox. |
| Business Rule | BR-46, BR-52 |
| Dependencies | FR-8.2 |
| Priority | Low |
| Acceptance Criteria | **Pass:** Turning an alert off stops that email.<br>**Invalid input / failure:** Billing emails cannot be turned off on paid plans.<br>**Verified by:** FT-118 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.19 |
| Title | Settings: Security & data |
| Requirement | Security & data shall provide password change, sign-in methods (email, Google, GitHub), optional two-factor sign-in, the session list with sign out per session and sign out everywhere, an activity log of sign-ins and connection changes, a statement of what data is stored (site content, AI answers, connected Google data) and that it is never sold or shared, Export my data, and Delete account with the domain typed to confirm. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Implements BR-17 and account security. |
| Business Rule | BR-13, BR-17 |
| Dependencies | FR-10.1 |
| Priority | High |
| Acceptance Criteria | **Pass:** Sessions and activity are listed for the signed-in user; export returns one file; delete requires the typed domain.<br>**Invalid input / failure:** Signing out a session invalidates its token.<br>**Verified by:** FT-119 |

| **Attribute** | **Required Information** |
|---|---|
| Identifier | FR-10.20 |
| Title | History retention by plan |
| Requirement | A daily job shall keep measurement history for 30 days on Free, 6 months on Starter and in full on Pro and Agency, deleting older rows after a downgrade takes effect. |
| Source | Confirmed change set v1.6 (pricing, plans and account management) |
| Rationale | Bounds storage cost per plan. |
| Business Rule | BR-49 |
| Dependencies | FR-10.2 |
| Priority | Low |
| Acceptance Criteria | **Pass:** On Free, snapshots older than 30 days are removed by the job.<br>**Invalid input / failure:** A failed job retries and logs the error.<br>**Verified by:** FT-120 |

### 3.2.11 Complete Use Case Diagram of System

[image: media/image5.svg]
<p>Figure .1: Complete use case diagram of the system</p>

### 3.2.12 Use case Specification

Use cases describe actor-system interaction. The complete use-case diagram (Figure 3.1) and the module-level diagrams in Section 4.3 show all use cases; each of the 26 use cases UC-1 to UC-26 is specified below.

Version 1.5: UC-1 follows the URL-only setup flow (FR-2.1, FR-2.14); UC-14 is future work; new use cases UC-27 to UC-32 follow UC-26.

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-1 |
| Use Case Name | Register and Add Brand |
| Actors | Visitor, Supabase Auth |
| Description | A visitor enters a website URL, creates an account (email, Google or GitHub) and completes the resumable setup flow. |
| Trigger | The visitor submits the sign-up form. |
| Preconditions | The visitor has a valid URL. |
| Postconditions | Account and brand are stored, a crawl job is queued, the free audit starts. |
| Normal Flow | 1. Visitor enters the URL and clicks “Analyze my website”.<br>2. Visitor creates an account through Supabase Auth.<br>3. System crawls the site and shows the editable “Here’s what we found” profile with the readiness preview.<br>4. User clicks “Looks right, continue” (or edits the profile).<br>5. User reviews about 50 grouped prompts or clicks “Skip review, use recommended”.<br>6. System runs the first analysis and emails the user when done.<br>7. User accepts or rejects suggested competitors.<br>8. Dashboard opens with the first score and an optional GA4 and Search Console banner. |
| Alternative Flows | Site cannot be crawled: the user fills the short description form. User leaves midway: setup resumes at the saved step. Free tier: steps 4 and 5 run automatically. |
| Exceptions | Invalid URL inline error site blocks all crawling (excluded paths shown), crawl timeout partial result with warning. |
| Business Rules | BR-3, BR-4, BR-13, BR-31, BR-40 |
| Assumptions | The visitor’s site is publicly reachable. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-2 |
| Use Case Name | Run Visibility Measurement |
| Actors | Registered User, ChatGPT, Gemini, Perplexity APIs |
| Description | The user views per-engine Measured Scores, the CVI, and the confidence band for the brand. |
| Trigger | Weekly scheduled slice, or the user opens the dashboard after the first probe. |
| Preconditions | A crawl is complete and the prompt panel has at least one prompt. |
| Postconditions | ProbeResults and per-run values are stored, scores and bands are updated alert sent if change exceeds the band. |
| Normal Flow | 1. Scheduler selects prompts where hash(prompt_id) mod 7 equals today.<br>2. System reserves a credit atomically.<br>3. System checks the shared cache for generic prompts.<br>4. On a miss the engine adapter calls the search-enabled API.<br>5. System parses the answer (rules first, small LLM second and stores mentions and citations.<br>6. System computes the Measured Score and CV.<br>7. User sees per-engine scores with the confidence band. |
| Alternative Flows | Extra run for prompts with a recent mention rate between 20% and 80%. User triggers a spot-check Starter 6 and Pro 8 per month. |
| Exceptions | No credit left (upgrade prompt), provider failure retries, refund, engine shown as unavailable no probe yet only (Readiness estimate) is shown. |
| Business Rules | BR-1, BR-5, BR-12, BR-20, BR-21, BR-22, BR-23 |
| Assumptions | Search-enabled APIs approximate the consumer apps . |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-3 |
| Use Case Name | Edit Prompt Panel |
| Actors | Registered User |
| Description | The user accepts, edits, adds, and pins prompts so tracking matches real customer language. |
| Trigger | The user opens the prompt panel. |
| Preconditions | A business profile has been extracted. |
| Postconditions | The panel reflects the user’s changes, pinned prompts are retained. |
| Normal Flow | 1. System shows generated prompts tagged by funnel stage and persona.<br>2. User accepts, edits, or adds a prompt.<br>3. User pins important prompts.<br>4. System validates the plan limit on tracked prompts.<br>5. System schedules the prompt on its hash day. |
| Alternative Flows | User writes a prompt in Urdu or Roman Urdu. |
| Exceptions | Plan prompt limit reached upgrade prompt duplicate prompt merged. |
| Business Rules | BR-11, BR-28 |
| Assumptions | Prompt text is user content and not shared through the cache unless generic. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-4 |
| Use Case Name | Optimize a Page |
| Actors | Registered User writing LLM GitHub |
| Description | The user reviews diagnosed issues and the prioritized task list, generates passage-level edits for a selected task, reviews the validated before/after view, and exports or opens a pull request. |
| Trigger | The user selects a task from the prioritized task list. |
| Preconditions | Crawled and indexed pages exist, for a generation task the user has rewrite credits diagnosis is free. |
| Postconditions | Generated content is stored as a version export file or pull request is created. |
| Normal Flow | 1. System shows the diagnosis flags and the prioritized task list no credits are used.<br>2. User selects a task and starts generation.<br>3. System builds the context pack from the target passage, related prompts, and allowed evidence.<br>4. System reserves a credit and calls the writing LLM, which returns passage-level JSON edits with evidence references.<br>5. Edit validation marks each edit accepted, flagged, or rejected with a reason unverifiable numbers become [ADD VERIFIED STAT].<br>6. System shows the split before/after view with the evidence, FAQ, and JSON-LD.<br>7. User exports or opens a pull request.<br>8. User marks the change set as published.<br>9. After the next probe cycle the system reports the measured effect with intervals. |
| Alternative Flows | User edits the output in the editor before export, user restores an earlier version user adds or edits an evidence item user runs the optional sandbox test. |
| Exceptions | Credits exhausted GitHub authorization fails fall back to export LLM failure refund every edit rejected by validation (refund), JavaScript-only or blocked page technical fix list shown, no credits used. |
| Business Rules | BR-7, BR-14, BR-19, BR-25, BR-27, BR-32 |
| Assumptions | No lift is promised. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-5 |
| Use Case Name | Review Accuracy Check |
| Actors | Registered User |
| Description | The user sees which AI-stated brand facts are contradicted or unverifiable and what page fixes to make. |
| Trigger | The user opens the Accuracy Check tab. |
| Preconditions | At least one probe run with claims exists. |
| Postconditions | Claims, verdicts, and quoted evidence are stored. |
| Normal Flow | 1. System extracts claims from stored answers.<br>2. System retrieves the most similar crawled pages by pgvector.<br>3. Small LLM judges each claim: supported, contradicted, or unverifiable, with a quoted evidence line.<br>4. System lists contradicted and unverifiable claims as fixes, for example “add a pricing page”. |
| Alternative Flows | User dismisses a claim as irrelevant. |
| Exceptions | Plan limit on checks reached, no relevant page found claim marked unverifiable. |
| Business Rules | BR-26 |
| Assumptions | Results are labelled as automated judgments. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-6 |
| Use Case Name | Upgrade Plan |
| Actors | Registered User, Stripe (USD), Safepay (PKR) |
| Description | The user upgrades from Settings › Plan & billing or from an upgrade prompt on a locked feature. |
| Trigger | The user sees an upgrade prompt or opens billing. |
| Preconditions | The user is logged in. |
| Postconditions | The plan and limits are updated and the ledger period is refreshed. |
| Normal Flow | 1. User opens Plan & billing or clicks an upgrade prompt.<br>2. User picks the currency and monthly or yearly billing.<br>3. User selects a higher plan.<br>4. System opens Stripe Checkout (USD) or Safepay (PKR); the FYP demo uses Stripe test mode.<br>5. On the signed webhook the plan changes at once with a prorated charge and the new credits are added. |
| Alternative Flows | User downgrades or cancels at any time. |
| Exceptions | Payment fails: plan unchanged, 7-day grace and email. Safepay sandbox unavailable: documented stub. |
| Business Rules | BR-11, BR-18, BR-46, BR-52 |
| Assumptions | Sandbox or test mode is used during the FYP. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-7 |
| Use Case Name | Run Free Audit |
| Actors | Visitor |
| Description | A visitor checks a site’s readiness and AI-crawler access without paying, using cached shared answers. |
| Trigger | The visitor submits a URL on the landing page. |
| Preconditions | The URL is valid the visitor is within the free-audit rate limit. |
| Postconditions | A readiness audit, AI-crawler check, and cached answers are shown as a sign-up prompt is offered. |
| Normal Flow | 1. Visitor enters a URL.<br>2. System validates the URL and checks robots.txt.<br>3. System crawls up to 20 pages.<br>4. System computes the Readiness Score and AI-crawler and JavaScript checks.<br>5. System shows cached shared answers for generic prompts and one probe round of 10 prompts on one engine Gemini, if allowed.<br>6. System offers sign-up to unlock tracking. |
| Alternative Flows | Visitor is already registered and is redirected to the dashboard. |
| Exceptions | Rate limit reached 429, try later site blocks crawling excluding paths shown no cached answers for the niche readiness only. |
| Business Rules | BR-3, BR-4, BR-5, BR-31 |
| Assumptions | Free audit costs almost nothing because it uses crawling and cached answers. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-8 |
| Use Case Name | View Dashboard |
| Actors | Registered User |
| Description | The user sees the CVI, readiness bars, per-engine scores, trend and competitor comparison on one screen. |
| Trigger | The user opens the dashboard. |
| Preconditions | At least one crawl exists, a probe has run for the full CVI. |
| Postconditions | The user has seen labelled scores with confidence bands and the no-guarantee statement. |
| Normal Flow | 1. System loads the latest scores for the brand.<br>2. System shows the CVI gauge, or “Readiness estimate” if no probe exists.<br>3. System shows per-engine Measured Scores with confidence bands.<br>4. System shows the weekly snapshot and the 4-week rolling score, labelled, with model-change markers.<br>5. System shows the competitor comparison. |
| Alternative Flows | User switches engine or time range. |
| Exceptions | No data yet empty state with next step fewer than six weekly points no forecast shown. |
| Business Rules | BR-1, BR-21, BR-23, BR-27 |
| Assumptions | Scores are per engine, combined numbers are labelled “across tracked engines”. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-9 |
| Use Case Name | Manage Competitors and Gaps |
| Actors | Registered User |
| Description | The user adds competitor sites, compares scores, and reviews content and citation gaps. |
| Trigger | The user opens the Competitors screen. |
| Preconditions | A brand and probe data exist, the plan allows competitors. |
| Postconditions | Competitors are stored, analysed, and gaps are listed. |
| Normal Flow | 1. System suggests competitors found in probe answers.<br>2. User accepts a suggestion or enters a competitor URL.<br>3. System checks the plan limit and crawls the site.<br>4. System computes readiness for the competitor.<br>5. System shows the side-by-side comparison.<br>6. System lists topic and entity gaps by KMeans and citation gaps from probe data. |
| Alternative Flows | User removes a competitor. |
| Exceptions | Plan limit reached upgrade prompt competitor blocks crawling excluded paths shown. |
| Business Rules | BR-4, BR-6, BR-29 |
| Assumptions | Competitor data come from probe citations and crawling, not backlink APIs. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-10 |
| Use Case Name | Receive Competitor New-Page Alert |
| Actors | Scheduler Registered User Resend |
| Description | The user is emailed when a tracked competitor publishes new pages. |
| Trigger | The daily sitemap diff finds new URLs. |
| Preconditions | At least one competitor is tracked. |
| Postconditions | An alert email is sent and the new URLs are stored. |
| Normal Flow | 1. Scheduler runs the daily sitemap diff for each competitor.<br>2. System compares today’s sitemap with the stored one.<br>3. System stores new URLs.<br>4. System sends an alert email through Resend. |
| Alternative Flows | No new URLs. |
| Exceptions | No sitemap available skipped and logged email failure retried, then shown in-app. |
| Business Rules | BR-9 |
| Assumptions | Competitor sitemaps are public. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-11 |
| Use Case Name | Generate Blog Article |
| Actors | Registered User, writing LLM |
| Description | The user generates an article for a topic where the brand is absent and competitors appear. |
| Trigger | The user selects a gap topic. |
| Preconditions | Probe data exist the user has credits. |
| Postconditions | An article version is stored and can be exported. |
| Normal Flow | 1. System lists gap topics from probe data.<br>2. User selects a topic.<br>3. System reserves a credit.<br>4. System builds an outline, writes sections, and uses facts from the fact bank or a search tool with a URL.<br>5. System applies the fact guard.<br>6. System shows the article in the split editor.<br>7. User exports it. |
| Alternative Flows | User edits the article in the editor. |
| Exceptions | No credits upgrade prompt LLM failure refund no verified fact (placeholder inserted). |
| Business Rules | BR-7, BR-12, BR-25, BR-29 |
| Assumptions | No lift is promised. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-12 |
| Use Case Name | Generate Programmatic Pages |
| Actors | Registered User, writing LLM |
| Description | The user generates a batch of pages from a template and a CSV. |
| Trigger | The user selects a repeating prompt pattern. |
| Preconditions | Tracked prompts exist the user has credits. |
| Postconditions | Pages are generated, risks flagged, and a ZIP is available. |
| Normal Flow | 1. System detects repeating patterns such as “{service} in {city}”.<br>2. User picks a pattern, system drafts the template.<br>3. User uploads a CSV.<br>4. System rejects rows without unique data and renders pages with Jinja2.<br>5. System shows the credit estimate, user confirms.<br>6. System enforces batch size and reserves credits.<br>7. System flags page pairs with similarity above about 0.9.<br>8. User downloads the ZIP. |
| Alternative Flows | User cancels at the estimate step. |
| Exceptions | Batch above plan size blocked all rows rejected error with reasons no credits upgrade prompt. |
| Business Rules | BR-8, BR-12, BR-19 |
| Assumptions | Module 6 is built at reduced depth. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-13 |
| Use Case Name | Follow Off-Page Plan |
| Actors | Registered User, writing LLM |
| Description | The user follows recommended off-page actions and tracks progress. |
| Trigger | The user opens the Off-Page screen. |
| Preconditions | Probe citation data exist. |
| Postconditions | Task statuses and the progress percentage are updated. |
| Normal Flow | 1. System builds targets from probe citations per niche, city, and engine, weighted by engine<br>2. System drafts submission text per target.<br>3. User copies text and performs the action manually.<br>4. User marks the task done.<br>5. System updates the progress percentage. |
| Alternative Flows | User opens review request email templates or community recommendations. |
| Exceptions | No citation data for the niche generic list shown with a note. |
| Business Rules | BR-15, BR-29 |
| Assumptions | The platform never submits to any platform on the user’s behalf. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-14 |
| Use Case Name | Monitor Reddit Mentions |
| Actors | Scheduler Registered User Reddit Resend |
| Description | Future work, conditional on Reddit API approval. Until then the Off-Site Reddit panel and Weekly changes (FR-7.7, FR-7.9) are built from probe citations only. |
| Trigger | The daily Reddit job runs. |
| Preconditions | The feature flag is on and Reddit access is approved. |
| Postconditions | New mentions are stored and emailed. |
| Normal Flow | 1. Scheduler starts the daily job.<br>2. System searches public subreddits with PRAW.<br>3. System matches brand and competitor aliases.<br>4. System stores new matches and emails the user. |
| Alternative Flows | No new mentions. |
| Exceptions | Feature flag off (job skipped) rate limit (skip run). |
| Business Rules | BR-16 |
| Assumptions | Public subreddits only. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-15 |
| Use Case Name | Export PDF and Before/After Report |
| Actors | Registered User |
| Description | The user exports an audit report and a before/after comparison. |
| Trigger | The user chooses Export on the Reports screen. |
| Preconditions | Scores exist, for before/after, a change is marked as published. |
| Postconditions | A PDF is generated. |
| Normal Flow | 1. User selects the report type.<br>2. System renders the print page and exports it as PDF.<br>3. User downloads the file. |
| Alternative Flows | Agency user turns on white-label. |
| Exceptions | Render failure retry no published change (before/after unavailable). |
| Business Rules | BR-27 |
| Assumptions | White-label is an Agency feature. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-16 |
| Use Case Name | Ask AI Assistant |
| Actors | Registered User, writing LLM |
| Description | The user asks for help interpreting scores and choosing next actions. |
| Trigger | The user opens the floating assistant. |
| Preconditions | The user is logged in and below the message cap. |
| Postconditions | An answer grounded in the user’s live data is returned. |
| Normal Flow | 1. User types a question.<br>2. System injects live context: CVI components, page counts, thin flags, top priority pages, competitors, top gap, off-page progress, trend, active module.<br>3. System calls the writing LLM with an instruction to answer only from that context.<br>4. System shows the answer with deep links. |
| Alternative Flows | Question outside the context assistant says it cannot answer. |
| Exceptions | Message cap reached 429 LLM failure retry message. |
| Business Rules | BR-30 |
| Assumptions | Cap on messages per user. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-17 |
| Use Case Name | Open GitHub Pull Request |
| Actors | Registered User, GitHub |
| Description | The user sends optimized content to a repository as a pull request. |
| Trigger | The user chooses Open pull request on an export. |
| Preconditions | Optimized content exists, GitHub is connected by OAuth. |
| Postconditions | A pull request is opened Kyro does not merge it. |
| Normal Flow | 1. User connects GitHub by OAuth.<br>2. User selects repository and branch.<br>3. System creates a Kyro-named branch, commits the file, and opens a pull request with a title and diff.<br>4. System shows the pull request link. |
| Alternative Flows | User cancels and exports a file instead. |
| Exceptions | Authorization failures or token expires fall back to export insufficient repository rights error. |
| Business Rules | BR-14, BR-19 |
| Assumptions | Pull requests only no direct commits to protected branches. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-18 |
| Use Case Name | Cancel or Downgrade Plan |
| Actors | Registered User, Stripe, Safepay |
| Description | The user downgrades or cancels from Settings › Plan & billing. |
| Trigger | The user selects Downgrade or Cancel in billing. |
| Preconditions | The user has a paid plan. |
| Postconditions | The plan changes at the end of the billing period, limits update. |
| Normal Flow | 1. User clicks Downgrade on a lower plan or Cancel plan.<br>2. System lists the consequences (paused questions, archived brands, credits).<br>3. User confirms for the next billing date, or chooses Switch now with no refund.<br>4. System schedules the change and shows it with Undo. |
| Alternative Flows | User upgrades again. |
| Exceptions | Provider error plan unchanged, message shown usage above the new plan blocked until next period. |
| Business Rules | BR-11, BR-47, BR-52 |
| Assumptions | Sandbox or test mode is used during the FYP. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-19 |
| Use Case Name | Manage Account Data |
| Actors | Registered User |
| Description | The user manages profile, connections, notifications, sessions, export and deletion in Settings. |
| Trigger | The user opens account settings. |
| Preconditions | The user is logged in. |
| Postconditions | The request is recorded and honoured within 30 days. |
| Normal Flow | 1. User opens settings.<br>2. User requests an export, a correction, or deletion .<br>3. System records the request and confirms by email.<br>4. System completes it within 30 days and deletes data from user tables. |
| Alternative Flows | User contacts support instead. |
| Exceptions | Deletion blocked by an active subscription cancel first. |
| Business Rules | BR-13, BR-17 |
| Assumptions | The shared cache holds no user data. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-20 |
| Use Case Name | Monitor Spend and Cost Log |
| Actors | System Operator |
| Description | The operator checks API cost against the daily cap and adjusts configuration. |
| Trigger | The operator opens the cost log or receives a cap alert. |
| Preconditions | The llm_calls table is populated. |
| Postconditions | The operator has reviewed cost and updated configuration if needed. |
| Normal Flow | 1. Operator reads llm_calls totals by provider and model.<br>2. Operator compares with the daily global spend cap.<br>3. Operator adjusts per-plan limits or the model in configuration. |
| Alternative Flows | Cap reached at 100%: paid calls are blocked until the next day. |
| Exceptions | Missing log rows are investigated. |
| Business Rules | BR-30 |
| Assumptions | Measured cost replaces the $0.015 estimate. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-21 |
| Use Case Name | Re-crawl Website Weekly |
| Actors | Scheduler |
| Description | The system refreshes crawled data so scores stay current. |
| Trigger | The weekly schedule fires. |
| Preconditions | A brand has a previous crawl. |
| Postconditions | Changed pages are updated, unchanged pages are skipped. |
| Normal Flow | 1. Scheduler queues a crawl job per brand.<br>2. System fetches pages and compares content hashes.<br>3. System re-processes only changed pages.<br>4. System refreshes readiness scores. |
| Alternative Flows | No changes scores are carried forward. |
| Exceptions | Site unreachable retry next day, user notified), plan page cap applies. |
| Business Rules | BR-3, BR-9 |
| Assumptions | Re-crawls count within the plan crawl limits. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-22 |
| Use Case Name | Review Crawl Report |
| Actors | Registered User |
| Description | The user checks which pages were crawled, which paths robots.txt excluded, and which pages are thin. |
| Trigger | The crawl finishes or the user opens the Crawl page. |
| Preconditions | A crawl job exists for the brand. |
| Postconditions | The user knows what content was stored and what was skipped. |
| Normal Flow | 1. System shows crawl status and, while waiting, the queue position.<br>2. System lists crawled pages with word counts.<br>3. System flags pages with fewer than 300 words as thin.<br>4. System lists the paths excluded by robots.txt . |
| Alternative Flows | User re-submits a corrected URL after a failed crawl. |
| Exceptions | URL invalid page cap reached (partial report with notice), page timeout page skipped and logged. |
| Business Rules | BR-2, BR-3, BR-4 |
| Assumptions | Crawl4AI can reach the site. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-23 |
| Use Case Name | View Readiness Score |
| Actors | Registered User |
| Description | The user sees the Readiness Score broken down by rubric check with its band. |
| Trigger | The user opens the Readiness screen. |
| Preconditions | A crawl is complete. |
| Postconditions | Rubric results are stored and displayed. |
| Normal Flow | 1. System computers are Content Quality, Semantic Relevance, Entity Clarity, FAQ Coverage and Citation, Structured Data and AI Access.<br>2. System shows each sub-check with its points and marks informational-only checks.<br>3. System shows the band (Critical, Foundation, Good, Excellent).<br>4. Before any probe exists, the headline is “Readiness (estimate)”. |
| Alternative Flows | User opens a failing check and sees the page-level fix suggestion. |
| Exceptions | Embedding service unavailable semantic check shown as unavailable. |
| Business Rules | BR-1, BR-24 |
| Assumptions | Prompt panel exists for the semantic check. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-24 |
| Use Case Name | Receive Score-Change Alert |
| Actors | Registered User, Email service |
| Description | The user is told when a score changes by more than normal noise. |
| Trigger | A new weekly measurement is stored. |
| Preconditions | At least two measurements exist. |
| Postconditions | An email is sent only if the change exceeds the confidence band. |
| Normal Flow | 1. System recomputes the score and Wilson interval.<br>2. System compares the new interval with the previous one.<br>3. If they do not overlap, system sends an email through Resend.<br>4. Dashboard marks the change and any model change. |
| Alternative Flows | Change is inside the band: no email, only the dashboard update. |
| Exceptions | Email delivery fails retry, then in-app notice. |
| Business Rules | BR-10, BR-23 |
| Assumptions | The user has a verified email. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-25 |
| Use Case Name | Generate FAQ and JSON-LD |
| Actors | Registered User, writing LLM |
| Description | The user generates FAQ pairs, heading and entity suggestions and schema markup for a page. |
| Trigger | The user selects a page in the optimizer. |
| Preconditions | Crawled pages exist, credits available. |
| Postconditions | Content and JSON-LD are stored as a new version. |
| Normal Flow | 1. System identifies prompts the page does not address.<br>2. System generates FAQ pairs with the writing LLM.<br>3. System suggests headings and entity descriptions.<br>4. System builds JSON-LD from templates, the LLM writes only text.<br>5. Fact guard checks the text. |
| Alternative Flows | User edits generated text before saving. |
| Exceptions | Credits exhausted upgrade prompt LLM failure retry and refund. |
| Business Rules | BR-7, BR-25 |
| Assumptions | No lift is promised. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-26 |
| Use Case Name | View Landing, Pricing and Methodology Pages |
| Actors | Visitor |
| Description | A visitor learns what Kyro does, what it costs and how scores are computed. |
| Trigger | The visitor opens the website. |
| Preconditions | None. |
| Postconditions | No data changes. |
| Normal Flow | 1. System shows the value proposition and pipeline steps.<br>2. Visitor opens the pricing comparison.<br>3. Visitor opens the methodology page, which states that Kyro cannot guarantee ranking . |
| Alternative Flows | Visitor clicks Sign up. |
| Exceptions | None significant. |
| Business Rules | BR-27 |
| Assumptions | Pages are public and static. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-27 |
| Use Case Name | Check Whether a Change Worked |
| Actors | Registered User |
| Description | The user opens Results to see the verdict for each applied change. |
| Trigger | User opens Results or the dashboard summary. |
| Preconditions | At least one change is Done (applied detected). |
| Postconditions | The user sees verdicts with bands. |
| Normal Flow | 1. User opens Results.<br>2. System lists changes with changed and held-out counts.<br>3. System shows net change, band and verdict.<br>4. User opens a change for detail. |
| Alternative Flows | Fewer than three snapshots: Too early. No held-out pages: before/after only. |
| Exceptions | Measurement failed this week: last verdict kept with a notice. |
| Business Rules | BR-27, BR-36 |
| Assumptions | Held-out pages were assigned when the change was created. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-28 |
| Use Case Name | Draft a Reddit Reply |
| Actors | Registered User |
| Description | The user drafts a reply for a thread AI cited and posts it manually. |
| Trigger | User clicks Draft reply or Fix Reddit. |
| Preconditions | At least one cited thread exists. |
| Postconditions | A checked draft is copied; status In progress after Mark as posted. |
| Normal Flow | 1. User opens the reply workspace.<br>2. User pastes the comment being answered.<br>3. System drafts from the evidence store with disclosure.<br>4. Live checks run.<br>5. User opens the thread, copies the draft and posts it.<br>6. User clicks Mark as posted. |
| Alternative Flows | No paste: draft labelled “based on the title; read the thread first”. |
| Exceptions | Daily draft limit reached. |
| Business Rules | BR-38, BR-39 |
| Assumptions | The user has a Reddit account. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-29 |
| Use Case Name | Get Listed on a Cited Source |
| Actors | Registered User |
| Description | The user prepares a listing for a directory or review site that AI cites for competitors. |
| Trigger | User clicks Get listed. |
| Preconditions | A citation gap exists. |
| Postconditions | Status In progress, then Done after Mark as listed. |
| Normal Flow | 1. User opens the Listing workspace.<br>2. System shows why this source and drafts listing text from site facts.<br>3. Live checks run.<br>4. User submits on the source site and marks submitted, then listed. |
| Alternative Flows | Media source: an outreach note is drafted. |
| Exceptions | Unfilled placeholders block Copy until filled or accepted. |
| Business Rules | BR-15, BR-38 |
| Assumptions | The source accepts self-submitted listings. |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-30 |
| Use Case Name | Connect GA4 and Search Console |
| Actors | Registered User, Google OAuth |
| Description | The user connects Google accounts read-only. |
| Trigger | User clicks the dashboard banner or Settings › Integrations. |
| Preconditions | User has access to the GA4 property and Search Console site. |
| Postconditions | Google cards and Measure tabs show data. |
| Normal Flow | 1. User clicks Connect.<br>2. Google consent with read-only scopes.<br>3. User selects property and site.<br>4. System imports data and shows the cards. |
| Alternative Flows | User skips; cards show connect prompts. |
| Exceptions | Consent denied or revoked: “Reconnect”. |
| Business Rules | BR-37 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-31 |
| Use Case Name | Optimize from a Keyword Row |
| Actors | Registered User |
| Description | The user acts on a keyword from Competitors. |
| Trigger | User clicks Optimize. |
| Preconditions | Keyword data exists. |
| Postconditions | A task or article draft exists with status In progress. |
| Normal Flow | 1. User clicks Optimize on a keyword row.<br>2. System routes: not ranking to Blog Writer; #11–#30 to Improve Pages for the ranking URL.<br>3. The target opens with the keyword and a “Why this task” box. |
| Alternative Flows | Topic gap row: Blog Writer with the topic. |
| Exceptions | Ranking page no longer exists: Blog Writer. |
| Business Rules | BR-34, BR-35 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-32 |
| Use Case Name | Write My Own Article |
| Actors | Registered User |
| Description | The user writes or pastes an article and runs Kyro’s checks. |
| Trigger | User selects Write my own. |
| Preconditions | Starter plan or above. |
| Postconditions | Checked article ready to copy or download. |
| Normal Flow | 1. User selects Write my own.<br>2. User writes or pastes text.<br>3. System runs checks free and flags unsupported numbers.<br>4. User fills SEO fields and exports. |
| Alternative Flows | User clicks Suggest metadata (credit). |
| Exceptions | Empty editor: checks not run. |
| Business Rules | BR-25 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-33 |
| Use Case Name | Switch or Add a Brand |
| Actors | Registered User (Agency) |
| Description | An Agency user switches between client brands or adds a new one. |
| Trigger | User opens the brand switcher. |
| Preconditions | Agency plan. |
| Postconditions | The chosen brand is active, or a new brand is in first measurement. |
| Normal Flow | 1. User opens the brand switcher.<br>2. User selects a brand, or clicks + Add brand.<br>3. For a new brand, the setup flow runs with Back on every step.<br>4. The new brand shows “first measurement in progress” until results arrive. |
| Alternative Flows | Non-Agency plan: Add brand is locked and links to plans. |
| Exceptions | Fifth brand already used: Add brand is refused. |
| Business Rules | BR-46, BR-47 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-34 |
| Use Case Name | Buy Top-up or Extra Questions |
| Actors | Registered User, Stripe or Safepay |
| Description | A paid user buys credits or extra questions. |
| Trigger | User clicks Buy or Add in Plan & billing, Usage, or an out-of-credits prompt. |
| Preconditions | Paid plan. |
| Postconditions | Credits or questions added. |
| Normal Flow | 1. User chooses the add-on.<br>2. System shows the price in the chosen currency.<br>3. Payment completes and the ledger is updated. |
| Alternative Flows | — |
| Exceptions | Payment fails: nothing added. |
| Business Rules | BR-53 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-35 |
| Use Case Name | Start and End a Trial |
| Actors | Visitor, System |
| Description | A new account gets a 14-day Starter trial without a card. |
| Trigger | Account created and email verified. |
| Preconditions | No previous trial for this email. |
| Postconditions | Starter for 14 days, then Free unless a plan is chosen. |
| Normal Flow | 1. Visitor signs up and verifies the email.<br>2. System starts the Starter trial.<br>3. Reminder emails before day 15.<br>4. On day 15 the account moves to Free; data is kept. |
| Alternative Flows | User picks a plan during the trial. |
| Exceptions | Repeated trial for the same email: refused. |
| Business Rules | BR-48, BR-51 |
| Assumptions | — |

| **Field** | **Detail** |
|---|---|
| Use Case ID | UC-36 |
| Use Case Name | Run a Spot-check |
| Actors | Registered User |
| Description | The user re-runs pinned questions immediately. |
| Trigger | User clicks Spot-check pinned in AI Queries. |
| Preconditions | At least one pinned question; spot-checks left. |
| Postconditions | Fresh answers stored; monthly count decremented. |
| Normal Flow | 1. User pins up to 5 questions.<br>2. User runs a spot-check.<br>3. System probes them on every plan engine and updates the table. |
| Alternative Flows | — |
| Exceptions | No spot-checks left or Free plan: refused with reason. |
| Business Rules | BR-46 |
| Assumptions | — |

## 3.3 Business Rules

The business rules below are the policies, calculations, permissions and limits that govern functional behaviour. Each rule has a unique ID that functional requirements and use cases reference. For readability the rules are grouped into four categories within Table 3.2.

: Business rules

| **BR ID** | **Business Rule** | **Source or Rationale** | **Related FR or UC** | **Priority** |
|---|---|---|---|---|
| **Measurement and scoring** | | | | |
| BR-1 | The Combined Visibility Index (0–100) is computed as 0.50 × Measured Score + 0.35 × Readiness Score + 0.15 × Google presence. Weights are tunable in configuration. Before any probe exists, only “Readiness (estimate)” is shown. | Design revision 1.1 change 4 Scope 7 Module 2, BO-2 | FR-2.3, FR-2.10 | High |
| BR-10 | An email alert is sent only when a score change exceeds its Wilson confidence band. | Design revision 1.1 (change 7), FE-2.5 | FR-2.5 | High |
| BR-20 | Per-run values: mention is 1 or 0 citation is 1 if the brand’s domain is among the sources, prominence is 1/√rank, or 0 if absent sentiment is promoted 1, neutral 0.6, caveated 0.3, negative 0, absent 0. Averages over all runs give the four components. Measured Score per engine = 100 × (0.35·mention + 0.25·citation + 0.20·prominence + 0.20·sentiment) a brand never mentioned scores 0. Weights are adapted from geoptimizer.io with credit. | Design revision 1.1 | FR-2.7 | High |
| BR-21 | Engines per plan: Free uses Gemini; Starter uses ChatGPT, Gemini and Perplexity; Pro and Agency add Claude. Scores are reported per engine, and any combined number is labelled “across tracked engines”. | Design revision 1.1; updated in v1.6 | FR-2.3, FR-2.6, FR-8.1 | High |
| BR-22 | Each tracked question is asked once a week on every engine in the plan, one-seventh of questions each day (day = hash(prompt_id) mod 7). One more run is made when an answer flips or the mention rate is between 20% and 80% (about 1.3 runs a week on average). New questions enter the score after a full weekly snapshot. | Design revision 1.1; updated in v1.5; updated in v1.6 | FR-2.6, FR-2.8 | High |
| BR-23 | The 4-week rolling score is shown with a confidence band next to the weekly snapshot, each labelled. Model changes are marked on the chart. Forecasts appear only after about six weekly data points. | Design revision 1.1 changes 7, 15 | FR-2.11, FR-8.1 | High |
| BR-24 | Readiness rubric weights: Content Quality 25, Semantic Relevance 25, Entity Clarity 20, FAQ Coverage 15, Citation, Structured Data and AI Access 15 (starting split: schema validity and richness 6, AI-crawler access and JavaScript rendering 5, Source Presence 3, llms.txt 1). Informational-only checks are shown but not scored. Bands: Critical, Foundation, Good, Excellent. | Design revision 1.1 change 10 | FR-2.9 | High |
| BR-26 | Each brand claim extracted from an answer is judged supported, contradicted, or unverifiable against crawled pages, with a quoted evidence line. Results are labelled as automated judgments and limited per plan. | Design revision 1.1 change 9 | FR-2.13 | High |
| **Crawling, data and privacy** | | | | |
| BR-2 | A page that is missing, or has fewer than 300 words, is flagged as thin content. | Scope 7 Module 1 | FR-1.7 | High |
| BR-3 | Crawl limits per scan: 10, 50, 100 and 100 pages per brand (Free, Starter, Pro, Agency), a 10-second timeout per page, up to 5 scans a day per brand, and at most 2 concurrent browsers per worker. | Scope 10, LI-6 Design; updated in v1.6 | FR-1.1, FR-1.2, FR-1.4 | High |
| BR-4 | robots.txt is checked under Kyro’s own user agent. Disallowed paths are skipped and the user is notified which paths were excluded. The same compliance and limits apply to competitor domains. | LI-2 BO-6 | FR-1.1, FR-1.9, FR-3.1 | High |
| BR-5 | Generic prompts only are cached in a shared Postgres cache keyed by normalized prompt, engine, model, week. Brand-specific prompts and user identifiers are never stored in the shared cache. Redis is used for the queue, rate limits, and locks, not for caching responses. | Design revision 1.1 LI-8 | FR-2.2 | High |
| BR-9 | All selected brand websites are re-crawled weekly. New competitor URLs found by the daily sitemap diff trigger an email alert. Weekly emails report score change, top recommendations, and competitor alerts. | FE-1.8, FE-3.5, FE-8.2, | FR-1.8, FR-3.5, FR-8.2 | High |
| BR-13 | Each user can access only their own data. Isolation is enforced through Supabase Row Level Security keyed by auth.uid(). | BO-9, Design revision | FR-10.1 | High |
| BR-17 | Users may access a copy of their stored data, correct inaccurate data, and request permanent deletion, via account settings or by contacting support. | LI-9 | FR-10.1 | High |
| BR-29 | Competitor and off-page data are derived from probe citations, not from backlink APIs. | Design revision 1.1 change 14 | FR-3.4, FR-5.1, FR-7.1 | High |
| **Content generation and publishing** | | | | |
| BR-7 | The writing LLM (Claude, model set in configuration) is used for rewriting, FAQ, article, metadata and page generation within the plan’s monthly credits: a section rewrite costs 2 credits, an article or refresh 3, a Page Builder page 2, and Suggest metadata 1. Off-Site drafts use no credits and are capped per plan. Output is validated against the evidence store; no lift is promised. | BO-3, BO-4, Design revision 1.1 (change 8); updated in v1.6 | FR-4.2, FR-4.3, FR-5.2 | High |
| BR-8 | Programmatic page batches are limited by a per-plan batch size and count against the shared monthly credit pool. A credit estimate is shown before the user confirms. Rows without unique data are rejected. | BO-5, FE-6.4, FE-6.5 | FR-6.3, FR-6.4, FR-6.5 | Medium |
| BR-14 | The GitHub integration creates pull requests only. It does not commit directly to any branch and does not merge, close, or delete pull requests. | LI-10, FE-4.7 | FR-4.7 | Medium |
| BR-15 | Off-page actions are recommendations and drafts only. The platform does not submit the brand to any directory or review platform, post on any community, or send messages; the user performs every action manually (BR-38). | LI-1; updated in v1.5 | FR-7.1–FR-7.4 | Medium |
| BR-16 | Reddit monitoring through the Reddit API is future work, conditional on API approval. Until then Off-Site uses only probe citations, and no Reddit page is scraped. | LI-7 BO-7; updated in v1.5 | FR-7.6 | Medium |
| BR-19 | Optimized content, articles, and programmatic pages are exported as files. The platform does not publish to WordPress, Shopify, or any CMS. | LI-4 | FR-4.6, FR-5.4, FR-6.6 | High |
| BR-25 | Every number or quotation in generated content shall appear in the evidence store (crawled facts plus user-entered facts), otherwise the placeholder [ADD VERIFIED STAT] is inserted. Edit validation also checks new entities, meaning preservation, protected elements, and length, and marks each edit accepted, flagged, or rejected. | Design revision 1.1 change 8 optimizer pipeline | FR-4.8, FR-4.11, FR-4.12, FR-5.2 | High |
| BR-27 | The UI, the Documentation pages and this SRS state that Kyro cannot guarantee ranking, inclusion in AI answers, traffic or customers. No recommendation shows a projected lift. The sandbox test is labelled “simulated prediction”. | Design revision 1.1 changes 8, 15; updated in v1.5 | FR-4.2, FR-4.9, FR-8.4, FR-9.5 | High |
| BR-32 | Stages 1–4 of the optimizer pipeline (ingest, index, diagnose, route) and the technical fix list consume no rewrite credits. A credit is reserved only when edits are generated Stage 6 and is refunded if the provider fails or every edit is rejected by edit validation. The sandbox test uses embeddings only and consumes no credits. | Optimizer pipeline Stages 1–9 design revision 1.2 | FR-4.1, FR-4.2, FR-4.8, FR-4.9, FR-4.10 | High |
| BR-33 | The assistant answers only from the injected context. When it cannot answer, or the user asks for a person, it creates a support ticket instead of guessing. | Committee comment | FR-8.5, FR-8.7 | Medium |
| **Plans, billing and cost control** | | | | |
| BR-6 | Competitors tracked: 0 on Free, 2 on Starter, 5 on Pro and 5 per brand on Agency. Competitors are measured from the same answers and add no probe cost. | Scope 6, Design revision 1.1; updated in v1.6 | FR-3.1 | High |
| BR-11 | Four plans: Free ($0), Starter ($19 or Rs 3,999 a month), Pro ($49 or Rs 9,999) and Agency ($99 or Rs 20,999), with yearly billing at 10 months’ price. Limits and gates are those of Table 3.3 and are read from configuration; prices may change. An upgrade prompt is shown when a limit is reached. No minimum term or cancellation fee. | FE-10.2, FE-10.4, FE-10.6, Abstract; updated in v1.5; updated in v1.6 | FR-10.2, FR-10.4, FR-10.6 | High |
| BR-12 | Usage is tracked per billing cycle in the usage ledger. Credits are reserved with one atomic UPDATE when generation starts, charged only when the result is delivered, and released on provider failure or when every edit is rejected; a retry never charges twice. Monthly credits are spent first, then top-ups in order of expiry. Monthly credits do not roll over. | FE-10.3, Design revision 1.1; updated in v1.6 | FR-10.3, FR-10.7 | High |
| BR-18 | USD payments go through Stripe (Billing and Checkout; Kyro collects and files VAT and sales tax itself, calculated with Stripe Tax); PKR payments go through Safepay (cards, JazzCash, Easypaisa, Raast). Both are used in test or sandbox mode in the FYP demo. | Scope 6, 10; updated in v1.5; updated in v1.6 | FR-10.5 | Medium |
| BR-30 | A daily global spend cap, per-user limits, and a per-user cap on assistant messages apply. Every LLM call is logged with tokens and cost. | Design revision 1.1 Part 2, Observability | FR-8.5, FR-10.8 | High |
| BR-31 | The Free tier consists of URL-only setup with recommended questions, a scan of up to 10 pages, readiness checks, 10 questions probed once on Gemini, the score, the diagnosis view (fixes locked), the top 3 citation gaps (drafts locked) and history kept 30 days. One free scan per domain. | Design revision 1.1 change 12; updated in v1.5; updated in v1.6 | FR-9.6 | Medium |
| BR-28 | Users may accept, edit, add, and pin prompts. Prompts carry a funnel stage and an optional persona. Pinned prompts are never removed automatically. | Design revision 1.1 change 11 | FR-2.1, FR-2.12 | High |
| **Workflow, measurement and honesty (version 1.5)** | | | | |
| BR-34 | Statuses are the same everywhere (Competitors, Improve Pages, Blog Writer, Page Builder, Off-Site): Open, In progress, Done, Verified. Done means the user applied or submitted the change, or it was detected live. Verified means a later probe shows the expected outcome beyond the confidence band (the brand is mentioned or cited for the target prompts, or the source now cites the brand); otherwise “No visible change yet”. | Confirmed change set v1.5 | FR-3.8, FR-4.13, FR-5.1, FR-7.5 | High |
| BR-35 | Every task shows a priority label (High, Medium, Low) and a reason with at least one evidence line. A task without evidence is not shown above Medium. No projected points, traffic or revenue gain is shown anywhere. | Confirmed change set v1.5 | FR-2.4, FR-4.1, FR-5.1 | High |
| BR-36 | A change is called Helped, Lower or Unclear only from a comparison with held-out pages measured the same way, a 95% band on the net change, at least three weekly snapshots, and correction when many changes are tested at once; otherwise “Too early”. Before/after-only results are labelled weaker evidence. Gaps between brands are called only when bands do not overlap. | Research review (C-SEO Bench [11], GEO [12]) | FR-3.2, FR-8.4, FR-8.8 | High |
| BR-37 | GA4 and Search Console are connected by the user with read-only access, used only to show that user’s own data, and can be disconnected at any time; stored data is deleted on request (BR-17). Competitor keywords and traffic are estimates from search data and are labelled as estimates; AI visits are labelled as undercounted. | Confirmed change set v1.5 | FR-3.6, FR-3.7, FR-8.1, FR-8.9 | High |
| BR-38 | The user posts, submits, publishes and sends everything. Kyro drafts only and never posts to Reddit or any site, submits listings, sends review requests or emails on the user’s behalf, or automates replies. | Confirmed change set v1.5 (extends BR-15, BR-19) | FR-7.1, FR-7.2, FR-7.8 | High |
| BR-39 | No Reddit pages are scraped. Every Reddit draft includes a disclosure line and no link by default. Daily draft limits apply per brand, with a warning against posting similar text in several communities. No fake or incentivised reviews: no discounts or gifts for reviews. | Confirmed change set v1.5 | FR-7.2, FR-7.6, FR-7.8 | High |
| BR-40 | Setup runs once per brand, resumes at the saved step, and offers Back on every step without discarding a finished scan or analysis. “Skip review” skips only the question review. Free tier: URL only, automatic steps, recommended questions and one engine. | Confirmed change set v1.5; updated in v1.6 | FR-2.1, FR-2.12, FR-2.14 | High |
| BR-41 | Page Builder is available on Pro and above. Kyro never invents addresses, local details or testimonials; location rows need the “we really serve this place” tick; LocalBusiness schema is generated only from real address data; rows that only change a name are rejected. | Confirmed change set v1.5 (Page Builder specification) | FR-6.1, FR-6.3, FR-6.7, FR-6.8 | High |
| BR-42 | Real data only. No placeholder numbers are shown; where a value is unavailable the column is hidden or a plain label (“Not ranking”, “Connect Search Console”, “Not measured yet”) is shown. Every data section shows its source and “data as of”. | Confirmed change set v1.5 | FR-3.6, FR-3.7, FR-3.9, FR-8.1 | High |
| BR-43 | Optimization follows the evidence order: eligibility and retrieval first, then verified statistics, quotations and sources, then an answer-first summary, then third-party citations (an experiment, measured before/after only), and light wording last. No model is trained in this version. A trained or new method is adopted only if it beats the current method in a held-out comparison; untested methods run as experiments with a success threshold stated in advance. | Research review (GEO [12], C-SEO Bench [11], AutoGEO [15]) | FR-4.1, FR-4.2, FR-4.10 | High |
| BR-44 | Fair use: up to 5 website scans a day per brand and 2 competitor refreshes a day per section (counted in usage). Off-Site refresh re-reads stored data and costs nothing. A daily global spend cap protects the service. | Confirmed change set v1.5; updated in v1.6 | FR-3.9, FR-7.9 | High |
| BR-45 | Observations are shown only after at least two weekly snapshots following “Applied detected”, with the wording “observed after you published”, never “caused”. Verdicts follow BR-36. | Confirmed change set v1.5 | FR-4.9, FR-5.6, FR-6.8 | High |
| **Plans, billing and account (version 1.6)** | | | | |
| BR-46 | Every plan limit and feature gate is enforced on the server by an entitlement check; a gated request returns HTTP 402 with the required plan. The UI only mirrors these decisions (locked page, locked card, locked button). | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.2, FR-10.14 | High |
| BR-47 | Agency covers up to 5 brands. Brands share 75 active questions and 200 monthly credits; each brand has 5 competitors and its own questions, scores and connections. On a downgrade to a single-brand plan one brand stays active and the rest are archived with their history. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.13, FR-2.12 | High |
| BR-48 | New accounts get one 14-day Starter trial without a card. On day 15 the account moves to Free unless a plan is chosen; data is kept. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.15 | High |
| BR-49 | History is kept for 30 days on Free, 6 months on Starter and in full on Pro and Agency. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.20 | High |
| BR-50 | All plans are single-user accounts: no team seats, invitations, single sign-on or user API keys in this version. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.1, FR-10.2 | High |
| BR-51 | No AI measurement runs until the account’s email address is verified. One free scan per domain. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.1, FR-2.14 | High |
| BR-52 | Upgrades apply at once with a prorated charge and immediate credits. Downgrades apply on the next billing date (or now, without refund); questions above the new limit are paused, not deleted. Cancellation keeps access to the end of the paid period, then the account moves to Free. A failed payment starts a 7-day grace period with emails. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.6, FR-10.10 | High |
| BR-53 | Add-ons on paid plans: 10 credits for $5 or Rs 1,400 (valid 12 months) and 25 extra questions for $15 or Rs 2,999 a month. Kyro never charges overages: at a limit the action pauses and offers a top-up or upgrade. | Confirmed change set v1.6 (pricing, plans and account management) | FR-10.16, FR-10.7 | High |

| **Limit or feature** | **Free** | **Starter** | **Pro** | **Agency** |
|----|----|----|----|----|
| Price a month (USD) | \$0 | \$19 | \$49 | \$99 |
| Price a month (PKR) | Rs 0 | Rs 3,999 | Rs 9,999 | Rs 20,999 |
| Price a year (USD) | – | \$190 | \$490 | \$990 |
| Price a year (PKR) | – | Rs 39,990 | Rs 99,990 | Rs 209,990 |
| Brands | 1 | 1 | 1 | Up to 5 |
| Competitors tracked | 0 | 2 | 5 | 5 per brand |
| Tracked questions | 10 recommended, probed once | 15, weekly | 40, weekly | 75, weekly, pooled |
| AI engines | Gemini | ChatGPT, Gemini, Perplexity | \+ Claude | \+ Claude |
| Question review in setup | No | Yes | Yes | Yes |
| Spot-checks a month | 0 | 4 | 8 | 10 |
| Pages per scan | 10 | 50 | 100 | 100 per brand |
| Credits a month | 0 | 20 | 60 | 200, pooled |
| Dashboard, CVI, readiness | Yes | Yes | Yes | Yes |
| GA4 and Search Console | No | Yes | Yes | Yes, per brand |
| AI Queries and Accuracy Check | Snapshot only | Yes | Yes | Yes |
| Share of Voice, topic gaps | No | Yes | Yes | Yes |
| Competitor keyword tables | No | Top 10 rows | Full | Full |
| New competitor pages | No | No | Yes | Yes |
| Improve Pages diagnosis, Fix first | View only | Yes | Yes | Yes |
| Improve Pages fixes, Blog Writer | Locked | Yes (credits) | Yes (credits) | Yes (credits) |
| Page Builder | No | No | Yes (credits) | Yes (credits) |
| Off-Site drafts a month | No (top 3 gaps shown) | 30 | 150 | 500 |
| Copy, download, GitHub pull request | No | Yes | Yes | Yes |
| Weekly email and PDF report | No | Yes | Yes | Yes, white-label |
| History kept | 30 days | 6 months | Full | Full |
| Sign-in | Email, Google or GitHub | Email, Google or GitHub | Email, Google or GitHub | Email, Google or GitHub |

: Per-plan limits

Prices and limits are read from plan configuration and may change. PKR prices assume about Rs 280 to the dollar and sit about 25% below the USD price. Credits pay only for AI writing; measuring never uses credits (BR-7, BR-12).

Cost basis (estimates from vendor prices of 11 Dec 2026, to be replaced by measured values from llm_calls): at full use a subscriber costs about \$6.67 a month on Starter, \$19.97 on Pro and \$44.54 on Agency (the Agency figure assumes 10 brands with 5 competitors each; the plan allows 5), giving gross margins of 55–65% at full use and 65–73% at typical use on USD plans. Typical use means 60% of credits used, half the spot-checks used and 20% of probes answered from the shared cache. Payment fees are about 5.1% + \$0.30 on Stripe subscriptions (plus 0.5% for Stripe Tax) and 2.5% on Safepay. At about Rs 280 to the dollar the PKR plans give margins of about 60% and 70% on Starter, 49% and 62% on Pro, and 45% and 58% on Agency (full and typical use): thinner but positive. Fixed costs are about \$65–116 a month. One credit costs about \$0.05 to deliver. Running every question twice a week would cut full-use margins to 55%, 46% and 43%, which is why BR-22 uses one run plus a re-run only when needed.

Diagnosis, routing, and the technical fix list do not use rewrite credits (BR-32), a credit is reserved only when edits are generated and is refunded if every edit is rejected.

## 3.4 Non-Functional Requirements

| **ID** | **Requirement** | **Measurement or Target** | **Verification Method** |
|----|----|----|----|
| NFR-1 | Performance: dashboard load time. | Initial dashboard render ≤ 3 s 95th percentile on a 10 Mbps connection for a brand with up to 100 pages. | Lighthouse and browser timing tests (NF-01). |
| NFR-2 | Performance: API responsiveness. | Read endpoints respond in ≤ 500 ms 95th percentile with 50 concurrent users, excluding probe and generation jobs. | Locust load test (NF-02). |
| NFR-3 | Performance: crawl duration. | A 50-page site crawls end to end in ≤ 10 minutes with 2 concurrent browsers (target). | Timed crawl of a reference site (NF-03). |
| NFR-4 | Performance: load smoothing. | Each prompt is probed once per week and no single day carries more than 20% of weekly probes. | Distribution test of hash(prompt_id) mod 7 on 1,000 prompt IDs (NF-04). |
| NFR-5 | Reliability: no double charging. | 0 double charges in 100 simulated retries, 100% of provider failures refund the reserved credit. | Concurrency and fault-injection tests on the usage ledger (NF-05). |
| NFR-6 | Reliability: provider failure handling. | A failed probe is retried up to 3 times with backoff, a failed engine is shown as “unavailable”, never as a score of 0. | Fault injection with recorded fixtures (NF-06). |
| NFR-7 | Availability. | Dashboard availability ≥ 99% per month during the evaluation period (single VPS, best effort). | Uptime monitor (NF-07). |
| NFR-8 | Security: data isolation. | 0 cross-user rows readable in an automated test of every user-owned table with two test accounts. | RLS policy tests (NF-08). |
| NFR-9 | Security: transport, storage, and secrets. | TLS 1.2 or above, AES-256 at rest no secrets in the repository. | TLS scan, secret scanning in GitHub Actions (NF-09). |
| NFR-10 | Privacy: shared cache content. | The shared cache stores only normalized generic prompts and answers no user identifiers or brand-specific prompts. | Schema review and cache-content test (NF-10). |
| NFR-11 | Privacy: data rights. | Data export and deletion requests are honoured within 30 days | Functional test of account settings (NF-11). |
| NFR-12 | Usability: first value. | At least 80% of 5 test users add a brand and reach a readiness result without help, every insight is in plain language. | Moderated usability test (NF-12). |
| NFR-13 | Transparency: honest labelling. | 100% of scores display their engine label, confidence band or “estimate” tag, and a methodology link the no-guarantee statement appears on the dashboard and methodology page. | UI inspection checklist (NF-13). |
| NFR-14 | Accuracy: repeatability. | Running the same prompt set twice gives per-engine Measured Scores within the combined confidence band for at least 80% of test brands (initial target). | Repeat-run test (NF-19). |
| NFR-15 | Cost control and observability. | 100% of LLM calls are logged in llm_calls with tokens and cost the daily global spend cap blocks further paid calls once reached, measured average probe cost is reported against the \$0.015 estimate. | Log audit and cap test (NF-14). |
| NFR-16 | Maintainability: adapters and tests. | Adding an engine requires only a new adapter implementing the Engine protocol plus configuration, at least 70% line coverage on scoring, parsing, and ledger modules, CI never calls paid APIs (recorded fixtures). | Coverage report, CI configuration review (NF-15). |
| NFR-17 | Compatibility: browsers and screens. | Works on the latest two versions of Chrome, Edge, Firefox, and Safari at widths from 360 px. | Cross-browser smoke test (NF-16). |
| NFR-18 | Localization: Urdu and Roman Urdu. | Prompts in Urdu and Roman Urdu are stored, probed, and displayed correctly, a multilingual embedding model is used for matching. | Urdu and Roman Urdu prompt test (NF-20). |
| NFR-19 | Scalability: cost with niches. | Probe cost for generic prompts grows with the number of distinct niches, not users, cache hit rate for generic prompts is reported. | Cache hit-rate report from probe_runs (NF-17). |
| NFR-20 | Accuracy of accepted edits: no unsupported figures or quotations. | Accepted edits contain no number or quotation absent from the evidence store unsupported-claim rate of 0 on the fault-injection test. | Fault-injection test (NF-18). |

: Non-functional requirements

## 3.5 External Interface Requirements

| **Interface ID** | **Interface Type** | **External Element** | **Data or Interaction** | **Protocol or Standard** | **Error Handling** |
|----|----|----|----|----|----|
| UI-1 | User interface | Web browser Chrome, Edge, Firefox, Safari | Dashboard, forms, charts, exports, conceptual Figma mockups responsive from 360 px plain-language labels, “estimate” and confidence-band tags. | HTTPS, HTML5, React (Next.js) | Inline validation messages friendly error page retries buttons. |
| SI-1 | Software | Supabase Auth | Sign-up, login, OAuth, issues JWT that FastAPI verifies in a dependency. | HTTPS, JWT | 401 on invalid token redirect to login. |
| SI-2 | Software | Supabase PostgreSQL with pgvector | All application data, embeddings (HNSW), shared probe cache, RLS per auth.uid(). | PostgreSQL over TLS | Transaction rollback Celery retry error logged. |
| SI-3 | Software | OpenAI search-enabled API | Probe prompts returns answer and sources. | HTTPS REST/JSON | Timeout, up to 3 retries, credit refund, engine marked unavailable. |
| SI-4 | Software | Gemini grounding API | Probe prompts redirect links resolved to real domains. | HTTPS REST/JSON | As SI-3 unresolved links stored with a flag. |
| SI-5 | Software | Perplexity Sonar API | Probe prompts return answer and citations. | HTTPS REST/JSON | As SI-3. |
| SI-6 | Software | Claude API | Writing, assistant optional probing engine behind a flag. | HTTPS REST/JSON | Retry, refund, model name from configuration. |
| SI-7 | Software | Small parsing LLM Gemini Flash-Lite or Haiku class | Extracts ranked brands, sentiment, and claims after local rules. | HTTPS REST/JSON | Fall back to rules-only parsing. |
| SI-8 | Software | Serper (Google top 10); DataForSEO | Top-10 results for Google presence; competitor keyword data | HTTPS REST/JSON | Data shown as unavailable; columns hidden. |
| SI-9 | Software | GitHub REST API v3 (PyGithub) | OAuth, branch and pull request creation. | HTTPS, OAuth 2.0 | Fall back to file export, show error. |
| SI-10 | Software | Reddit API , feature-flagged | Daily search of public subreddits for aliases. | HTTPS, OAuth2 | Skip run on rate limit, flag stays off if not approved. |
| SI-11 | Software | Stripe (USD) and Safepay (PKR); test mode in the FYP demo | Checkout, subscriptions, webhooks | HTTPS, webhook signature | Reject unsigned webhooks, plan unchanged on failure. |
| SI-12 | Software | Safepay (PKR) | Cards, JazzCash, Easypaisa, Raast; webhooks | HTTPS, webhook signature | Documented stub if sandbox unavailable. |
| SI-13 | Software | Crawl4AI, extruct, trafilatura | Crawling and extraction of public pages of user and competitor sites. | HTTP/HTTPS | 10-second timeout, skip and log failed pages. |
| SI-14 | Software | Small NLI model or parsing LLM entailment check | Checks that an edit preserves the meaning of the original passage . | HTTPS REST/JSON or local model | Flag the edit for manual review instead of accepting it. |
| HI-1 | Hardware | None | Kyro has no direct hardware interface, it runs on a VPS and in client browsers. | Not applicable | Not applicable. |
| CI-1 | Communications | Resend | Weekly digest, score-change and competitor alerts, Reddit alerts. | HTTPS API, SMTP delivery | Retry with backoff, log failure, in-app fallback. |
| CI-2 | Communications | Next.js frontend to FastAPI | REST requests with Supabase JWT. | HTTPS, JSON | Standard error body with status code. |
| CI-3 | Communications | Redis broker for Celery | Job queue, rate limits, locks (internal network only). | TCP | Worker restarts, unacknowledged tasks re-queued. |

: External interface requirements

Chapter Summary

This chapter catalogued the functional requirements of the ten modules and specified each with its source, rationale, priority and measurable acceptance criteria linked to test cases. It specified 26 use cases, fixed 33 business rules grouped into four categories together with the per-plan limits, and set 20 measurable non-functional requirements and the external interfaces. Chapter 4 turns these requirements into a design.

# 4 System Design

Chapter Overview

This chapter translates the approved requirements into a design. It explains the object-oriented, layered design methodology and the software process model, the system architecture the design models the data design, the human interface design, the security, error handling and logging design, and the risk analysis and 12-week sprint plan.

## 4.1 Design Methodology and Software Process Model

Kyro is designed with an object-oriented, layered approach: a Next.js presentation layer, a FastAPI service layer, Celery workers for long-running processing, and a PostgreSQL data layer. Each of the ten modules is a bounded component with its own tables and services, and every external provider is hidden behind a thin adapter for example the Engine protocol with a common ProbeResult, so providers can be replaced through configuration without touching scoring code.

## 4.2 Architectural Design

**Architecture style.**4.1

[image: media/image7.svg]
<p>: Kyro architecture (box-and-line view)</p>

| **Component** | **Responsibility** | **Technology** | **Modules** |
|----|----|----|----|
| Frontend | Dashboard, landing, methodology and pricing pages, editors, charts | Next.js, Tailwind, Recharts Vercel | M8, M9, M10 UI, all screens |
| API service | REST API, JWT verification, credit ledger, assistant endpoint, plan checks | FastAPI, Pydantic v2 | All |
| Job scheduler | Weekly probe slices 1/7 per day, weekly re-crawl, daily sitemap diff, Reddit job | Celery beat, Redis | M1, M2, M3, M7 |
| Crawler | Breadth-first crawl, robots.txt, content extraction, content hashing | Crawl4AI, urllib.robotparser, extruct, trafilatura | M1, M3 |
| Probe and scoring engine | Engine adapters, parsing, per-run values, Wilson interval, readiness rubric, accuracy check | httpx adapters, rapidfuzz, spaCy, sentence-transformers, scikit-learn, textstat, pgvector | M2 |
| Optimization pipeline | Stages 1–4 and 9: passage indexing, page diagnosis, task routing, evidence store, measured effect of published changes | Crawl4AI output, sentence-transformers, pgvector, rule-based checks in Python, parsing LLM | M1, M2, M4, M8 |
| Generation services | Pipeline stages 5–8: context packs, passage-level rewrite, FAQ, blog, templates, JSON-LD, edit validation fact guard and entailment check, exports, GitHub PR | Claude API, Jinja2, python-docx, difflib, PyGithub, zipfile | M4, M5, M6, M7 |
| Reporting | Dashboard data, weekly email, PDF print page | Resend, Playwright print-to-PDF | M8 |
| Data layer | Relational data, embeddings, shared probe cache, RLS, auth | Supabase PostgreSQL, pgvector, Supabase Auth | All |

: System components

**Component diagram**

[image: media/image9.svg]
<p>: Component Diagram</p>

**\**

**Deployment view**

The Next.js frontend is hosted on Vercel. One VPS runs Docker Compose with containers for FastAPI, Celery workers, Celery beat, and Redis. Supabase hosts PostgreSQL, pgvector, and Auth. Browser-based crawling and ML models are memory-heavy, so at least 4 GB RAM is planned.

**Architecture decision records (ADRs).**

| **ID** | **Decision** | **Rationale** | **Alternative rejected** |
|----|----|----|----|
| ADR-1 | Measure with search-enabled APIs. | A non-browsing model cannot show whether a brand is actually recommended. | Simulated LLM answers GPT-4o-mini. |
| ADR-2 | Core engines: ChatGPT, Gemini, Perplexity, Claude flagged for Pro, report per engine. | Engines cite different sources and there is no industry-standard engine set. | A single blended score. |
| ADR-3 | Shared Postgres cache keyed by normalized prompt, engine, model, week for generic prompts only. | Query-keyed 7-day Redis cache hides real changes and does not scale cost with niches. | Redis 7-day TTL cache. |
| ADR-4 | Smart sampling and daily slicing. | Controls cost and smooths load, every prompt is still re-checked weekly. | Run all prompts every day or week. |
| ADR-5 | Own thin adapter per provider. | Equal search-tool support across providers could not be verified. | LiteLLM. |
| ADR-6 | Crawl4AI for crawling. | Maintained library Apache-2.0 instead of hand-rolled browser code. | Hand-rolled Playwright crawler. |
| ADR-7 | Supabase Auth. | One system, native RLS, fewer moving parts. | Clerk. |
| ADR-8 | Scraper and browser automation of consumer apps is experimental only. | Terms-of-service risk and stability concerns, time-boxed trial in weeks 9–10 with kill criteria. | Making it an SRS commitment. |
| ADR-9 | Constrained, passage-level rewriting with a validator. | | Free-form full-page rewrite that adds statistics and quotations. |
| ADR-10 | No model training in this version; Claude rewrite with rules and the fact guard. | | Training an AutoGEO-Mini style rewriter. |
| ADR-11 | Held-out measurement for “Did it work?”. | | Before/after only. |
| ADR-12 | Off-Site from probe citations only. | | Reddit scraping or API-dependent features. |
| ADR-13 | GA4 and Search Console as optional read-only data. | | Third-party traffic estimates for the user’s own site. |
| ADR-14 | Safepay for PKR payments. | | PayFast stub. |
| ADR-15 | Stripe for USD payments (test mode in the demo); Safepay for PKR. | | Paddle as merchant of record (kept as a later option). |
| ADR-16 | One weekly run per question plus a re-run only when needed. | | Two runs every week. |
| ADR-17 | Agency capped at 5 brands with pooled 75 questions and 200 credits. | | 10 brands; extra-brand add-on. |
| ADR-18 | Entitlements enforced on the server. | | UI-only locks. |

: Architecture decision records

## 4.3 Design Models

The following models are used in this project. Notation follows Appendix D.

| **Model** | **Applied to** | **Location** |
|----|----|----|
| Use case diagram | Actor-system interaction for all modules | 4.3, detailed use cases in Section 3.2 |
| Activity diagram | Probe run workflow: scheduling, credit reservation, cache, probe, parsing, scoring, alert, nine-stage optimization pipeline | 4.44.15 |
| Component diagram | Frontend, API, workers, data, external providers | |
| Class diagram | Engine protocol, ProbeResult, Source, Score entities, plan config | To be drawn from the implemented code before submission |
| Sequence diagrams | Upgrade-plan flow the optimize-page flow is covered by the activity diagram in 4.15 | To be drawn before submission |

: Design models used in the project

**Use Case diagrams**

[image: media/image11.svg]
<p>: Crawler, registration, and subscription use cases</p>

[image: media/image13.svg]
<p>: Query Simulator use case</p>

[image: media/image15.svg]
<p>: Competitor and reporting use cases</p>

[image: media/image17.svg]
<p>: Content Optimizer and Blog Generator use cases</p>

[image: media/image19.svg]
<p>: Programmatic SEO and Off-Page Visibility</p>

**\**

**Activity diagram**

Probe Run:

[image: media/image21.svg]
<p>48</p>

Optimization Pipeline:

[image: media/image23.svg]
<p>49</p>

Register Crawl Free Audit:

[image: media/image25.svg]
<p>410</p>

**\
Sequence diagram**

Register and crawl:

[image: media/image27.svg]
<p>411</p>

Measure and Dashboard:

[image: media/image29.svg]
<p>412</p>

Optimize and Export:

[image: media/image31.svg]

**413**

**Class Diagram**

[image: media/image33.svg]
<p>414</p>

**Optimization pipeline**

Module 4 is built as a nine-stage pipeline. Stages 1–4 (ingest, index, diagnose, route) use no LLM and no credits and already produce a prioritized task list and a technical fix list. Stage 5 builds a small context pack for each task, stage 6 asks the LLM for passage-level JSON edits with evidence references, and stage 7 validates every edit against the evidence store before it is shown. Stage 8 presents the diff and exports the result, and stage 9 measures the effect of a published change through the weekly probe cycle.

[image: media/image34.png]
<p>: Nine-stage optimization pipeline of Module 4</p>

| **Stage** | **What happens** | **Output** | **LLM?** |
|----|----|----|----|
| 1\. Ingest | Crawl the page, store raw HTML and the rendered DOM, extract title, meta, headings, JSON-LD, dates, and robots flags. | Page record | No |
| 2\. Index | Split into heading-based passages with stable IDs, embed with Sentence Transformers, store in pgvector, build the evidence store from crawled facts plus user-entered facts. | Passages, embeddings, evidence items | No |
| 3\. Diagnose | Raise eligibility flags JavaScript-only content, robots or meta blocks, thin content, no dates, invalid JSON-LD, for each query compare the brand’s best passage with the competitor’s best passage and compute the similarity gap. | Per-page flags, per-query gap scores | No |
| 4\. Route | Decide the fix type per issue: technical fix list no credits, passage rewrite, structural add answer-first lead, FAQ, entity definition, or content gap sent to the Blog Generator. | Prioritized task list (High, Medium, Low) | No |
| 5\. Pack | Build a small context pack per task: target passage, three to five prompts, allowed evidence items, what competitors cover that the brand does not, rules and constraints. | Context pack | No |
| 6\. Generate | The writing LLM returns passage-level JSON edits with evidence references and placeholders for missing facts, JSON-LD is built in code. | Candidate edits | Yes |
| 7\. Validate | Check numbers and quotations against the evidence store, check new entities, meaning preservation, protected elements, and length, accept, flag, or reject each edit. | Accepted, flagged, or rejected edits | Embeddings and a small entailment check |
| 8\. Present/Export | Before/after diff with evidence, FAQ, schema, HTML, text, Word, and GitHub pull request export. | Export package | No |
| 9\. Measure | Optional sandbox test now, the weekly re-crawl later re-runs the same prompt panel against the change set. | Measured effect with intervals | Yes (cheap parsing model) |

: Stages of the optimization pipeline

## 4.4 Data Design

: Data dictionary (major entities)

| **Entity** | **Key attributes** | **Description** |
|---|---|---|
| brands | id, user_id, domain, category, city, aliases, status, archived_at | A tracked brand and its extracted business profile. |
| change_sets | id, brand_id, export_ref, published_at, prompt_panel_snapshot | Exported change set and the prompt panel is measured against. |
| claims | id, run_id, claim_text, type, verdict, evidence | Brand claims were extracted from answers and their Accuracy Check verdict. |
| citations | run_id, url, title, resolved_domain | Sources cited in an answer, basis for citation gaps and off-page targets. |
| competitors | id, brand_id, domain | Up to the per-plan limit of competitor sites. |
| crawls | id, brand_id, status, started_at, excluded_paths | One crawl job and the robots.txt exclusions. |
| edits | id, job_id, passage_id, original, proposed, evidence_refs, verdict, reason | Passage-level candidate edits with evidence references and the validation verdict accepted, flagged, rejected. |
| evidence_items | id, brand_id, source (crawled, user, external), text, passage_id or url, deleted_at | Evidence store: facts from crawled pages, user-entered facts, and external facts with their URL. |
| generated_content | id, job_id, change_set_id, kind, version, body, published_at | Versioned rewrites, articles, and programmatic pages. |
| llm_calls | id, user_id, provider, model, tokens_in, tokens_out, cost, created_at | Cost and token log for every LLM call. |
| mentions | run_id, brand, rank, sentiment | Parsed brand mentions and ordering in an answer. |
| offpage_tasks | id, brand_id, target, status | Off-page recommendations and completion state. |
| opt_jobs | id, page_id, type, priority, status, credits | Optimization tasks technical fix, passage rewrite, structural add, content gap with priority and credit use. v1.5: linked to tasks for status and Why this task. |
| page_diagnostics | page_id, crawl_id, flags, query_gap_scores | Eligibility flags and per-query similarity gaps for each crawled page. |
| pages | id, crawl_id, url, text, headings, jsonld, content_hash, embedding, raw_html_ref, rendered_dom_ref, published_at, modified_at, flags | Crawled pages with raw and rendered copies, dates, and robots flags, page-level embeddings are kept for the doorway-risk check. |
| passages | id, page_id, heading_path, stable_id, text, content_hash, embedding | Heading-based passages with stable IDs and embeddings HNSW index. |
| plans | id, name, price_usd, price_pkr, price_usd_year, price_pkr_year, entitlements (json) | Plan definitions and limits (Table 3.3<br>Table 3.3). |
| probe_runs | id, prompt_id, engine, model_id, week, raw_json, answer_text | One probe, generic-prompt rows are also the shared cache unique on normalized prompt, engine, model, week. |
| profiles | id (= auth.uid), plan_id, flags | Application profile per Supabase user. |
| prompts | id, brand_id, text, funnel_stage, persona, pinned, source, paused | The prompt panel. |
| scores | brand_id, engine, week, measured, readiness, google, cvi, ci_low, ci_high, model_id | Weekly snapshot per engine and combined, rolling score is derived. |
| support_tickets | id, user_id, brand_id, question, assistant_context, status (open, answered, closed), created_at | Escalated assistant questions, Row Level Security on auth.uid(). |
| usage_ledger | user_id, period, metric (credits, questions, spot_checks, drafts, scans, refreshes, brands), used, limit | Credit reservation and usage tracking. |
| setup_runs | id, brand_id, step, state, started_at, completed_at | One setup run per brand with the saved step for resume. |
| tasks | id, brand_id, module, source (keyword, prompt, claim, scan, fix_first, topic), target_url, priority, status, why (json), created_at | Shared task list across modules with priority and status (BR-34, BR-35). |
| task_events | task_id, from_status, to_status, actor (user, system), at | Status history used for Done and Verified. |
| holdout_groups | id, change_set_id, page_id, role (changed, held_out) | Changed and held-out page assignment for Results. |
| verdicts | change_set_id, week, changed_k, changed_n, held_k, held_n, net, ci_low, ci_high, verdict | Weekly verdict per change (Algorithm 10). |
| google_connections | user_id, brand_id, provider (ga4, gsc), property, scopes, token_ref, status | Read-only Google connections, one set per brand (BR-37). |
| gsc_metrics | brand_id, date, page, query, clicks, impressions, position, country | Search Console data for dashboard, keyword improvement and Measure. |
| ga4_metrics | brand_id, date, channel, source, country, sessions, ai_referral | GA4 data for dashboard cards and graphs. |
| keyword_rows | id, brand_id, keyword, volume, intent, competitor, their_position, our_position, kind (opportunity, improvement), fetched_at | Keyword tables cached for 7 days. |
| drafts | id, brand_id, kind (reddit_reply, listing, review_request, outreach), target, language, body, checks (json), status | Off-Site drafts with live check results. |
| article_drafts | id, brand_id, topic_id, mode, title, body, seo (json), schema, version | Blog Writer drafts, metadata and versions. |
| pb_rows | id, batch_id, data (json), validation (ok, rejected, duplicate), serves_place | Page Builder rows and validation. |
| invoices | id, user_id, provider, amount, currency, status, issued_at | Billing history. |
| subscriptions | id, user_id, plan_id, provider (stripe, safepay), livemode (true, false), currency, period (month, year), status, current_period_end, trial_end, scheduled_plan_id | Subscription, trial and scheduled changes. |
| topups | id, user_id, credits, remaining, purchased_at, expires_at | Credit top-ups, spent in order of expiry. |
| addons | id, user_id, kind (extra_questions), quantity, status | Recurring add-ons. |
| sov_snapshots | brand_id, competitor, engine, week, k, n | Weekly Share of Voice counts behind the snapshot and trend. |
| spot_checks | id, brand_id, prompt_ids, engines, created_at | Spot-check runs counted per month. |
| notification_prefs | user_id, kind, enabled | Email and alert preferences. |
| auth_sessions | id, user_id, device, location, last_seen | Session list for sign out. |
| auth_events | id, user_id, kind, detail, at | Activity log of sign-ins and connection changes. |

[image: media/image35.png]
<p>: Entity-relationship overview</p>

**Normalization, indexes, and constraints.** Tables are in third normal form, raw provider JSON is kept in probe_runs.raw for audit and re-parsing. A unique constraint on normalized_prompt, engine, model, week prevents duplicate shared-cache rows. An HNSW index on passages.embedding supports similarity search page-level embeddings are kept for the doorway-risk check, composite indexes on brand_id, engine, week serve score history. The ledger update used + n ≤ limit is atomic. Retention: raw probe JSON and scores are kept for the account lifetime and deleted on a user deletion request the shared cache holds only generic prompts with no user identifiers.

## 4.5 Human Interface Design

### 4.5.1 Navigation Flow

**Flow A: Getting Started**

[image: media/image36.png]
<p>: A visitor learns what Kyro does, enters their website address and starts a free audit without contacting sales.</p>

[image: media/image37.png]

[image: media/image38.png]
<p>: A new user registers with name, email, website and password, or continues with Google.</p>

: A returning user logs in with email and password.

**Flow B: Scan and Understand**

[image: media/image39.png]
<p>: The user sees one Visibility Score, its five parts, what to fix first, and how they rank against competitors.</p>

[image: media/image40.png]
<p>: The user submits their website and watches pages being scanned, with their queue position shown.</p>

[image: media/image41.png]
<p>: When the scan finishes, pages with fewer than 300 words are flagged “Too little text”.</p>

[image: media/image42.png]
<p>: The user sees which AI questions mention their brand, who appeared instead, and a sample AI answer.</p>

[image: media/image43.png]
<p>: The user compares their score with competitors and sees where those competitors beat them.</p>

[image: media/image44.png]
<p>: The user adds up to five competitors and moves gaps into their improvement plan.</p>

 **Flow C: Fix a page**

[image: media/image45.png]
<p>: The user compares original and AI-improved text side by side for the highest-priority page.</p>

[image: media/image46.png]
<p>: The user switches between pages, ranked by how much each would improve the score.</p>

[image: media/image47.png]
<p>: The system generates FAQ answers for questions the page doesn’t address.</p>

[image: media/image48.png]
<p>: The system provides ready-to-paste structured data code.</p>

[image: media/image49.png]

: The user exports the optimized content in one click, or opens a GitHub pull request.

 **Flow D: Create new content**

[image: media/image50.png]
<p>: The user selects a missing topic and receives a draft article to export as HTML, text or Word.</p>

[image: media/image51.png]
<p>: The user reviews the template, target cities and preview for a batch of local pages.</p>

[image: media/image52.png]
<p>: The user sees the credit cost before generating, then downloads the pages as a ZIP.</p>

 **Flow E: Grow and monitor**

[image: media/image53.png]
<p>: The user tracks off-site actions as a completion percentage and copies draft text for each platform.</p>

[image: media/image54.png]
<p>: The user previews the weekly email showing score change, top actions and competitor alerts.</p>

[image: media/image55.png]
<p>: The user downloads a PDF audit of their visibility.</p>

[image: media/image56.png]
<p>: The user compares scores before and after applying changes.</p>

 **Flow F: Manage and get help**

[image: media/image57.png]
<p>: The user sees their plan, monthly usage and payment options.</p>

[image: media/image58.png]
<p>: The user upgrades, downgrades or cancels at any time from the dashboard.</p>

[image: media/image59.png]
<p>: A floating assistant answers questions using the user’s live data.</p>

| **Screen ID and Name** | **User or Role** | **Purpose** | **Main Objects and Actions** | **Related FR or UC** |
|----|----|----|----|----|
| S-1 Landing page | Visitor | Explain value, show pricing, start setup | URL box, demo labelled sample data, pricing with USD/PKR and Monthly/Yearly toggles, plan cards, credits and add-ons, comparison table, Learn GEO blog | FR-9.1–9.4, FR-9.7 |
| S-2 Documentation | Visitor, User | Documentation (replaces methodology) | Getting started, Measure, Improve, Account and Guides sections, “Did a change work?”, no-guarantee statement | FR-9.5 |
| S-3 Sign-up and login | Visitor | Create account or sign in | Email, Continue with Google, Continue with GitHub, forgot password | FR-10.1, FR-9.3, UC-1 |
| S-4 Dashboard | Registered User | Overall visibility and traffic at a glance | KPI cards (AI visits, Google clicks, Impressions, Total sessions), CVI and readiness, Measured Score per engine with bands, Acquisition by channel, accuracy line, AI traffic and organic graphs, Clicks by country, AI traffic by source, Top 5 Competitors, Fix first, “Did the changes work?”, Google connect banner | FR-8.1, FR-2.11, FR-8.9 |
| S-5 AI Queries | Registered User | AI Queries | Summary with band and probe count, engine filter, table (funnel, mentioned k of n runs, who appeared instead, impact, pin), Accuracy Check tab, Test new query | FR-2.4, FR-2.12, FR-2.13, UC-3 |
| S-6 Website Scan | Registered User | Website Scan | Eligibility checks first, content checks second, pages the crawler could read, Fix in Improve Pages | FR-2.9, FR-2.15 |
| S-7 Competitors | Registered User (Starter and above) | Compare and turn gaps into actions | Competitor chips with plan counter, Share of Voice (share, change, rank, leader, snapshot bars with 95% brackets, weekly Chart/Table trend with model-change markers), Where they win, topic gaps, new competitor pages (Pro), keyword tables, Optimize | FR-3.1–3.9 |
| S-8 Improve Pages | Registered User | Improve Pages: diagnose, rewrite, check, export, measure | Task list with priority and status, Why this task, tabs Diagnostics, FAQs, Headings, JSON-LD, Evidence, Measure; before/after with key-point check; copy blocks with placement hints; export and GitHub pull request | FR-4.1–4.13, UC-4 |
| S-9 Blog Writer | Registered User | Blog Writer | Topics table, mode switch (Generate with AI or Write my own), brief, editor with toolbar, Write and Preview tabs, side panel (Evidence, SEO, Schema, Links, Checks), output bar, verification | FR-5.1–5.6, UC-11, UC-32 |
| S-10 Page Builder | Registered User (Pro and above) | Page Builder: service and area pages | Patterns table, template, data step with row validation, quality checks, estimate, preview with metadata, ZIP, URL list, sitemap snippet, pull request | FR-6.1–6.8, UC-12 |
| S-11 Off-Site | Registered User | Off-Site (citation-only) | Summary strip, Subreddits cited, Posts cited with Visibility Score, Fix Reddit workspace, Citation gaps with Listing workspace, Reviews, Weekly changes | FR-7.1–7.9, UC-13, UC-28, UC-29 |
| S-12 Reports | Registered User | Export reports | PDF and before/after report, white-label toggle (Pro) | FR-8.2–8.4 |
| S-13 Settings | Registered User | Account management | Tabs Profile, Brands, Plan & billing, Usage, Connections, Notifications, Security & data | FR-10.2–10.20, UC-6, UC-18, UC-19, UC-33, UC-34 |
| S-14 AI Assistant | Registered User | Contextual help | Floating chat panel with deep-link buttons, a “Talk to a human” button, and ticket status | FR-8.5 to FR-8.7 |
| S-15 Setup flow | Registered User | Add website and complete setup | Six steps with Back on every step, plan-limited question counter, per-plan engines, add-brand header | FR-2.1, FR-2.12, FR-2.14, UC-1, UC-33 |
| S-16 Results | Registered User | See whether each change worked | Verdict counts, how a verdict is decided, table of changes with changed and held-out counts, net change with band, chart, outcome check | FR-8.8, FR-8.10, UC-27 |
| S-17 Brand switcher | Registered User | Switch or add brands | Header menu with brands, + Add brand (Agency, up to 5) or locked, Manage brands | FR-10.13, UC-33 |
| S-18 Lock states | Registered User | Show plan gates | Locked page with Compare plans, blurred locked card with Upgrade, locked button, sidebar lock marks | FR-10.14 |

: Conceptual screens

## 4.6 Security, Error Handling and Logging Design

Kyro authenticates users with Supabase Auth and verifies the JWT on every API request; authorisation is enforced in the database through Row Level Security keyed to auth.uid(). All inputs are validated with Pydantic, secrets are held only in environment variables, and errors are converted to plain-language messages while structured logs with correlation IDs are kept for diagnosis. Table 4.7 maps each threat, failure or event to its control, log or alert, and the related requirement.

| **Design ID** | **Threat Failure or Event** | **Control or Handling Strategy** | **Log or Alert** | **Related Requirement** |
|----|----|----|----|----|
| SEC-1 | Unauthorized access to another user’s data | Supabase RLS on auth.uid(), API verifies JWT in a dependency, ownership checked on every resource. | Auth failures logged, alert on repeated 401/403. | BR-13, NFR-8 |
| SEC-2 | Credential and secret exposure | No passwords stored by Kyro, secrets in environment variables, secret scanning in CI. | CI alert on detected secret. | CON-4, NFR-9 |
| SEC-3 | Invalid or malicious input (URL, CSV, prompts) | Pydantic validation, URL validation before crawl, CSV schema and size limit, escaping of rendered content. | Validation errors logged at warning level. | FR-1.3, FR-6.3 |
| SEC-4 | Provider outage or timeout | Timeout, up to 3 retries with backoff, credit refund, engine shown as unavailable. | Error logged with provider and request ID. | NFR-6 |
| SEC-5 | Double charge on retry | Atomic ledger UPDATE with refund on failure. | Ledger anomalies logged. | BR-12, NFR-5 |
| SEC-6 | Runaway API cost | Per-user limits, daily global spend cap, llm_calls cost log. | Alert at 80% of daily cap, block at 100%. | BR-30, NFR-15 |
| SEC-7 | Cross-user leakage through cache | Cache holds only generic prompts and answers, no user identifiers. | Cache writes audited. | BR-5, NFR-10 |
| SEC-8 | Forged payment webhooks | Verify Stripe and Safepay webhook signatures, ignore unsigned events. | Rejected webhooks logged. | BR-18 |
| SEC-9 | Prompt injection through crawled pages or answers | Assistant answers only from injected context, crawled passages placed in context packs are treated as data, never as instructions, LLM edits must be schema-valid JSON and every evidence reference must resolve to a real evidence item, LLM outputs are parsed into Pydantic schemas, generated text never executed. Support-ticket text escaped when displayed and treated as data. | Schema failures logged. | FR-8.6, FR-4.8, FR-4.11, FR-8.7 |
| SEC-10 | Abusive crawling | robots.txt, rate limits, 2 concurrent browsers, 5 jobs per user per day. | Excluded paths and throttling logged. | BR-3, BR-4 |
| SEC-11 | User-facing errors | Plain-language messages with no stack traces, structured logs struct log with correlation IDs, protected and retained for a limited period. | Error rate dashboard. | NFR-7 |

: Security, error handling and logging design

## 4.7 Risk Analysis and Sprint Plan

Table 4.8 lists the technical, cost, integration, schedule and usability risks identified for Kyro with their probability, impact, mitigation and owner. Table 4.9 maps the prioritised work to five sprints and shows the dependencies between them.

| **Risk ID** | **Risk** | **Probability** | **Impact** | **Mitigation or contingency** | **Owner** |
|----|----|----|----|----|----|
| R-1 | Probe cost is higher than the \$0.015 estimate | Medium | High | Log every call from day one; plan margins from the pricing model; one run plus re-runs (BR-22); hard caps and a daily spend cap. | Hassan |
| R-2 | Search-enabled APIs differ from consumer apps | High | Medium | Report per engine with methodology; state the limitation on the methodology page. | Hassan |
| R-3 | Provider API or model changes cause score jumps | Medium | Medium | Store exact model ID per run, mark model changes on charts, recorded fixtures. | Hassan |
| R-4 | Reddit API approval delayed | Medium | Low | Off-Site works from probe citations only; the Reddit monitor is future work (FR-7.6). | Tayyab |
| R-5 | Local payment sandbox unavailable (Safepay; PayFast earlier) | Medium | Low | Check early, ship a documented stub. | Tayyab |
| R-6 | Google Custom Search access unavailable | Medium | Medium | SerpProvider adapter with Brave or SerpApi fallback. | Hassan |
| R-7 | Scraper trial violates terms or proves unstable | High | Low | Experimental only, kill criteria written before the trial, not an SRS commitment. | Musab |
| R-8 | VPS memory insufficient for browsers and ML models | Medium | High | Measure in weeks 1–2, limit concurrency, upsize VPS. | Musab |
| R-9 | Schedule overrun for a three-member team | High | High | Build Module 2 first, reduce Modules 6 and 7; queue-position display is cut first. | All |
| R-10 | Users read scores as guarantees | Medium | Medium | No-guarantee statement, confidence bands, forecasts only after about six points. | Tayyab |
| R-11 | Privacy or terms-of-service complaints about stored answers | Low | Medium | Store only generic answers in the shared cache; deletion workflow (BR-17). | Musab |
| R-12 | Keyword data provider cost or limits | Medium | Medium | Use Search Console first; cache 7 days; limit rows by plan; hide columns when unavailable. | Hassan |
| R-13 | Too few probes for clear verdicts on small sites | High | Medium | Show “need N more”, keep “Unclear” and “Too early” as normal results, allow more runs on paid plans. | Hassan |
| R-14 | Users post similar Reddit replies widely | Medium | Medium | Disclosure, no link by default, daily limits, duplicate check and warning. | Tayyab |
| R-15 | GA4 undercounts AI visits | High | Low | Label as undercounted; never use for causal claims. | Musab |
| R-16 | Scope growth from v1.5 changes | High | High | Build in order: setup and statuses, Results, Competitors and Improve Pages changes, Blog Writer, Off-Site, Page Builder last. | All |
| R-17 | Probe volume grows above the one-run plan | Medium | High | Keep BR-22, cache generic prompts, measure cost per plan monthly. | Hassan |
| R-18 | PKR exchange rate moves | Medium | Medium | Review PKR prices quarterly; prices are in configuration. | Tayyab |
| R-19 | Cost estimates differ from real costs | High | Medium | Replace estimates with llm_calls data after the first weekly cycle and reset credits if needed. | Musab |
| R-20 | Plan limits bypassed from the browser | Low | High | Server-side entitlement checks (BR-46) and tests per plan. | Musab |

: Risk register

| **Sprint or Milestone** | **Objectives** | **Requirements or Modules** | **Deliverables** | **Dependencies** | **Status** |
|----|----|----|----|----|----|
| Weeks 1–2 | Foundation, auth, crawler, apply for Reddit access, measure VPS memory | Foundation tables, M1, FR-10.1, FR-10.7 | Schema with RLS, ledger, adapter contract, crawl end to end with excluded paths | None | Completed |
| Weeks 3–5 | Query Simulator, readiness, dashboard (built first), passage indexing | M2 , M8 dashboard, FR-1.10 | Per-engine scores from real runs with stored citations, readiness rubric, dashboard v1, passage index with stable IDs | Weeks 1–2 | Completed |
| Weeks 6–8 | Optimizer pipeline (stages 1–4 first, then 5–8), blog, Accuracy Check, reports, billing | M4, M5, M8 , M10 | Diagnosis and routing (free), then rewrite with edit validation, article generator, Accuracy Check, PDF and email reports, Stripe test mode | Weeks 3–5 | Completed |
| Weeks 9–10 | Competitors, landing page, scraper experiment (time-boxed), published demo change for stage 9 | M3, M9, FR-4.9 | Competitor comparison and alerts, landing and methodology pages, experiment report, demo change set published | Weeks 6–8 | Completed |
| Weeks 11–12 | Modules 6 and 7 at reduced depth | M6, M7 | Programmatic ZIP export, off-page targets | Weeks 9–10 | Completed (reduced depth) |
| v1.5 phase A | Setup flow, shared statuses and tasks, runs per prompt, Results and held-out assignment, GA4 and Search Console | FR-2.1, 2.8, 2.14, 4.13, 8.8, 8.9 | Resumable setup, task table, verdicts | Version 1.4 | Planned |
| v1.5 phase B | Dashboard, AI Queries, Competitors and Improve Pages changes | FR-8.1, 2.4, 3.1–3.9, 4.1–4.12 | Updated screens S-4, S-5, S-7, S-8 | Phase A | Planned |
| v1.5 phase C | Blog Writer, Off-Site, Settings and public site; Page Builder last | FR-5.x, 7.x, 9.x, 10.9–10.12, 6.x | Updated screens S-1, S-2, S-9 to S-11, S-13 | Phase B | Planned |
| v1.6 phase D | Plans and entitlements, billing (Stripe, Safepay), trial, add-ons, brands, Settings tabs, Share of Voice trend, setup Back | FR-2.14, 2.16, 3.2, 10.1–10.20 | Updated S-1, S-7, S-13, S-15; new S-17, S-18 | Phase C | Planned |

: Sprint plan

All five sprints were completed. Modules 1, 2, 3, 4, 5, 8 and 10 are fully built, Module 9 is built in a simple version and Modules 6 and 7 at reduced depth (Table 1.4), which exceeds the 60% implementation target.

Chapter Summary

This chapter described a client-server design with a layered backend and an asynchronous job pipeline: a Next.js frontend on Vercel, a FastAPI backend, Celery workers with a Redis queue, and Supabase PostgreSQL with pgvector and Row Level Security. It recorded the architecture decisions, the design models, the data dictionary, the conceptual screens, the security controls, the risks with their mitigations and the 12-week sprint plan.

# 5 Implementation and Deployment

Chapter Overview

This chapter documents how the approved design is implemented and deployed. It presents the pseudocode of the core algorithms the external APIs and SDKs that the system uses the REST API specification, the implemented user interface , and the deployment environments and operational configuration. Source code is deliberately not reproduced.

## 5.1 Algorithms

- Algorithm 1: Measured Score per engine

- Algorithm 2: Wilson confidence interval and alert rule

- Algorithm 3: Atomic credit reservation and refund

- Algorithm 4: Daily probe selection and smart sampling

- Algorithm 5: Readiness Score and Combined Visibility Index

- Algorithm 6: Edit validation (fact guard)

- Algorithm 7: Accuracy Check

- Algorithm 8: Passage indexing and page diagnosis

- Algorithm 9: Task routing and prioritization

- Complexity

Pseudocode for the core algorithms follows. Source code is not reproduced.

| **Algorithm 1: Measured Score per engine** |
|---|
| **Input:** runs R of one engine for one brand (each with answer, sources, rank, sentiment label), weights (0.35, 0.25, 0.20, 0.20) |
| **Output:** Measured Score S in [0, 100] and the four component averages |
| 1: **if** \|R\| = 0 **then return** no data<br>2: **for each** run in R **do**<br>3: mention ← 1 if alias match or domain match, else 0<br>4: citation ← 1 if brand domain ∈ run.sources, else 0<br>5: prominence ← 1/√rank if mention = 1, else 0<br>6: sentiment ← promoted 1, neutral 0.6, caveated 0.3, negative 0, 0 if mention = 0<br>7: **end for**<br>8: m, c, p, s ← averages over all runs<br>9: S ← 100 × (0.35m + 0.25c + 0.20p + 0.20s)<br>10: **return** S |

| **Algorithm 2: Wilson confidence interval and alert rule** |
|---|
| **Input:** successes k, trials n, z = 1.96, previous and current intervals |
| **Output:** interval (low, high) and an alert decision |
| 1: **if** n = 0 **then return** (0, 1)<br>2: p ← k/n, d ← 1 + z²/n, c ← p + z²/(2n)<br>3: h ← z × √(p(1−p)/n + z²/(4n²))<br>4: low ← (c − h)/d, high ← (c + h)/d<br>5: **alert** only if the new interval does not overlap the previous interval<br>6: **return** (low, high) |

| **Algorithm 3: Credit reservation, charge and refund (v1.6)** |
|---|
| **Input: account u, cycle p, cost n, generation g** |
| **Output: DELIVERED (charged), FAILED (released) or BLOCKED** |
| 1: if not entitled(u, g.feature) then return BLOCKED (402)<br>2: row ← UPDATE usage_ledger SET reserved = reserved + n WHERE user_id = u AND period = p AND used + reserved + n ≤ limit + topups_remaining RETURNING *<br>3: if no row then return BLOCKED and offer a top-up or upgrade<br>4: run g with an idempotency key (a retry reuses the same reservation)<br>5: if g fails or every edit is rejected then release n; return FAILED<br>6: charge n: take from monthly credits first, then from top-ups ordered by expires_at<br>7: return DELIVERED |

| **Algorithm 4: Daily probe selection and smart sampling** |
|---|
| **Input:** prompts P, date t, engines E allowed by plan, recent mention rate r(p) |
| **Output:** list of probes to run today |
| 1: day ← index of t in the week (0..6)<br>2: **for each** p in P **do**<br>3: **if** stable_hash(p.id) mod 7 ≠ day **then continue**<br>4: **for each** e in E **do**<br>5: **if** p is generic and cache has (normalized p, e, model, week) **then** reuse<br>6: **else** add probe(p, e)<br>7: **if** 0.20 ≤ r(p) ≤ 0.80 **then** add one extra probe(p, e)<br>8: **return** list<br>Note: stable_hash is a deterministic hash (for example SHA-1 of the ID), not a per-process salted hash. |

| **Algorithm 5: Readiness Score and Combined Visibility Index** |
|---|
| **Input: passages with embeddings,** prompt panel, crawl signals, Measured Score M (may be undefined), Google presence G |
| **Output:** Readiness R in [0, 100], band, and CVI |
| 1: CQ ← 25 × mean(word count, readability, headings, lists/tables, direct answer first)<br>2: SR ← 25 × mean over prompts of max cosine(passage embedding, prompt embedding) via pgvector<br>3: EC ← 20 × entity density (NER: brand, category, location) with about/contact check<br>4: FC ← 15 × share of prompts matched by detected Q&A blocks<br>5: CS ← 6 × schema + 5 × AI-crawler access and JS rendering + 3 × source presence + 1 × llms.txt (each in [0, 1])<br>6: R ← CQ + SR + EC + FC + CS, band ← Critical, Foundation, Good, or Excellent<br>7: **if** M is undefined **then return** “Readiness (estimate)” only<br>8: CVI ← 0.50 M + 0.35 R + 0.15 G<br>9: **return** CVI<br>Informational-only checks are displayed but excluded from the sums. |

| **Algorithm 6: Edit validation (fact guard)** |
|---|
| **Input: candidate edits E (each with evidence references), evidence store V, original passages P, protected elements Q, length bounds** |
| **Output: each edit marked accepted, flagged, or rejected, with a reason** |
| 1: **for each** edit e in E **do**<br>2: N ← extract numbers, percentages, currency amounts, dates, and quotations from e<br>3: **for each** x in N **do**<br>4: **if** normalize(x) is not found in normalize(V) **then** replace the claim with [ADD VERIFIED STAT] and mark e flagged<br>5: **if** e names an entity that is absent from V and P **then** mark e flagged<br>6: **if** similarity(embedding(e), embedding(original passage)) is below the threshold or the entailment check fails **then** mark e flagged<br>7: **if** a protected element in Q was changed or the length is outside the bounds **then** mark e rejected<br>8: **if** no flag or rejection was set **then** mark e accepted<br>9: **return** E with verdicts |

| **Algorithm 7: Accuracy Check** |
|---|
| **Input:** claims C extracted from stored answers, passage embeddings, judge model |
| **Output:** verdict (supported, contradicted, unverifiable) with evidence for every claim |
| 1: **for each** claim in C **do**<br>2: passages ← top-k passages by pgvector similarity to the claim<br>3: (verdict, quote) ← judge(claim, passages) with a Pydantic output schema<br>4: **if** verdict ≠ unverifiable **and** quote is not a substring of the passage text **then** verdict ← unverifiable<br>5: **return** verdicts, list contradicted and unverifiable claims as fixes |

| **Algorithm 8: Passage indexing and page diagnosis** |
|---|
| **Input: crawled page records (raw HTML, rendered DOM, meta, JSON-LD, dates), prompt panel Q, competitor passages K (may be empty)** |
| **Output: passages with stable IDs and embeddings, eligibility flags, similarity gap per query** |
| 1: **for each** page g **do**<br>2: split g into passages by heading, id ← hash(url, heading path, occurrence index) so that an unchanged heading keeps its ID across re-crawls<br>3: embed each passage and store it in pgvector<br>4: flags ← JavaScript-only content (rendered text far longer than raw text), robots or meta block, thin content, no dates, invalid JSON-LD<br>5: **for each** query q in Q **do**<br>6: b ← max cosine(passage embedding, q) over the brand’s passages<br>7: **if** K is not empty **then** c ← max cosine(passage embedding, q) over K, gap(q) ← c − b<br>8: **return** passages, flags, gaps |

| **Algorithm 9: Task routing and prioritization** |
|---|
| **Input: page flags, similarity gaps, readiness sub-scores, prompts where the brand is absent** |
| **Output: prioritized task list (High, Medium, Low)** |
| 1: **for each** page g and each flag raised on g **do** add a technical fix task (no credits), blocking flags are High<br>2: **for each** query q with gap(q) > 0 **do**<br>3: **if** no brand page covers q **then** add a content-gap task for the Blog Generator<br>4: **else** **if** the best brand passage lacks an answer-first lead, FAQ, or entity definition **then** add a structural-add task<br>5: **else** add a passage-rewrite task<br>6: score ← readiness deficit(g) × relevance(g, prompts where the brand is absent)<br>7: sort non-blocking tasks by score and label them High, Medium, or Low by score tertile (thresholds are configurable)<br>8: **return** the task list |

| **Algorithm 10: Held-out verdict for a change** |
|---|
| **Input: for a change c, weekly counts of answers naming the brand for changed pages (k1, n1 before; k2, n2 after) and held-out pages (h1, m1 before; h2, m2 after), snapshots s, number of changes tested T** |
| **Output: net change Δ, 95% band, verdict** |
| 1: if s < 3 then return “Too early”<br>2: d_changed ← k2/n2 − k1/n1; d_held ← h2/m2 − h1/m1<br>3: Δ ← d_changed − d_held (difference-in-differences, percentage points)<br>4: SE ← sqrt(Σ p(1−p)/n over the four proportions)<br>5: z ← quantile for 95% adjusted for T tests (Holm)<br>6: band ← Δ ± z · SE<br>7: if band low > 0 then “Helped” else if band high < 0 then “Lower” else “Unclear”<br>8: if no held-out pages then compute d_changed only and label “before/after only” |

| **Algorithm 11: Reddit thread Visibility Score** |
|---|
| **Input: stored citations of thread t over the tracked answers A** |
| **Output: score 0–5 and evidence text** |
| 1: score ← 0<br>2: if t cited in the last 7 days then score ← score + 1<br>3: if cited by ≥ 2 engines then score ← score + 1<br>4: if cited in ≥ 3 answers then score ← score + 1<br>5: if cited in ≥ 10% of tracked answers then score ← score + 1<br>6: if cited in two consecutive weekly snapshots then score ← score + 1<br>7: return score and “cited in x of \|A\| answers across e engines” |

| **Algorithm 12: Optimize routing** |
|---|
| **Input: a row r from Competitors, AI Queries, Accuracy Check, Website Scan or Fix first** |
| **Output: target screen and task** |
| 1: if r is a contradicted claim then target ← Improve Pages, priority ← High<br>2: else if r is a keyword with position 11–30 then target ← Improve Pages (ranking URL)<br>3: else if r is a keyword not ranking or a topic gap then target ← Blog Writer<br>4: else if r is a lost prompt then target ← Improve Pages if a page covers it, else Blog Writer<br>5: else if r is a failed scan check then target ← Improve Pages (technical fix)<br>6: create task with “Why this task” and status In progress; return target |

| **Algorithm 13: Page Builder quality checks** |
|---|
| **Input: pages P of a batch, template text T, thresholds sim_max, uniq_min, facts_min** |
| **Output: flags per page** |
| 1: for each page p in P do<br>2: sim(p) ← max cosine similarity to other pages in P<br>3: uniq(p) ← share of tokens of p not in T<br>4: facts(p) ← number of distinct facts from the row data<br>5: flag p if sim(p) > sim_max or uniq(p) < uniq_min or facts(p) < facts_min<br>6: return flags (start: 0.85, 0.18, 3; to calibrate) |

| **Algorithm 14: Entitlement check** |
|---|
| **Input: account u, action a (feature, metric, amount), brand b** |
| **Output: ALLOW or DENY with the required plan** |
| 1: P ← plan(u) (trial counts as Starter)<br>2: if a.feature not in P.features then return DENY(min plan having it)<br>3: if a.metric then used ← ledger(u, period, a.metric, pooled if Agency)<br>4: if used + a.amount > P.limit(a.metric) + addons(u, a.metric) then return DENY(next plan)<br>5: return ALLOW (the API returns 402 on DENY; the UI shows the lock state) |

| **Algorithm 15: Plan change** |
|---|
| **Input: account u, target plan T, when (now or period end)** |
| **Output: updated or scheduled subscription** |
| 1: if T above current then charge prorated amount; set plan T; add T.credits now<br>2: else if when = period end then set scheduled_plan ← T<br>3: else set plan T now (no refund)<br>4: on applying a downgrade: pause questions beyond T.questions (newest first)<br>5: if T.brands < active brands then keep the active brand, archive the rest<br>6: on cancel: scheduled_plan ← Free at period end |

| **Algorithm 16: Share of Voice snapshot and trend** |
|---|
| **Input: answers A of brand b for engine e (or all plan engines) over the last 8 weeks, tracked brands B** |
| **Output: share, band, change, rank, leader, weekly series** |
| 1: for each week w and brand x in B: k ← answers naming x in non-branded questions; n ← answers in w<br>2: share(x, w) ← k / n; band ← Wilson95(k, n); store in sov_snapshots<br>3: current ← week 8; change(x) ← share(x, 8) − share(x, 1)<br>4: rank ← position of b when brands are sorted by current share; leader ← top brand<br>5: a change or gap is reported only if the two bands do not overlap |

### 5.1.1 Justification of Scoring Metrics

**Combined Visibility Index.** CVI = wM·M + wR·R + wG·G with (wM, wR, wG) = (0.50, 0.35, 0.15). Each component lies in \[0, 100\] and the weights sum to 1, so the CVI also lies in \[0, 100\]. The rationale for each weight is given in Table 5.1. The weights are design defaults held in configuration, not values fitted to data; they are checked by a sensitivity analysis (Section 6.7) that perturbs each weight by ±0.10, renormalises, and measures whether the ranking of test brands changes (Kendall τ). When a component is unavailable its weight is redistributed proportionally over the available components, for example CVI = (0.50M + 0.35R)/0.85 without Google presence; before any probe exists only “Readiness (estimate)” is shown. Once at least six weekly data points exist per brand, the weights can be re-estimated by regressing the following week’s Measured Score on Readiness and Google presence.

| **Component** | **Weight** | **Rationale** |
|----|----|----|
| Measured Score M (CVI) | 0.50 | Direct observation of the outcome the user cares about: whether AI engines name and cite the brand. It receives the largest weight but not more than half, because it is a sample estimate with sampling noise and depends on engine behaviour outside the user’s control. |
| Readiness Score R (CVI) | 0.35 | Leading, controllable indicator computed deterministically from the brand’s own pages. It responds immediately when content is improved, before the next probe cycle, but is a proxy rather than the outcome, so it is weighted below M. |
| Google presence G (CVI) | 0.15 | Search-enabled engines ground their answers in web search results, so a top-10 Google result raises the chance of being retrieved and cited. It is an indirect signal and depends on third-party search access, so it has the smallest weight. |
| Mention (Measured Score) | 0.35 | Being named at all is the precondition for every other benefit; a never-mentioned brand scores 0. |
| Citation (Measured Score) | 0.25 | A citation links to the brand’s domain, sends traffic and is a verifiable source. |
| Prominence (Measured Score) | 0.20 | Value 1/√rank: rank 1 = 1.00, rank 2 = 0.71, rank 3 = 0.58, rank 4 = 0.50. It decays more slowly than 1/rank because readers usually read a short answer list in full. |
| Sentiment (Measured Score) | 0.20 | Promoted 1, neutral 0.6, caveated 0.3, negative 0: a mention with a warning is worth less than a recommendation. Measured Score weights are adapted, with credit, from the public weighting of geoptimizer.io. |
| Readiness rubric | 25/25/20/15/15 | Content Quality and Semantic Relevance are weighted equally because retrieval needs both well-structured text and a topical match; Entity Clarity (20) lets engines recognise what and where the business is; FAQ Coverage (15) matches conversational prompts; Citation, Structured Data and AI Access (15) consists mostly of binary technical eligibility checks. |

: Scoring weights and rationale

**Confidence bands.** For a rate p̂ = k/n (for example k mentions in n probe runs), Kyro uses the Wilson score interval with z = 1.96: centre = (p̂ + z²/2n)/(1 + z²/n) and half-width = z·√(p̂(1 − p̂)/n + z²/4n²)/(1 + z²/n). The Wilson interval is used instead of the normal approximation because n per prompt and engine is small and p̂ is often close to 0 or 1, where the normal interval can fall below 0 or above 1. For example, k = 5 and n = 10 gives (0.237, 0.763), and k = 0, n = 10 gives (0, 0.278) rather than the meaningless (0, 0). The band displayed next to a Measured Score is obtained by recomputing the score with the mention component at the lower and upper Wilson bounds while the other components are held fixed.

**Interpretation.** If the same measurement were repeated many times, about 95% of the intervals produced would contain the true mention rate. A wide band means that more samples are needed before a conclusion is drawn. A change is reported, and an email alert is sent, only when the new interval does not overlap the previous one (BR-10); this is a conservative rule that suppresses alerts caused by normal answer variation.

### 5.1.2 Time Complexity

Table 5.2 derives the complexity of each algorithm. Local computation is counted; each call to an external AI or search API is treated as one operation of cost T_api because its latency (typically seconds) is independent of the input size and dominates wall-clock time. Approximate nearest-neighbour search with the pgvector HNSW index is taken as O(d·log N) on average for N stored vectors of dimension d; B-tree index lookups are O(log U) for U rows.

| **Algorithm** | **Variables** | **Dominant operations and derivation** | **Complexity** |
|----|----|----|----|
| 1 Measured Score | R runs; A aliases; L answer length; S sources per run | For each run: alias search in the answer O(A·L), domain membership in the source list O(S); averaging four components O(R). | O(R·(A·L + S)); with A and S small and bounded, O(R·L) |
| 2 Wilson interval and alert | – | Fixed number of arithmetic operations and one interval comparison. | O(1) |
| 3 Credit reservation | U ledger rows | One conditional UPDATE located through the unique index (user_id, period); one refund UPDATE on failure. | O(log U) + one external action |
| 4 Daily probe selection | P prompts; E engines; C cache rows | stable_hash for every prompt O(P); about P/7 prompts selected, each checked in the cache for every engine by unique key O(log C). | O(P + (P/7)·E·log C), about O(P·E); (P/7)·E·(1 + extra) API calls per day |
| 5 Readiness and CVI | Q prompts; N passages; d dimension; T total page text | Semantic relevance: one HNSW top-1 search per prompt O(d·log N); text, entity, FAQ and schema checks scan the text once O(T); CVI O(1). | O(Q·d·log N + T) |
| 6 Edit validation | E edits; T edit length; V evidence items; d dimension | Evidence values are normalised into a hash set once O(V). Per edit: extraction of numbers and quotations O(T), hash look-ups O(1) each, embedding O(T·d), one entailment call. | O(V + E·T·d) + E entailment calls (O(E·T·L) if plain substring search over evidence text of length L were used) |
| 7 Accuracy Check | C claims; k retrieved passages; P passage length | Per claim: embedding, HNSW search O(d·log N), one judge call, verification that the quote is a substring of the k passages O(k·P). | O(C·(d·log N + k·P)) + C judge calls |
| 8 Passage indexing and diagnosis | G pages; S passages per page; Q queries; K competitor passages | Split and embed G·S passages, inserting each into HNSW O(log N); per query one search over brand and one over competitor passages. | O(G·S·(d + log N) + Q·d·log(N + K)) |
| 9 Task routing | F flags; Q queries; M tasks | One task per flag and per positive-gap query O(F + Q); scoring O(M); sorting O(M log M). | O(F + Q + M log M) |

: Time complexity of the core algorithms

## 5.2 External APIs/SDKs

Table 5.3 lists the third-party APIs, SDKs and libraries used in the implemented system, with the version or model, the endpoint, function or class used, and the integration status: Integrated (used in production), Feature-flagged (built but disabled), Stub (documented placeholder) or Planned. Exact package versions are pinned in requirements.txt and package.json; model IDs are read from configuration and stored with every probe run.

: External APIs and SDKs

| **Name** | **Version / model** | **Purpose** | **Endpoint, function or class** | **Status** |
|---|---|---|---|---|
| **AI engines and language models** | | | | |
| OpenAI API (openai Python SDK) | SDK 1.x; gpt-4o-mini with web_search tool | Probe engine: ChatGPT | POST /v1/responses (client.responses.create, tools = web_search) | Integrated |
| Google Gemini API (google-genai SDK) | SDK 1.x; gemini-2.0-flash with Google Search grounding; gemini-2.0-flash-lite for parsing | Probe engine: Gemini; parsing LLM; entailment check | POST /v1beta/models/{model}:generateContent (client.models.generate_content, tools = google_search) | Integrated |
| Perplexity Sonar API | sonar | Probe engine: Perplexity | POST https://api.perplexity.ai/chat/completions (returns citations) | Integrated |
| Anthropic Claude API (anthropic SDK) | SDK 0.x; Sonnet-class model ID set in configuration | Writing LLM (rewrite, FAQ, article, templates) and assistant; optional fourth probe engine | POST /v1/messages (client.messages.create) | Integrated (writing, assistant); probing feature-flagged |
| sentence-transformers | 3.x; paraphrase-multilingual-MiniLM-L12-v2 (local) | Passage, prompt and claim embeddings | SentenceTransformer.encode | Integrated |
| SerpProvider adapter | Google Custom Search JSON API v1 (fallback: Brave Search API, SerpApi) | Google presence (top-10 results) | GET /customsearch/v1 behind SerpProvider.search | Integrated |
| **Platform services** | | | | |
| Supabase | PostgreSQL 15, pgvector 0.7, supabase-py 2.x | Database, vector search, shared cache, authentication, RLS | SQL with HNSW index on passages.embedding; Auth JWT verified in a FastAPI dependency | Integrated |
| Stripe API (stripe-python) | API version pinned in the Stripe dashboard | Card payments, plan changes | Checkout Session, Customer Portal, POST /api/webhooks/stripe (signature verified) | Integrated (test mode, FYP demo only) |
| PayFast | – | Local payments (EasyPaisa, JazzCash, bank transfer) | Payment form and ITN | Replaced by Safepay |
| GitHub REST API v3 (PyGithub) | PyGithub 2.x | Pull requests with optimised content | create_git_ref, create_file / update_file, create_pull | Integrated |
| Reddit API (PRAW) | PRAW 7.x | Daily brand and competitor mention monitor | subreddit.search | Feature-flagged (awaiting API approval) |
| Resend API | resend SDK 2.x | Weekly digest, alerts, ticket notifications | POST /emails | Integrated |
| **Libraries and tooling** | | | | |
| Crawl4AI (Apache-2.0) | 0.4.x | Breadth-first crawl and rendering | AsyncWebCrawler.arun | Integrated |
| extruct, trafilatura | pinned in requirements.txt | JSON-LD and main-text extraction | extruct.extract, trafilatura.extract | Integrated |
| spaCy, scikit-learn, rapidfuzz, textstat | spaCy 3.7, scikit-learn 1.5 | Entities, KMeans clustering, alias matching, readability | nlp(), KMeans, fuzz.partial_ratio, textstat.flesch_reading_ease | Integrated |
| advertools, Playwright, python-docx, Jinja2 | pinned in requirements.txt | Sitemap diff, PDF reports, Word export, page templates | sitemap_to_df, page.pdf, Document, Template.render | Integrated |
| pytest, vcrpy, structlog, GitHub Actions | pinned in requirements.txt | Tests with recorded API fixtures, structured logs, CI | pytest cassettes, structlog loggers, workflow YAML | Integrated |
| Google Analytics Data API (GA4) | v1 | AI-referral sessions, channels, countries for the dashboard | OAuth 2.0 read-only | Planned |
| Google Search Console API | v1 | Clicks, impressions, queries and positions per page | OAuth 2.0 read-only | Planned |
| DataForSEO | API v3 | Competitor keywords, volumes, intents and traffic estimates | REST API, cached 7 days | Planned |
| Safepay | Sandbox | PKR payments: cards, JazzCash, Easypaisa, Raast; webhooks | Signed webhooks | Planned (replaces PayFast stub) |
| Stripe Billing | API v1 | USD subscriptions, Checkout, Customer Portal and Stripe Tax, webhooks | Signed webhooks | Planned |
| Serper | v1 | Google top-10 checks for Google presence and keyword positions | REST API | Planned |

The following controls apply to every external dependency:

- **Authentication:** API keys are held in environment variables on the VPS and in Vercel project settings and are never committed; GitHub and Reddit use OAuth 2.0 tokens stored encrypted; every Kyro API request carries a Supabase JWT; Stripe webhooks are accepted only with a valid signature.

- **Rate limits:** a per-provider token bucket in Redis limits request rates; on HTTP 429 the Celery task honours Retry-After and is re-queued with exponential back-off; daily probe slices spread load over the week (BR-22).

- **Failures and timeouts:** each LLM call has a 60-second timeout and up to three retries; an engine that still fails is shown as “unavailable”, never as 0; reserved credits are refunded; the error code is written to llm_calls.

- **Inconsistent or malformed output:** structured outputs are validated with Pydantic, retried once and then replaced by rule-based parsing; the exact model ID is stored per run so that model changes are visible on charts.

- **Service dependencies:** every provider sits behind an adapter (Engine, SerpProvider, payment provider) and can be replaced through configuration; crawling and readiness scoring do not depend on any paid AI API, so the free audit keeps working when AI providers are unavailable.

## 5.3 REST API Specification

The REST API is served by FastAPI; Table 5.4 lists the implemented routes. Every authenticated route verifies the Supabase JWT. Errors use a standard JSON body with the status code: 400 validation, 401 unauthorised, 402 plan or credit limit, 403 forbidden, 404 not found, 429 rate limited, 502 provider failure.

| **API ID** | **Method** | **Endpoint** | **Purpose** | **Authentication** | **Request** | **Success Response** | **Errors** |
|----|----|----|----|----|----|----|----|
| API-1 | POST | /api/brands | Create brand and queue crawl | JWT | url, name | 202 brand_id, crawl_id | 400, 401, 402 |
| API-2 | GET | /api/brands/{id}/crawl | Crawl status, queue position, excluded paths | JWT | id | 200 status | 401, 404 |
| API-3 | GET | /api/brands/{id}/prompts | List prompt panel | JWT | id | 200 prompts | 401, 404 |
| API-4 | POST/PATCH | /api/brands/{id}/prompts | Add, edit, accept, pin prompts | JWT | text, stage, persona, pinned | 200 prompt | 400, 401, 402 |
| API-5 | POST | /api/brands/{id}/probes | Spot-check probe | JWT | prompt_id, engine | 202 job_id | 401, 402, 429 |
| API-6 | GET | /api/brands/{id}/scores | Per-engine snapshot and rolling score with band | JWT | engine, view | 200 scores | 401, 404 |
| API-7 | GET | /api/brands/{id}/results | Probe results table | JWT | filters | 200 rows | 401, 404 |
| API-8 | GET | /api/brands/{id}/readiness | Readiness rubric breakdown | JWT | id | 200 checks, band | 401, 404 |
| API-9 | GET | /api/brands/{id}/claims | Accuracy Check claims | JWT | id | 200 claims | 401, 404 |
| API-10 | POST | /api/opt-tasks/{id}/generate | Generate passage-level edits for a task (metered) | JWT | task_id, options | 202 job_id | 401, 402, 404 |
| API-11 | POST | /api/content/{id}/export | Export HTML, text, or Word | JWT | format | 200 file | 401, 404 |
| API-12 | POST | /api/content/{id}/pull-request | Open GitHub pull request | JWT | repo, branch | 201 pr_url | 401, 403, 502 |
| API-13 | POST/GET | /api/brands/{id}/competitors | Add competitor, comparison and gaps | JWT | domain | 200 comparison | 400, 402, 401 |
| API-14 | POST | /api/brands/{id}/articles | Generate article for gap topic | JWT | topic_id | 202 job_id | 401, 402 |
| API-15 | POST | /api/brands/{id}/pseo | Generate page batch from CSV | JWT | template_id, csv | 202 job_id | 400, 401, 402 |
| API-16 | GET | /api/brands/{id}/offpage | Off-page targets and progress | JWT | id | 200 targets | 401, 404 |
| API-17 | POST | /api/assistant | Assistant message with context injection | JWT | message, module | 200 reply | 401, 429 |
| API-18 | POST | /api/brands/{id}/reports/pdf | Render PDF report | JWT | options, white_label | 200 file | 401, 403 |
| API-19 | GET | /api/usage | Plan, limits, and usage | JWT | none | 200 usage | 401 |
| API-20 | POST | /api/billing/checkout | Start Stripe or Safepay checkout (test mode in the demo) | JWT | plan | 200 url | 400, 401 |
| API-21 | POST | /api/webhooks/stripe | Payment webhook | Signature | event | 200 | 400 |
| API-22 | POST | /api/audit/free | Free audit (readiness and AI-crawler check) | None (rate-limited) | url | 202 audit_id | 400, 429 |
| API-23 | GET | /api/brands/{id}/diagnostics | Page diagnosis flags and technical fix list (no credits) | JWT | id | 200 flags, fix list | 401, 404 |
| API-24 | GET | /api/brands/{id}/opt-tasks | Prioritized optimization tasks (High, Medium, Low) | JWT | priority filter | 200 task list | 401, 404 |
| API-25 | GET | /api/opt-tasks/{id}/edits | Edits with evidence references and validation verdicts | JWT | id | 200 edits | 401, 404 |
| API-26 | GET/POST/PATCH/DELETE | /api/brands/{id}/evidence | Evidence store: list, add, edit, delete facts | JWT | text, source | 200 or 201 item | 400, 401, 404 |
| API-27 | POST | /api/content/{id}/mark-published | Mark a change set as published | JWT | change_set_id | 200 status | 401, 404 |
| API-28 | GET | /api/change-sets/{id}/effect | Measured effect with intervals, sandbox result labelled “simulated prediction” | JWT | id | 200 effect report | 401, 404 |
| API-29 | POST | /api/setup/analyze | Start or resume setup from a URL | JWT | url, advanced details | 202 run id, step | 400, 401, 409 |
| API-30 | PATCH | /api/setup/{id} | Confirm profile, prompts or competitors | JWT | step data | 200 next step | 400, 401, 404 |
| API-31 | GET | /api/brands/{id}/share-of-voice | Share of voice per engine with bands | JWT | engine, period | 200 series | 401, 404 |
| API-32 | GET | /api/brands/{id}/keywords | Keyword opportunities and improvement | JWT | kind, top, q | 200 rows | 401, 404 |
| API-33 | POST | /api/tasks/{id}/status | Change task status | JWT | status | 200 task | 400, 401, 404 |
| API-34 | GET | /api/results | Verdicts for tracked changes | JWT | brand | 200 rows | 401 |
| API-35 | POST | /api/integrations/google | Start read-only GA4 or Search Console OAuth | JWT | provider | 302 consent URL | 400, 401 |
| API-36 | GET | /api/pages/{id}/measure | Probe and Search Console before/after | JWT | period | 200 series | 401, 404 |
| API-37 | POST | /api/drafts | Create an Off-Site draft with checks | JWT | kind, target, language, paste | 201 draft | 400, 401, 402, 429 |
| API-38 | POST | /api/articles | Generate or save an article draft | JWT | topic, mode, brief | 201 draft | 400, 401, 402 |
| API-39 | GET | /api/account/usage | Usage for the current cycle | JWT | — | 200 usage | 401 |
| API-40 | GET | /api/account/export | Export the user’s data | JWT | — | 200 file | 401 |
| API-41 | GET | /api/plans | Plans, prices and entitlements | None | currency | 200 plans | — |
| API-42 | POST | /api/billing/checkout | Start Stripe or Safepay checkout | JWT | plan, currency, period | 200 url | 400, 401 |
| API-43 | POST | /api/billing/change-plan | Upgrade now, or schedule or apply a downgrade | JWT | plan, when | 200 subscription | 400, 401, 402 |
| API-44 | POST | /api/billing/topup | Buy 10 credits | JWT | currency | 200 url | 401, 402 |
| API-45 | POST | /api/billing/addons | Add or remove extra questions | JWT | quantity | 200 addon | 401, 402 |
| API-46 | POST | /api/webhooks/stripe | Stripe webhook | Signature | event | 200 | 400 |
| API-47 | POST | /api/webhooks/safepay | Safepay webhook | Signature | event | 200 | 400 |
| API-48 | GET, POST | /api/brands | List or add brands | JWT | url | 200 list, 201 brand | 401, 402 |
| API-49 | DELETE | /api/brands/{id} | Delete a brand | JWT | confirm domain | 204 | 401, 404 |
| API-50 | POST | /api/spot-checks | Run a spot-check on pinned questions | JWT | brand | 202 run | 401, 402, 409 |
| API-51 | GET | /api/brands/{id}/sov | Share of Voice snapshot and weekly trend | JWT | engine, weeks | 200 series | 401, 402, 404 |
| API-52 | GET, PUT | /api/account/notifications | Notification preferences | JWT | prefs | 200 | 401 |
| API-53 | GET, DELETE | /api/account/sessions | List or end sessions | JWT | session id | 200, 204 | 401 |
| API-54 | GET | /api/account/activity | Activity log | JWT | — | 200 events | 401 |
| API-55 | POST | /api/auth/2fa | Turn two-factor sign-in on or off | JWT | code | 200 | 400, 401 |

: REST API specification

## 5.4 Implemented User Interface

Table 5.5 summarises the implemented screens of the web application, their user role, main controls and related requirements; Figures 5.1 to 5.11 show each screen.

| **Figure** | **Screen** | **User role** | **Purpose and main controls** | **Related FR** |
|----|----|----|----|----|
| 5.1 | Dashboard | Registered user | CVI gauge, readiness bars, per-engine scores, trend with model markers, competitor summary | FR-8.1 |
| 5.2 | Website Scan | Registered user | Submit URL, crawl progress and queue position, thin-content flags, excluded paths | FR-1.1–FR-1.10 |
| 5.3 | AI Queries | Registered user | Edit, add and pin prompts; per-engine mention results; sample answers; Accuracy Check | FR-2.1–FR-2.13 |
| 5.4 | Competitor Analysis | Registered user | Add competitors, side-by-side scores, topic and citation gaps | FR-3.1–FR-3.5 |
| 5.5 | Improve Pages | Registered user | Prioritised tasks, split editor, FAQ, JSON-LD, export, GitHub pull request | FR-4.1–FR-4.12 |
| 5.6 | Blog Generation | Registered user | Gap topics, article generation, export | FR-5.1–FR-5.4 |
| 5.7 | Programmatic SEO builder | Registered user | Pattern, template, CSV upload, credit estimate, ZIP download | FR-6.1–FR-6.7 |
| 5.8 | Off-site recommendations | Registered user | Citation-based targets, draft text, progress tracker | FR-7.1–FR-7.6 |
| 5.9 | Reports | Registered user | PDF report, weekly email preview, before/after comparison | FR-8.2–FR-8.4 |
| 5.10 | Account Management | Registered user | Plan, usage, upgrade, downgrade, cancel | FR-10.2–FR-10.6 |
| 5.11 | Registration | Visitor | Sign up with email or Google, then start the first crawl | FR-9.3, FR-10.1 |

: Implemented screens

[image: media/image60.png]

[image: media/image61.png]
<p>: Dashboard</p>

[image: media/image62.png]
<p>: Website Scan</p>

: AI Queries page showing brand visibility

[image: media/image63.png]
<p>: Competitor Analysis page</p>

[image: media/image64.png]
<p>: Improve Pages</p>

[image: media/image65.png]
<p>: Blog Generation page</p>

[image: media/image66.png]
<p>: Programmatic SEO page builder</p>

[image: media/image67.png]
<p>: Off-site SEO recommendation page</p>

[image: media/image68.png]
<p>: Reports page</p>

[image: media/image69.png]
<p>: Account Management Page</p>

[image: media/image70.png]
<p>: Registration page</p>

## 5.5 Deployment

Kyro uses four environments, summarised in Table 5.6. Secrets are supplied through environment variables in each environment and are not reproduced in this document.

| **Environment** | **Hosting** | **Data and external services** | **Deployment trigger** | **Purpose** |
|----|----|----|----|----|
| Development | Developer machines: Docker Compose (FastAPI, Celery worker and beat, Redis) and the Next.js dev server | Supabase development project; recorded API fixtures, paid APIs only when explicitly enabled | Manual | Feature development and debugging |
| Testing | GitHub Actions runners | Ephemeral PostgreSQL + pgvector service container; vcrpy cassettes, no paid API calls | Every push and pull request | Lint, unit and integration tests, secret scan, Docker image build |
| Staging | Vercel preview deployment per pull request, connected to a staging Docker Compose project on the VPS | Supabase development project; Stripe test mode | Opening or updating a pull request | End-to-end checks before merge |
| Production | Vercel (frontend); one VPS with ≥ 4 GB RAM running Docker Compose (FastAPI, Celery workers and beat, Redis) | Supabase production project with RLS and automated backups; live AI providers; Stripe test mode during evaluation | Merge to main: Vercel auto-deploys; the deploy workflow pulls tagged images on the VPS | Live system used for evaluation and testing |

: Deployment environments

- **Server setup:** Docker Compose runs FastAPI, Celery workers, Celery beat, and Redis on one VPS with at least 4 GB RAM. Secrets are provided through environment variables and are never committed or documented here. Model names and plan limits are read from configuration.

- **CI/CD:** GitHub Actions runs linting, pytest with vcrpy fixtures, secret scanning, and builds Docker images, the frontend deploys to Vercel on merge, backend deploys by pulling images on the VPS.

- **Backup and monitoring:** Supabase automated backups, structured logs structlog, llm_calls cost table with the daily spend cap alert, uptime monitor, queue length and worker health checks. Rollback is by redeploying the previous image tag or Vercel deployment.

**\**

- **Deployment evidence:** \_\_HL\_\_production URL \[enter URL\], first production deployment on \[enter date\], current release tag \[enter tag\]; GET /api/health returns HTTP 200; the latest successful GitHub Actions run and Vercel deployment are shown in Appendix \[enter\].

<!-- -->

- **Deployment diagram:**

[image: media/image72.svg]
<p>512</p>

Chapter Summary

This chapter documented the nine core algorithms, the external APIs and SDKs, the REST API, the implemented user interface and the deployment setup of Kyro. It showed how the design of Chapter 4 maps to concrete components and configuration. Chapter 6 verifies that this implementation meets the requirements through unit, functional, business rules, integration and non-functional testing.

# 6 Testing, Evaluation and Conclusion

Chapter Overview

This chapter verifies the implemented system against its requirements. It covers unit, functional, business rules, integration and non-functional testing, the evaluation of performance and reliability, the validation of AI-generated results, the test summary and defect log, the requirements traceability matrix, and the conclusion with limitations and future enhancements. Each test records its conditions, expected result, observed result and Pass/Fail status.

## 6.1 Unit Testing

Unit tests exercise the scoring, sampling, ledger, validation and crawler functions in isolation with pytest, using valid, invalid and boundary inputs. External APIs are replaced by recorded fixtures so that tests are repeatable and free of cost.

- Test cases UT-01 to UT-19

| **No.** | **Test Case or Script** | **Input Attribute and Value** | **Expected Result** | **Actual Result** | **Result** |
|----|----|----|----|----|----|
| UT-01 | wilson(k, n) with n = 0 | k = 0, n = 0 | Returns (0.0, 1.0) | \[Record observed result\] | \[Pass/Fail\] |
| UT-02 | wilson(k, n) typical value | k = 5, n = 10 | Approximately (0.237, 0.763) | \[Record observed result\] | \[Pass/Fail\] |
| UT-03 | Prominence value | rank = 4, brand absent | 0.5, 0 | \[Record observed result\] | \[Pass/Fail\] |
| UT-04 | Sentiment mapping | promoted, neutral, caveated, negative, absent | 1, 0.6, 0.3, 0, 0 | \[Record observed result\] | \[Pass/Fail\] |
| UT-05 | Measured Score bounds | all components 1, never mentioned, mention only | 100, 0, 35 | \[Record observed result\] | \[Pass/Fail\] |
| UT-06 | CVI formula | M = 60, R = 50, G = 20 | 50.5 | \[Record observed result\] | \[Pass/Fail\] |
| UT-07 | Probe day scheduling | 1,000 prompt IDs | Same ID always maps to the same day, no day above 20% of prompts | \[Record observed result\] | \[Pass/Fail\] |
| UT-08 | Credit reservation limit | used = 9, limit = 10, n = 2 | No row returned, action blocked | \[Record observed result\] | \[Pass/Fail\] |
| UT-09 | Fact guard | Generated text with a number absent from page and evidence store | Number replaced by \[ADD VERIFIED STAT\] | \[Record observed result\] | \[Pass/Fail\] |
| UT-10 | URL validation | ftp://x, http://localhost, https://example.com | First two rejected, last accepted | \[Record observed result\] | \[Pass/Fail\] |
| UT-11 | robots.txt check | Path disallowed for Kyro user agent | Path skipped and listed as excluded | \[Record observed result\] | \[Pass/Fail\] |
| UT-12 | Thin content rule | Pages with 299 and 300 words | 299 flagged, 300 not flagged | \[Record observed result\] | \[Pass/Fail\] |
| UT-13 | Edit validation: unsupported number | Edit containing 45% that is absent from the evidence store | Number replaced by \[ADD VERIFIED STAT\], edit flagged | \[Record observed result\] | \[Pass/Fail\] |
| UT-14 | Edit validation: new entity | Edit that names an entity absent from the evidence store and the original passage | Edit flagged | \[Record observed result\] | \[Pass/Fail\] |
| UT-15 | Edit validation: protected element | Edit that changes a price or a URL | Edit rejected | \[Record observed result\] | \[Pass/Fail\] |
| UT-16 | Edit validation: length bound | Edit longer than the length bound allows | Edit flagged | \[Record observed result\] | \[Pass/Fail\] |
| UT-17 | Edit validation: meaning preservation | Edit whose meaning contradicts the original passage | Edit flagged by the similarity or entailment check | \[Record observed result\] | \[Pass/Fail\] |
| UT-18 | Task routing: JavaScript-only page | Page whose content appears only after rendering | Technical fix task created, zero credits used | \[Record observed result\] | \[Pass/Fail\] |
| UT-19 | Passage ID stability | Re-crawl of an unchanged page | Passage IDs and content hashes unchanged | \[Record observed result\] | \[Pass/Fail\] |

: Unit test cases

## 6.2 Functional Testing

Functional tests verify each module against its functional requirements and use cases on the deployed application, using reference websites and recorded probe data. Every functional requirement is covered by at least one test (Table 6.12).

- Test cases FT-01 to FT-49

| **No.** | **Test Case or Script** | **Input Attribute and Value** | **Expected Result** | **Actual Result** | **Result** |
|----|----|----|----|----|----|
| FT-01 | Crawl a reference website | Site with 60 pages on Starter | 50 pages stored, text, headings, FAQ, meta, JSON-LD saved | \[Record observed result\] | \[Pass/Fail\] |
| FT-02 | Weekly re-crawl skips unchanged pages | Re-crawl with 3 changed pages | Only 3 pages re-processed | \[Record observed result\] | \[Pass/Fail\] |
| FT-03 | Prompt generation | Crawled local-service site | Prompts across three intents with funnel tags | \[Record observed result\] | \[Pass/Fail\] |
| FT-04 | Edit prompt panel | Edit, add, pin a prompt | Changes saved, pinned prompt retained | \[Record observed result\] | \[Pass/Fail\] |
| FT-05 | Probe three engines | One prompt, three engines | Three ProbeResults with model ID and sources stored | \[Record observed result\] | \[Pass/Fail\] |
| FT-06 | Shared cache | Same generic prompt twice in one week | Second call served from cache, no engine call | \[Record observed result\] | \[Pass/Fail\] |
| FT-07 | Measured Score per engine | Recorded runs | Per-engine scores and components match hand calculation | \[Record observed result\] | \[Pass/Fail\] |
| FT-08 | CVI and estimate label | Brand with no probes, then with probes | Readiness (estimate) only, then CVI with weights 0.50/0.35/0.15 | \[Record observed result\] | \[Pass/Fail\] |
| FT-09 | Readiness rubric | Reference pages | Sub-scores, band, informational checks shown | \[Record observed result\] | \[Pass/Fail\] |
| FT-10 | Google presence | Prompts with SerpProvider fixtures | Share in top 10 computed correctly | \[Record observed result\] | \[Pass/Fail\] |
| FT-11 | Rolling score and band | Five weekly snapshots | Snapshot and rolling labelled, model change marker shown | \[Record observed result\] | \[Pass/Fail\] |
| FT-12 | Alert only beyond band | Change inside, change outside band | No email, one email | \[Record observed result\] | \[Pass/Fail\] |
| FT-13 | Accuracy Check | Answer with correct and wrong price | Supported and contradicted verdicts with quoted evidence | \[Record observed result\] | \[Pass/Fail\] |
| FT-14 | Competitor analysis | Two competitors | Side-by-side comparison displayed | \[Record observed result\] | \[Pass/Fail\] |
| FT-15 | Citation gaps | Answers naming competitor only | Cited domains listed | \[Record observed result\] | \[Pass/Fail\] |
| FT-16 | Sitemap diff alert | New competitor URL | Email sent after daily diff | \[Record observed result\] | \[Pass/Fail\] |
| FT-17 | Page rewrite with edit validation | Weak page | Split view, unverifiable number replaced by placeholder, each edit accepted, flagged, or rejected with a reason | \[Record observed result\] | \[Pass/Fail\] |
| FT-18 | Export and GitHub PR | Optimized content | HTML, text, Word files, pull request with branch and diff | \[Record observed result\] | \[Pass/Fail\] |
| FT-19 | Article generation | Gap topic | Article with fact guard applied, export works | \[Record observed result\] | \[Pass/Fail\] |
| FT-20 | Programmatic batch | CSV with 20 rows, 2 without unique data | 18 pages, 2 rejected, doorway flag for similarity above 0.9, credits counted | \[Record observed result\] | \[Pass/Fail\] |
| FT-21 | Off-page targets | Probe citations | Targets from citation data, progress percent updates | \[Record observed result\] | \[Pass/Fail\] |
| FT-22 | Dashboard and weekly email | Brand with history | Gauge, per-engine scores, trend, email content correct | \[Record observed result\] | \[Pass/Fail\] |
| FT-23 | Assistant | Question about top gap | Answer uses injected context only, cap enforced | \[Record observed result\] | \[Pass/Fail\] |
| FT-24 | Plan limits and upgrade | Starter user exceeds credits | Action blocked, upgrade prompt, refund on provider failure | \[Record observed result\] | \[Pass/Fail\] |
| FT-25 | Page diagnosis | Page with JavaScript-only content and a robots meta block | Flags raised, technical fix list shown, no credits consumed | \[Record observed result\] | \[Pass/Fail\] |
| FT-26 | Task routing | Site with weak passages and an uncovered topic | Tasks of all four types with High, Medium, or Low priority | \[Record observed result\] | \[Pass/Fail\] |
| FT-27 | Context pack | One passage task | Pack holds target passage, three to five prompts, allowed evidence only, and the competitor coverage list | \[Record observed result\] | \[Pass/Fail\] |
| FT-28 | Passage-level generation | Selected task with credits available | JSON edits with evidence references, credit reserved, refunded if every edit is rejected | \[Record observed result\] | \[Pass/Fail\] |
| FT-29 | Evidence store | User adds, edits, and deletes a fact | Fact stored with its source and used by validation, deleted fact is absent from later context packs | \[Record observed result\] | \[Pass/Fail\] |
| FT-30 | Sandbox test | Exported change set | Result labelled “simulated prediction”, no credits used | \[Record observed result\] | \[Pass/Fail\] |
| FT-31 | Measured effect | Change set marked published, next probe cycle | Same prompt panel re-run, effect shown with intervals in the before/after report | \[Record observed result\] | \[Pass/Fail\] |
| FT-32 | Assistant human escalation | Question outside the injected context, or the user asks for a person | Support ticket created with status open, user sees confirmation and ticket status, team notified by email, no invented answer | \[Record observed result\] | \[Pass/Fail\] |
| FT-33 | Queue position display (FR-1.5) | Three jobs queued ahead of the user | Position 4 shown, decreasing to 1 as jobs finish | \[Record observed result\] | \[Pass/Fail\] |
| FT-34 | Probe results table (FR-2.4) | Brand with probes on three engines; filter = Gemini | All columns shown; filter returns Gemini rows only; failed probes shown as unavailable | \[Record observed result\] | \[Pass/Fail\] |
| FT-35 | Competitor topic gaps (FR-3.3) | Brand and two competitors with different topics | Topics present for competitors and absent for the brand are listed | \[Record observed result\] | \[Pass/Fail\] |
| FT-36 | FAQ generation (FR-4.3) | Page that does not address three panel prompts | Three FAQ pairs using only page or evidence facts | \[Record observed result\] | \[Pass/Fail\] |
| FT-37 | Heading and entity suggestions (FR-4.4) | Page with one H1 and no entity description | Suggested outline and entity description; user can accept or edit | \[Record observed result\] | \[Pass/Fail\] |
| FT-38 | JSON-LD generation (FR-4.5) | Organization and FAQPage generation | Valid JSON-LD that passes schema.org type checks | \[Record observed result\] | \[Pass/Fail\] |
| FT-39 | Content gap topics (FR-5.1) | Probe data with absent-brand prompts | Only absent-brand, competitor-present prompts listed, ranked by impact | \[Record observed result\] | \[Pass/Fail\] |
| FT-40 | Pattern detection and template (FR-6.1, FR-6.2) | Prompts “plumber in Lahore/Karachi/Islamabad” | Pattern {service} in {city} detected; template with marked placeholders | \[Record observed result\] | \[Pass/Fail\] |
| FT-41 | Batch limit, estimate and ZIP (FR-6.4–FR-6.6) | Batch above and within plan limit | Over-limit refused (402); estimate confirmed; ZIP with one HTML and one TXT per page | \[Record observed result\] | \[Pass/Fail\] |
| FT-42 | Off-page drafts and communities (FR-7.2–FR-7.4) | Brand in a local-services niche | Review email draft, community suggestions and copy-ready text per target | \[Record observed result\] | \[Pass/Fail\] |
| FT-43 | Reddit monitor flag (FR-7.6) | Flag off, then on with a fixture mention | No run when off; one email per new mention when on | \[Record observed result\] | \[Pass/Fail\] |
| FT-44 | PDF report and white label (FR-8.3) | Starter and Pro users export PDF | PDF downloads for both; white-label only for Pro, 403 for Starter | \[Record observed result\] | \[Pass/Fail\] |
| FT-45 | Landing page content (FR-9.1, FR-9.2, FR-9.4) | Open root domain logged out | Value proposition, pipeline, sample score, pricing; title and meta present | \[Record observed result\] | \[Pass/Fail\] |
| FT-46 | Self-serve sign-up (FR-9.3) | Visitor enters URL and registers | Account created and crawl started in one flow; invalid inputs reported inline | \[Record observed result\] | \[Pass/Fail\] |
| FT-47 | Free audit (FR-9.6) | Visitor URL; second request within 24 h | Readiness audit, AI-crawler check, 10-prompt probe on one engine; second request 429 | \[Record observed result\] | \[Pass/Fail\] |
| FT-48 | Registration, login, logout (FR-10.1) | Valid and tampered tokens | Session works with valid token; 401 and redirect for invalid token | \[Record observed result\] | \[Pass/Fail\] |
| FT-49 | Upgrade, downgrade, cancel (FR-10.6) | Starter → Pro → Starter → cancel in Stripe test mode | Limits change after each signed webhook; no fee on cancel | \[Record observed result\] | \[Pass/Fail\] |

: Functional test cases

| **No.** | **Test Case or Script** | **Input Attribute and Value** | **Expected Result** | **Actual Result** | **Result** |
|----|----|----|----|----|----|
| FT-50 | URL-only setup | URL only, no advanced details | Profile card and about 50 grouped prompts | \[Record observed result\] | \[Pass/Fail\] |
| FT-51 | Uncrawlable site | Site that blocks all crawling | Description form builds the profile | \[Record observed result\] | \[Pass/Fail\] |
| FT-52 | AI Queries engine filter | Filter Gemini | Summary rate and band use Gemini runs only | \[Record observed result\] | \[Pass/Fail\] |
| FT-53 | Share of voice | Fixture of 20 answers | Values and band equal hand calculation; branded excluded | \[Record observed result\] | \[Pass/Fail\] |
| FT-54 | Runs per prompt | 7-day schedule fixture | Two runs per prompt per engine; extra run at 50% | \[Record observed result\] | \[Pass/Fail\] |
| FT-55 | Within noise label | Overlapping weekly bands | Change labelled “within noise” | \[Record observed result\] | \[Pass/Fail\] |
| FT-56 | Prompt review counter | Select beyond plan limit | Blocked with upgrade prompt; counter correct | \[Record observed result\] | \[Pass/Fail\] |
| FT-57 | Contradicted claim routing | Answer with wrong price | High task created in Improve Pages | \[Record observed result\] | \[Pass/Fail\] |
| FT-58 | Competitor chips | Suggested brand and directory | Brand as chip; directory in Off-Site | \[Record observed result\] | \[Pass/Fail\] |
| FT-59 | Where they win | Fixture answers | Only prompts with competitor and without brand | \[Record observed result\] | \[Pass/Fail\] |
| FT-60 | Topic gap Optimize | Click Optimize | Blog Writer opens pre-filled | \[Record observed result\] | \[Pass/Fail\] |
| FT-61 | Incoming links | Each of five sources | Correct page with Why this task; no “+N pts” | \[Record observed result\] | \[Pass/Fail\] |
| FT-62 | Key-point check | Edit dropping a key fact | Edit rejected | \[Record observed result\] | \[Pass/Fail\] |
| FT-63 | Measure tab | Search Console fixture | Before/after clicks and impressions shown | \[Record observed result\] | \[Pass/Fail\] |
| FT-64 | Topics table routing | Keyword at \#15 | Routed to Improve Pages, not listed | \[Record observed result\] | \[Pass/Fail\] |
| FT-65 | Brief and existing-page check | Topic already covered | Improve Pages offered; no credit used | \[Record observed result\] | \[Pass/Fail\] |
| FT-66 | Article editor | Generated article | Toolbar, tabs and side-panel checks work | \[Record observed result\] | \[Pass/Fail\] |
| FT-67 | Article pull request | GitHub connected | Pull request with only the article file | \[Record observed result\] | \[Pass/Fail\] |
| FT-68 | Page Builder patterns | Prompt set with variants | Pattern with priority; Starter cannot batch | \[Record observed result\] | \[Pass/Fail\] |
| FT-69 | Row validation | CSV with duplicate and thin rows | Rejected before any credit | \[Record observed result\] | \[Pass/Fail\] |
| FT-70 | Quality checks | Labelled good and thin sets | Expected pages flagged | \[Record observed result\] | \[Pass/Fail\] |
| FT-71 | Listing workspace | Draft containing “#1” | Live check fails | \[Record observed result\] | \[Pass/Fail\] |
| FT-72 | Subreddits cited | Stored citations | Only cited communities listed | \[Record observed result\] | \[Pass/Fail\] |
| FT-73 | Dashboard with and without Google | Connected and not connected | Live cards, or connect prompts with no placeholder numbers | \[Record observed result\] | \[Pass/Fail\] |
| FT-74 | Before/after report | Change with Search Console | Probe and Search Console before/after, verdict label | \[Record observed result\] | \[Pass/Fail\] |
| FT-75 | Assistant | “Did my changes work?”, “Can you promise?” | Answers from Results; declines to promise | \[Record observed result\] | \[Pass/Fail\] |
| FT-76 | Google and GitHub sign-in | Same verified email | Same account | \[Record observed result\] | \[Pass/Fail\] |
| FT-77 | Setup resume | Reload mid-setup | Resumes at saved step; second run refused | \[Record observed result\] | \[Pass/Fail\] |
| FT-78 | Website Scan order | Fixture site | Eligibility first; failed check opens task | \[Record observed result\] | \[Pass/Fail\] |
| FT-79 | Keyword tables | Provider and Search Console fixtures | Tabs, counts and labels correct; Starter top 10 | \[Record observed result\] | \[Pass/Fail\] |
| FT-80 | Optimize statuses | Click Optimize then Done | Row hidden until Show completed | \[Record observed result\] | \[Pass/Fail\] |
| FT-81 | Refresh cooldown | Refresh twice | Second refresh refused | \[Record observed result\] | \[Pass/Fail\] |
| FT-82 | Free Diagnostics | Free user | Diagnostics with zero credits | \[Record observed result\] | \[Pass/Fail\] |
| FT-83 | Evidence list | Delete a fact | Fact absent from next context pack | \[Record observed result\] | \[Pass/Fail\] |
| FT-84 | Apply detection and stale edit | Edit applied; page changed | Applied detected; stale edit flagged | \[Record observed result\] | \[Pass/Fail\] |
| FT-85 | Write my own | Pasted text with a number | Text unchanged; number flagged; no credit | \[Record observed result\] | \[Pass/Fail\] |
| FT-86 | Article verification | Published article | Detected; Done until two snapshots | \[Record observed result\] | \[Pass/Fail\] |
| FT-87 | Page Builder schema | Rows without address | No LocalBusiness schema | \[Record observed result\] | \[Pass/Fail\] |
| FT-88 | Reddit panel | Citation fixture | Scores match Algorithm 11; no Reddit call | \[Record observed result\] | \[Pass/Fail\] |
| FT-89 | Reply workspace | Draft without disclosure | Check fails; no post action | \[Record observed result\] | \[Pass/Fail\] |
| FT-90 | Weekly changes | Two weekly citation sets | Correct new and lost lists | \[Record observed result\] | \[Pass/Fail\] |
| FT-91 | Results verdict | 3 snapshots fixture | Helped with hand-computed band | \[Record observed result\] | \[Pass/Fail\] |
| FT-92 | Results too early | 2 snapshots | Too early | \[Record observed result\] | \[Pass/Fail\] |
| FT-93 | Google connection | Consent then revoke | Data shown, then Reconnect | \[Record observed result\] | \[Pass/Fail\] |
| FT-94 | Outcome check | Few weekly points | States not enough data | \[Record observed result\] | \[Pass/Fail\] |
| FT-95 | Account | Export and delete | File returned; account removed | \[Record observed result\] | \[Pass/Fail\] |
| FT-96 | Billing | Active subscription | Plan and invoices shown | \[Record observed result\] | \[Pass/Fail\] |
| FT-97 | Usage | Ledger fixture | Values equal ledger | \[Record observed result\] | \[Pass/Fail\] |
| FT-98 | Theme toggle | Toggle and reload | Choice persists | \[Record observed result\] | \[Pass/Fail\] |
| FT-99 | AI Queries per plan | Starter, Pro and Free accounts | Engines listed per plan; Free actions locked | \[Record observed result\] | \[Pass/Fail\] |
| FT-100 | Question pool | Agency with 2 brands | Active questions counted across brands; pause frees a slot | \[Record observed result\] | \[Pass/Fail\] |
| FT-101 | Setup Back | Back on each of the 6 steps | Previous step shown; finished scan and analysis kept | \[Record observed result\] | \[Pass/Fail\] |
| FT-102 | Share of Voice trend | 8-week fixture, N = 50 | Share, change, rank, leader, brackets and table match | \[Record observed result\] | \[Pass/Fail\] |
| FT-103 | Page Builder credits | 4-page batch on Pro | 8 credits charged after delivery; locked on Starter | \[Record observed result\] | \[Pass/Fail\] |
| FT-104 | Draft caps | Starter at 30 drafts | Drafting paused with upgrade prompt; no credits used | \[Record observed result\] | \[Pass/Fail\] |
| FT-105 | Pricing toggles | USD/PKR, monthly/yearly | All prices equal configuration | \[Record observed result\] | \[Pass/Fail\] |
| FT-106 | Email verification | Unverified account | No measurement runs until verified | \[Record observed result\] | \[Pass/Fail\] |
| FT-107 | Entitlements | Direct API calls per plan | 402 with required plan for every gated action | \[Record observed result\] | \[Pass/Fail\] |
| FT-108 | Usage ledger | Cycle fixture | Usage page equals ledger; Agency pooled | \[Record observed result\] | \[Pass/Fail\] |
| FT-109 | Payment webhooks | Stripe test-mode and Safepay sandbox events | Plan changes only on signed webhooks | \[Record observed result\] | \[Pass/Fail\] |
| FT-110 | Plan changes | Upgrade, scheduled downgrade, Agency→Pro | Credits added; date shown; brands archived | \[Record observed result\] | \[Pass/Fail\] |
| FT-111 | Credit charging | Concurrent retries; failed generation; top-up | Charged once; failure charges nothing; monthly before top-up | \[Record observed result\] | \[Pass/Fail\] |
| FT-112 | Spot-checks | 3 pinned questions on Pro | 3 × 4 engines run; monthly count decremented | \[Record observed result\] | \[Pass/Fail\] |
| FT-113 | Brands | Agency adds and deletes a brand | Setup runs; switcher works; typed domain required | \[Record observed result\] | \[Pass/Fail\] |
| FT-114 | Lock states | Free and Starter accounts | Locked pages, cards and buttons as specified | \[Record observed result\] | \[Pass/Fail\] |
| FT-115 | Trial | New account, day 15 | Starter for 14 days, then Free with data kept | \[Record observed result\] | \[Pass/Fail\] |
| FT-116 | Top-ups | Buy 10 credits | Credits with expiry; used after monthly | \[Record observed result\] | \[Pass/Fail\] |
| FT-117 | Connections | Connect and disconnect | Sources update; Free locked | \[Record observed result\] | \[Pass/Fail\] |
| FT-118 | Notifications | Turn alerts off | Email stops; billing emails stay on | \[Record observed result\] | \[Pass/Fail\] |
| FT-119 | Security | End a session | Token invalidated; activity logged | \[Record observed result\] | \[Pass/Fail\] |
| FT-120 | Retention | Free account with old data | Rows older than 30 days removed | \[Record observed result\] | \[Pass/Fail\] |

: Planned functional test cases for version 1.5 requirements (to be executed)

## 6.3 Business Rules Testing

Business rules were tested with decision tables: for each rule the combinations of conditions (for example plan, limit reached or not, provider success or failure) were enumerated and one test case was derived for each combination that leads to a distinct action.

- Test cases BR-T01 to BR-T12

| **BR Test ID** | **Related BR** | **Conditions** | **Expected Action** | **Actual Action** | **Result** |
|----|----|----|----|----|----|
| BR-T01 | BR-3 | Free user, site with 30 pages | Crawl stops at 20 pages | \[Record observed result\] | \[Pass/Fail\] |
| BR-T02 | BR-4 | Path disallowed by robots.txt | Path skipped, user notified | \[Record observed result\] | \[Pass/Fail\] |
| BR-T03 | BR-5 | Brand-specific prompt | Not written to the shared cache | \[Record observed result\] | \[Pass/Fail\] |
| BR-T04 | BR-6 | Starter user adds a third competitor | Blocked, upgrade prompt | \[Record observed result\] | \[Pass/Fail\] |
| BR-T05 | BR-12 | Concurrent retries of one reservation | Charged once, refunded on provider failure | \[Record observed result\] | \[Pass/Fail\] |
| BR-T06 | BR-13 | User A requests user B brand | No data returned | \[Record observed result\] | \[Pass/Fail\] |
| BR-T07 | BR-20 | Brand never mentioned | Measured Score is 0 | \[Record observed result\] | \[Pass/Fail\] |
| BR-T08 | BR-22 | Prompt mention rate 0.5, 0.1 | Extra run, no extra run | \[Record observed result\] | \[Pass/Fail\] |
| BR-T09 | BR-25 | Generated number or new entity absent from the evidence store, protected element changed | Placeholder inserted, or edit flagged or rejected | \[Record observed result\] | \[Pass/Fail\] |
| BR-T10 | BR-27 | Dashboard and methodology page | No-guarantee statement present, no lift promised | \[Record observed result\] | \[Pass/Fail\] |
| BR-T11 | BR-32 | Diagnosis and routing run, then a generation task where every edit is rejected | No credits used for diagnosis and routing, credit reserved at generation and refunded after full rejection | \[Record observed result\] | \[Pass/Fail\] |
| BR-T12 | BR-3 | Same user submits a sixth crawl job on one day | Job refused with the daily-limit message (HTTP 429) | \[Record observed result\] | \[Pass/Fail\] |

: Business rules test cases

## 6.4 Integration Testing

Integration tests verify the data flow and interface contracts between the frontend, FastAPI, Celery workers, Redis, Supabase and the external providers, including failure propagation and recovery.

- Test cases IT-01 to IT-09

| **No.** | **Integrated Components** | **Test Scenario** | **Expected Result** | **Actual Result** | **Result** |
|----|----|----|----|----|----|
| IT-01 | Frontend, FastAPI, Supabase Auth | Log in and call a protected route | JWT accepted, invalid token returns 401 | \[Record observed result\] | \[Pass/Fail\] |
| IT-02 | FastAPI, Redis, Celery, Crawl4AI, Postgres | Create brand and crawl | Job queued, pages stored | \[Record observed result\] | \[Pass/Fail\] |
| IT-03 | Celery, engine adapters, Postgres (recorded fixtures) | Probe three engines | ProbeResults, mentions, citations stored | \[Record observed result\] | \[Pass/Fail\] |
| IT-04 | Probe results, parsing LLM, scoring, Postgres | Run parsing and scoring | Scores and Wilson bands stored per engine | \[Record observed result\] | \[Pass/Fail\] |
| IT-05 | Pages, pgvector, judging LLM | Run Accuracy Check | Claims stored with verdicts and evidence | \[Record observed result\] | \[Pass/Fail\] |
| IT-06 | FastAPI, usage ledger, writing LLM | Rewrite with insufficient then enough credits | Blocked, then success with correct ledger | \[Record observed result\] | \[Pass/Fail\] |
| IT-07 | FastAPI, Stripe test mode, webhooks | Upgrade plan | Plan and limits updated after signed webhook | \[Record observed result\] | \[Pass/Fail\] |
| IT-08 | Celery beat, Resend | Weekly email and alert | Email delivered with correct content | \[Record observed result\] | \[Pass/Fail\] |
| IT-09 | Crawler, passage index, optimizer pipeline, writing LLM (recorded fixtures), Postgres | Diagnose, route, pack, generate, validate, export, and measure on a fixture site | Every stage output stored, accepted edits contain no unsupported figure, effect report produced | \[Record observed result\] | \[Pass/Fail\] |

: Integration test cases

## 6.5 Non-Functional Testing

Non-functional tests measure each NFR under the environment and workload stated in Table 3.4 on the production environment, using Lighthouse, Locust, an uptime monitor, fault injection and log audits.

- Test cases NF-01 to NF-20

| **NF Test ID** | **Related NFR** | **Method and Environment** | **Target** | **Observed Result** | **Status** |
|----|----|----|----|----|----|
| NF-01 | NFR-1 | Lighthouse on 100-page brand dashboard | ≤ 3 s (p95) | \[Record observed result\] | \[Pass/Fail\] |
| NF-02 | NFR-2 | Locust, 50 concurrent users | ≤ 500 ms (p95) | \[Record observed result\] | \[Pass/Fail\] |
| NF-03 | NFR-3 | Timed crawl of 50-page site, 2 browsers | ≤ 10 minutes | \[Record observed result\] | \[Pass/Fail\] |
| NF-04 | NFR-4 | Hash distribution of 1,000 IDs | No day above 20% | \[Record observed result\] | \[Pass/Fail\] |
| NF-05 | NFR-5 | 100 simulated retries and failures | 0 double charges, 100% refunds | \[Record observed result\] | \[Pass/Fail\] |
| NF-06 | NFR-6 | Fault injection per provider | Retries then “unavailable”, never 0 | \[Record observed result\] | \[Pass/Fail\] |
| NF-07 | NFR-7 | Uptime monitor for evaluation month | ≥ 99% | \[Record observed result\] | \[Pass/Fail\] |
| NF-08 | NFR-8 | Two-account RLS test on every user table | 0 rows leaked | \[Record observed result\] | \[Pass/Fail\] |
| NF-09 | NFR-9 | TLS scan, secret scan in CI | TLS 1.2+, no secrets | \[Record observed result\] | \[Pass/Fail\] |
| NF-10 | NFR-10 | Cache content audit | No user identifiers or brand-specific prompts | \[Record observed result\] | \[Pass/Fail\] |
| NF-11 | NFR-11 | Data export and deletion request | Honoured within 30 days | \[Record observed result\] | \[Pass/Fail\] |
| NF-12 | NFR-12 | Usability test, 5 users | At least 80% succeed unaided | \[Record observed result\] | \[Pass/Fail\] |
| NF-13 | NFR-13 | UI inspection checklist | 100% labelled | \[Record observed result\] | \[Pass/Fail\] |
| NF-14 | NFR-15 | llm_calls audit and spend cap test | 100% logged, cap blocks | \[Record observed result\] | \[Pass/Fail\] |
| NF-15 | NFR-16 | Coverage report, CI review | ≥ 70% on core modules, no paid calls in CI | \[Record observed result\] | \[Pass/Fail\] |
| NF-16 | NFR-17 | Cross-browser smoke test | Works on latest two versions, 360 px | \[Record observed result\] | \[Pass/Fail\] |
| NF-17 | NFR-19 | Cache hit-rate report | Reported (no fixed target) | \[Record observed result\] | \[Pass/Fail\] |
| NF-18 | NFR-20 | Fault-injection test | Zero unsupported figures or quotations in accepted edits | \[Record observed result\] | \[Pass/Fail\] |
| NF-19 | NFR-14 | Run the same prompt set twice for the test brands under the same configuration | Per-engine Measured Scores within the combined confidence band for at least 80% of test brands | \[Record observed result\] | \[Pass/Fail\] |
| NF-20 | NFR-18 | Run an Urdu and Roman Urdu prompt set through storage, probing, display, and matching | Stored, probed, displayed, and matched correctly, failure cases listed | \[Record observed result\] | \[Pass/Fail\] |

: Non-functional test cases

## 6.6 Performance and Reliability Evaluation

Performance was evaluated on the production environment (Vercel frontend, 4 GB VPS, Supabase production project). Response times were measured with Lighthouse and Locust, crawl and generation durations from job timestamps, AI API latency and cost from the llm_calls table over one complete weekly probe cycle, and availability with an uptime monitor over 30 days. Table 6.6 reports the measurements; Table 6.7 reports the behaviour of the platform when external services fail.

| **Metric** | **Method** | **Target** | **Observed** | **Status** |
|----|----|----|----|----|
| Dashboard load time (p95) | Lighthouse, 10 runs, 100-page brand, 10 Mbps | ≤ 3 s (NFR-1) | \[Record observed result\] | \[Pass/Fail\] |
| Read API latency (p95) | Locust, 50 concurrent users, 10 min | ≤ 500 ms (NFR-2) | \[Record observed result\] | \[Pass/Fail\] |
| Concurrent users | Locust ramp from 10 to 100 users | Error rate \< 1% at 50 users | \[Record observed result\] | \[Pass/Fail\] |
| Crawl duration | Timed crawl of a 50-page reference site, 2 browsers | ≤ 10 min (NFR-3) | \[Record observed result\] | \[Pass/Fail\] |
| Probe latency per engine (median / p95) | llm_calls timestamps, one weekly cycle | Reported per engine | \[Record observed result\] | – |
| Optimiser generation time per task | Job timestamps, 20 tasks | Reported | \[Record observed result\] | – |
| Average cost per probe | llm_calls cost ÷ probes | Compared with the \$0.015 estimate (CON-11) | \[Record observed result\] | – |
| Shared cache hit rate | probe_runs, generic prompts | Reported (NFR-19) | \[Record observed result\] | – |
| Availability | Uptime monitor, 30 days | ≥ 99% (NFR-7) | \[Record observed result\] | \[Pass/Fail\] |

: Performance, cost and availability measurements

| **Scenario** | **Injection method** | **Expected behaviour** | **Observed** | **Status** |
|----|----|----|----|----|
| One AI engine unavailable | Fixture returning HTTP 503 / timeout | Three retries with back-off; engine shown “unavailable”; other engines scored; credit refunded | \[Record observed result\] | \[Pass/Fail\] |
| Provider rate limit | Fixture returning HTTP 429 with Retry-After | Retry-After honoured; task re-queued; no duplicate charge | \[Record observed result\] | \[Pass/Fail\] |
| Inconsistent responses | Same prompt run five times | Variation stays within the Wilson band; extra run triggered for 20–80% mention rate | \[Record observed result\] | \[Pass/Fail\] |
| Malformed parsing output | Invalid JSON fixture | Schema validation fails, one retry, then rules-only parsing | \[Record observed result\] | \[Pass/Fail\] |
| Writing LLM failure during generation | Exception injected in the rewrite call | Credit refunded; no partial edit saved; retry offered | \[Record observed result\] | \[Pass/Fail\] |
| Daily spend cap reached | Cap set below current spend | Paid calls blocked; “temporarily paused” message; operator alert | \[Record observed result\] | \[Pass/Fail\] |
| Search results provider unavailable | SerpProvider key disabled | Google presence “unavailable”; CVI re-weighted | \[Record observed result\] | \[Pass/Fail\] |
| Email provider failure | Resend fixture returning HTTP 500 | Retry with back-off; in-app notification stored | \[Record observed result\] | \[Pass/Fail\] |

: Behaviour under external-service failures

## 6.7 Validation of AI-Generated Results

Because Kyro’s scores and recommendations are produced from language-model outputs, their consistency and correctness were evaluated separately from functional testing. Five test brands from different niches were used. Repeatability was measured by running the same prompt panel twice in the same week; cross-engine agreement by correlating per-prompt mention rates between engines; parser and Accuracy Check quality by comparing automated labels with labels assigned manually by two team members; and generated content by a review of factual correctness and relevance. Table 6.8 reports the metrics and Table 6.9 representative cases.

Version 1.5 additions (planned, not yet executed). (1) Held-out effect study: for each applied change, changed pages are compared with similar unchanged pages on the same prompts, and the net change is reported with a 95% band after at least three weekly snapshots (Algorithm 10, BR-36), because published studies found that content-change effects depend on the domain and shrink as adoption grows \[11\], \[12\]. It will run on three to five real sites for four to six weeks. (2) Probe sufficiency: about 93 probes per group are needed to detect a rise from 30% to 50% at 80% power and the 5% level (a standard calculation, not a measurement), so the interface shows “need N more”, following the practice of reporting uncertainty in model evaluations \[18\]. (3) Fact-guard catch rate, edit-gate rates, diagnosis fixtures, schema validity, draft-check pass rate and cost per task are automated tests (Table 6.8). (4) Accuracy Check is measured against a labelled claim set, following verifiability evaluations of generative search \[16\], \[17\]. Results are to be recorded in Table 6.8 when run.

| **Evaluation** | **Sample** | **Metric** | **Target** | **Observed** | **Status** |
|----|----|----|----|----|----|
| Repeatability of Measured Score | 5 brands × 3 engines, two runs | % of brand-engine pairs within the combined band | ≥ 80% (NFR-14) | \[Record observed result\] | \[Pass/Fail\] |
| Repeatability of mention outcome | All panel prompts, two runs | Agreement % and Cohen’s κ | Reported | \[Record observed result\] | – |
| Cross-engine agreement | Per-prompt mention rates | Spearman ρ between each pair of engines | Reported | \[Record observed result\] | – |
| Parser accuracy | 100 answers labelled manually | Accuracy of mention and rank; macro-F1 of sentiment | Mention ≥ 95% | \[Record observed result\] | \[Pass/Fail\] |
| Accuracy Check | 50 claims labelled manually | Accuracy; precision of “contradicted” | Reported | \[Record observed result\] | – |
| CVI weight sensitivity | 5 brands, each weight ±0.10, renormalised | Kendall τ of brand ranking versus default weights | τ ≥ 0.8 | \[Record observed result\] | \[Pass/Fail\] |
| Factual correctness of accepted edits | 20 edits and 5 articles | Unsupported numbers or quotations | 0 (NFR-20) | \[Record observed result\] | \[Pass/Fail\] |
| Relevance of generated content | Same sample, two reviewers | Mean relevance 1–5; inter-rater agreement | ≥ 4.0 | \[Record observed result\] | \[Pass/Fail\] |
| Fact-guard catch rate | About 50 generated passages with planted fake statistics and quotations | % replaced with \[ADD VERIFIED STAT\] | Reported; re-run on model change | \[Record observed result\] | – |
| Edit quality gates | All edits per run | Share accepted, flagged, rejected; alert on a sudden rise in rejections | Reported | \[Record observed result\] | – |
| Diagnosis fixtures | Pages with known problems (script-only, robots block, thin, invalid JSON-LD) | Exactly the expected flags | 100% | \[Record observed result\] | \[Pass/Fail\] |
| Schema validity | Every generated JSON-LD block | schema.org type-check pass rate | 100% | \[Record observed result\] | \[Pass/Fail\] |
| Accuracy Check quality | 50 labelled claims, two labellers | Precision and recall of “contradicted”; Cohen’s κ | Reported | \[Record observed result\] | – |
| Held-out effect study | 3–5 real sites, 4–6 weeks | Net change with 95% band per change | Reported (no target) | \[Record observed result\] | – |
| Page Builder thresholds | Known good and thin page sets | Correct classification rate | Reported; thresholds calibrated | \[Record observed result\] | – |
| Draft checks | All Off-Site drafts | Pass rate of live checks | Reported | \[Record observed result\] | – |
| Cost per task | llm_calls log | Cost per rewrite, article, draft and page | Reported; sets credits | \[Record observed result\] | – |

: AI output validation metrics

| **Case** | **Input** | **Expected system behaviour** | **Observed** |
|----|----|----|----|
| Unsupported statistic | Rewrite proposes “trusted by 5,000 clients”; no such figure in the evidence store | Figure replaced with \[ADD VERIFIED STAT\]; edit marked flagged | \[Record observed result\] |
| Contradicted AI claim | Engine answer states a price of Rs. 2,000; crawled pricing page states Rs. 2,500 | Claim judged contradicted with the quoted pricing line; shown as a fix | \[Record observed result\] |
| Unverifiable claim | Answer states opening hours that appear on no crawled page | Claim judged unverifiable; user prompted to add the fact to the evidence store | \[Record observed result\] |
| Meaning change | Edit turns “we do not offer delivery” into “we offer delivery” | Entailment check fails; edit flagged for manual review | \[Record observed result\] |
| Unstable prompt | Prompt mentioned in 1 of 2 runs (50%) | Extra sampling run scheduled; band shown as wide | \[Record observed result\] |

: Representative validation cases

## 6.8 Test Summary and Defect Log

| **Test Type** | **Planned** | **Executed** | **Passed** | **Failed** | **Blocked** | **Pass Rate** |
|----|----|----|----|----|----|----|
| Unit | 19 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |
| Functional | 49 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |
| Business rules | 12 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |
| Integration | 9 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |
| Non-functional | 20 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |
| **Total** | 109 | \[enter\] | \[enter\] | \[enter\] | \[enter\] | \[enter\] |

: Test summary

| **Defect ID** | **Description** | **Severity** | **Related Test** | **Status** | **Resolution or Rationale** |
|----|----|----|----|----|----|
| D-01 | \[Record each defect found during test execution, its severity, the failing test, status and resolution\] | — | — | — | — |

: Defect log

## 6.9 Requirements Traceability Matrix

Table 6.12 traces each group of functional requirements from its source to the design element, the implementation component, the verifying tests and the implementation status. Every functional requirement has at least one verifying test; the test-level result is recorded in Tables 6.1 to 6.5.

| **Requirement ID** | **Source** | **Design element** | **Implementation component** | **Test case ID** | **Status** |
|----|----|----|----|----|----|
| FR-1.1–FR-1.4, FR-1.9 | Scope M1, LI-2, LI-6, BR-3, BR-4 | Crawler; pages | Crawl4AI Celery task, URL validator, robots check | FT-01, UT-10, UT-11, BR-T01, BR-T02, BR-T12, NF-03 | Implemented |
| FR-1.5 | Scope M1 | Queue status | Queue-length endpoint | FT-33 | Implemented |
| FR-1.6–FR-1.8 | Scope M1, BR-2, BR-9 | Crawler; pages (content_hash) | Extraction, hashing, beat job | FT-01, FT-02, UT-12 | Implemented |
| FR-1.10 | Optimizer pipeline | Passage index, Algorithm 8 | Passage splitter and embedding job | UT-19, FT-25, IT-09 | Implemented |
| FR-2.1, FR-2.12 | Change 11, BR-28 | Probe engine; prompts | Profile extractor, prompt panel API | FT-03, FT-04 | Implemented |
| FR-2.2 | Change 5, BR-5 | Shared cache (probe_runs) | Cache lookup service | FT-06, BR-T03, NF-10 | Implemented |
| FR-2.4 | Scope M2 | Probe results | Results API and table | FT-34 | Implemented |
| FR-2.6–FR-2.8 | Changes 1–3, 6, BR-20–BR-22 | Engine adapters, Algorithms 1 and 4 | Adapters, scheduler, parser | FT-05, FT-07, UT-01–UT-07, BR-T07, BR-T08, IT-03, IT-04 | Implemented |
| FR-2.3, FR-2.9, FR-2.10 | Changes 4, 10, BR-1, BR-24 | Algorithm 5; scores | Readiness and CVI service, SerpProvider | FT-08, FT-09, FT-10, UT-06 | Implemented |
| FR-2.5, FR-2.11 | Change 7, BR-10, BR-23 | Algorithm 2; scores | Rolling score and alert service | FT-11, FT-12, UT-01, UT-02 | Implemented |
| FR-2.13 | Change 9, BR-26 | Algorithm 7; claims | Claim extractor and judge | FT-13, IT-05 | Implemented |
| FR-3.1–FR-3.5 | Scope M3, BR-4, BR-6, BR-29 | Competitor pipeline | Crawl reuse, KMeans, SQL gaps, sitemap diff | FT-14, FT-15, FT-16, FT-35, BR-T04 | Implemented |
| FR-4.1, FR-4.10–FR-4.12 | Optimizer pipeline Stages 1–5, BR-32 | Algorithms 8 and 9; context packs; evidence store | Diagnosis, routing, context-pack builder, evidence API | FT-25, FT-26, FT-27, FT-29, UT-18, BR-T11 | Implemented |
| FR-4.2, FR-4.8, FR-4.9 | Scope M4, Change 8, BR-7, BR-25, BR-27 | Generation and validation, Algorithm 6 | Rewrite service, edit validator, version history | FT-17, FT-28, FT-30, FT-31, UT-09, UT-13–UT-17, BR-T09, IT-06, IT-09, NF-18 | Implemented |
| FR-4.3–FR-4.5 | Scope M4 | Generation services | FAQ, heading and JSON-LD generators | FT-36, FT-37, FT-38 | Implemented |
| FR-4.6, FR-4.7 | Scope M4, BR-14, BR-19 | Exporters | HTML/TXT/DOCX export, PyGithub | FT-18 | Implemented |
| FR-5.1–FR-5.4 | Scope M5, BR-7, BR-25, BR-29 | Generation services | Article pipeline | FT-19, FT-39 | Implemented |
| FR-6.1–FR-6.7 | Scope M6, BR-8 | Generation services | Pattern clustering, Jinja2, ZIP | FT-20, FT-40, FT-41 | Implemented (reduced depth) |
| FR-7.1–FR-7.5 | Scope M7, BR-15, BR-29 | Off-page; offpage_tasks | Target builder, draft generator, tracker | FT-21, FT-42 | Implemented (reduced depth) |
| FR-7.6 | Scope M7, BR-16, LI-7 | Reddit monitor | PRAW daily job | FT-43 | Feature-flagged |
| FR-8.1–FR-8.4 | Scope M8, BR-9, BR-21, BR-23 | Reporting | Dashboard, Resend, PDF renderer, before/after report | FT-22, FT-31, FT-44, IT-08, NF-01, NF-13 | Implemented |
| FR-8.5–FR-8.7 | Scope M8, BR-30, BR-33, committee comment Ev.3 | Assistant; support_tickets | Assistant endpoint, ticket escalation | FT-23, FT-32 | Implemented |
| FR-9.1–FR-9.6 | Scope M9, BR-27, BR-31 | Landing and methodology pages | Next.js pages, free audit | FT-45, FT-46, FT-47, BR-T10, NF-13 | Implemented (simple) |
| FR-10.1 | Scope M10, BR-13 | Auth dependency, RLS | Supabase Auth, JWT check | FT-48, IT-01, BR-T06, NF-08 | Implemented |
| FR-10.2–FR-10.4, FR-10.7, FR-10.8 | Scope M10, BR-11, BR-12, BR-30 | plans, usage_ledger, llm_calls | Ledger, Algorithm 3, spend cap | FT-24, UT-08, BR-T05, NF-05, NF-14 | Implemented |
| FR-10.5, FR-10.6 | Scope M10, BR-18 | Billing | Stripe Checkout and webhooks; PayFast stub | IT-07, FT-49 | Implemented (PayFast stub) |
| FR-2.1, 2.4, 2.7, 2.8, 2.11–2.15 | Setup and AI Queries specification, research review | Setup flow, probe scheduler, Website Scan | setup_runs, probe_runs, scores | FT-50–FT-57, FT-77, FT-78 | Planned |
| FR-3.1–3.9 | Competitors specification | Competitors page, keyword tables, routing | keyword_rows, tasks | FT-58–FT-60, FT-79–FT-81 | Planned |
| FR-4.1–4.3, 4.6, 4.9–4.13 | Improve Pages specification | Task routing, evidence list, Measure tab | tasks, evidence_items, gsc_metrics | FT-61–FT-63, FT-82–FT-84 | Planned |
| FR-5.1–5.6 | Blog Writer specification | Topics table, brief, editor, output | article_drafts | FT-64–FT-67, FT-85, FT-86 | Planned |
| FR-6.1–6.3, 6.6–6.8 | Page Builder specification | Patterns, row validation, quality checks | pb_rows | FT-68–FT-70, FT-87 | Planned |
| FR-7.1–7.9 | Off-Site specification | Reddit panel, workspaces, weekly changes | drafts, citations | FT-71, FT-72, FT-88–FT-90 | Planned |
| FR-8.1, 8.2, 8.4, 8.6, 8.8–8.10 | Dashboard specification, research review | Dashboard, Results, Google connection | verdicts, holdout_groups, ga4_metrics | FT-73–FT-75, FT-91–FT-94 | Planned |
| FR-9.1, 9.3, 9.5, 9.7, FR-10.1, 10.2, 10.5, 10.9–10.12 | Landing, auth and settings specification | Public site, auth, settings, billing | invoices, usage_ledger | FT-76, FT-95–FT-98 | Planned |
| FR-2.4, 2.6, 2.8, 2.12, 2.14, 2.16, 3.1, 3.2, 3.9, 5.2, 6.4, 7.4, 8.2, 8.3, 9.4, 9.5, FR-10.1–10.20 | Pricing and account management specification | Entitlements, billing, brands, Settings, Share of Voice trend | subscriptions, topups, addons, sov_snapshots, auth_sessions | FT-99–FT-120 | Planned |

: Requirements traceability matrix

## 6.10 Conclusion, Limitations and Future Enhancements

Kyro was implemented as a browser-based SaaS platform that crawls a brand’s website, measures its visibility in ChatGPT, Gemini and Perplexity through search-enabled APIs, scores content readiness, compares the brand with competitors, generates evidence-checked improvements and reports the results. Seven modules are fully implemented, Module 9 in a simple version and Modules 6 and 7 at reduced depth, which meets objectives O-1 to O-8 (Table 1.2) to the extent shown by the test and evaluation results in this chapter.

**Limitations**

- **Dependence on external AI services:** measurements depend on the availability, pricing and behaviour of OpenAI, Google, Perplexity and Anthropic; a provider change can shift scores, which is mitigated but not removed by storing the model ID per run.

- **Approximation of consumer apps:** search-enabled APIs approximate, but are not identical to, what users see in the consumer chat apps, so measured visibility is an estimate (CON-6).

- **Sampling uncertainty: with one or one run per prompt plus re-runs per week, confidence bands are wide for small prompt panels; reliable trends need several weeks of data and forecasts are withheld until about six weekly points exist.**

- **Operating cost:** each probe and generation incurs API cost; plan limits and the daily spend cap bound the cost but also limit how many prompts can be tracked.

- **Heuristic weights:** CVI and Measured Score weights are justified design defaults, not weights learned from outcome data.

- **Automated content limits:** the fact guard prevents unsupported numbers and quotations but cannot guarantee that every generated sentence is correct or persuasive; outputs still need human review before publishing.

- **Scalability:** the backend runs on a single VPS, which is sufficient for the evaluation load but is a single point of failure and limits concurrent crawls to two browsers.

- **Partial integrations:** PayFast is a stub and the Reddit monitor is disabled pending external approval; Google presence depends on access to a search results provider.

- **Version 1.5 requirements are Planned: they are specified so that they can be implemented and tested, and their test rows hold no results yet.**

- **Held-out verdicts need enough probes and at least three weekly snapshots; small sites may stay “Unclear” or “Too early”, and a verdict is observational, not proof of cause.**

- **Keyword opportunity data depends on a keyword data provider that is not yet selected; competitor keywords and traffic are estimates.**

- **Off-Site uses only probe citations. Thread content, comment counts and the Reddit mention monitor need Reddit API approval and are future work.**

- **No model is trained in this version. A small tuned rewriter such as AutoGEO Mini \[15\] was evaluated only on simulated engines; it will be reconsidered only if it beats the current method in a held-out comparison.**

- **Prices and limits are not final; PKR prices depend on the exchange rate, and cost figures are estimates until measured from llm_calls.**

- **Stripe and Safepay run in test and sandbox mode in the FYP demo; live USD payments need a company in a Stripe-supported country and an approved Stripe account, live PKR payments need an approved Safepay account, and Safepay sandbox access is a dependency.**

**Future enhancements**

- Learn CVI weights from accumulated data by regressing future measured visibility on readiness and Google presence, and report per-brand forecast accuracy.

- Add engines such as Claude search and Microsoft Copilot as their APIs become available, and run the time-boxed consumer-app comparison only if it meets its kill criteria.

- Move the backend to a managed container service with horizontal Celery workers to remove the single point of failure and raise crawl concurrency.

- Publish optimised content directly to WordPress and Shopify through their APIs with user approval, in addition to export and GitHub pull requests.

- Go live with Stripe and Safepay, complete the Reddit monitor once access is granted, and add multi-brand agency workspaces with role-based access.

- Extend the evaluation with a larger set of brands and a controlled before/after study of published changes.

- Rule discovery on Kyro’s own probe data (cited versus ignored pages per niche and engine), adopted only if its rules beat generic rules in a held-out test.

- Per-niche effect estimates for edit types once enough treated and held-out data exists, used to rank advice by measured effect.

Chapter Summary

This chapter presented 109 test cases (19 unit, 49 functional, 12 business rules, 9 integration and 20 non-functional), the evaluation of performance, reliability and AI-output quality, and a traceability matrix in which every functional requirement is linked to its design element, implementation component and verifying tests. It closed with the limitations of the current implementation and realistic future enhancements.

# References

1.  Stripe, Inc. “Stripe documentation.” Stripe. https://docs.stripe.com (accessed Oct. 2026).

2.  PayFast. “PayFast developer documentation.” <https://developer.payfast.pk> (accessed Oct. 2026).

3.  Vercel. “Next.js: The React Framework for the Web.” Next.js. https://nextjs.org/docs (accessed Mar. 2026).

4.  S. Ramírez. “FastAPI Documentation.” FastAPI. https://fastapi.tiangolo.com (accessed Mar. 2026).

5.  Supabase. “Row Level Security.” Supabase Docs. https://supabase.com/docs/guides/database/row-level-security (accessed Mar. 2026).

6.  Vryse. “AI-Powered GEO Services.” Vryse. https://vryse.co (accessed Mar. 2026).

7.  Crawl4AI project (Apache-2.0). “Crawl4AI: open-source LLM-friendly web crawler and scraper.” GitHub. https://github.com/unclecode/crawl4ai (accessed Oct. 2026).

8.  geoptimizer.io. “Public product and pricing pages.” <https://geoptimizer.io/pricing> (accessed Oct. 2026).

9.  OptimizeGEO. “Accuracy Score.” <https://optimizegeo.com> (accessed Oct. 2026).

10. geo-optimizer-skill (MIT licence). GitHub. (accessed Oct. 2026).

11. H. Puerto, M. Gubri, T. Green, S. J. Oh, and S. Yun, “C-SEO Bench: Does conversational SEO work?,” arXiv:2506.11097, 2025. https://arxiv.org/abs/2506.11097 (accessed Oct. 22, 2026).

12. P. Aggarwal, V. Murahari, T. Rajpurohit, A. Kalyan, K. R. Narasimhan, and A. Deshpande, “GEO: Generative Engine Optimization,” in Proc. 30th ACM SIGKDD Conf. Knowledge Discovery and Data Mining (KDD ’24), Barcelona, Spain, Aug. 2024, pp. 1–17.

13. Celery Project. “Celery: Distributed Task Queue.” Celery Docs. https://docs.celeryq.dev (accessed Mar. 2026).

14. Resend. “Resend documentation.” https://resend.com/docs (accessed Oct. 2026).

15. X. Wu, S. Zhong, J. Kim, and C. Xiong, “AutoGEO: What do generative engines prefer? Learning to optimize content for generative search,” arXiv:2510.11438, 2025. Presented at ICLR 2026. https://arxiv.org/abs/2510.11438

16. N. F. Liu, T. Zhang, and P. Liang, “Evaluating verifiability in generative search engines,” in Findings of EMNLP 2023. arXiv:2304.09848. https://arxiv.org/abs/2304.09848

17. T. Gao, H. Yen, J. Yu, and D. Chen, “Enabling large language models to generate text with citations,” in Proc. EMNLP 2023. arXiv:2305.14627. https://arxiv.org/abs/2305.14627

18. E. Miller, “Adding error bars to evals: A statistical approach to language model evaluations,” arXiv:2411.00640, 2024. https://arxiv.org/abs/2411.00640
