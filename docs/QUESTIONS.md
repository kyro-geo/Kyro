# Questions for the team

Work continues on the stated default until an answer arrives. Write answers under the question, with a date. Never paste a password or key here: give only its name once it is stored.

## Needed first

### Q-001: What is the FYP submission date?
Also give any interim dates (demo, report, viva). The whole schedule is counted back from it.
- **Default:** build in phase order without dates.
- **Why it is urgent:** a verdict needs at least three weekly snapshots after a change goes live, and the pilot needs four to six weeks. This time cannot be shortened by working faster.

### Q-002: Please protect the `main` branch
`main` has no protection (checked on 17 December 2026). The checks below have now run, so this can be done at any time. In the GitHub repository, open Settings, then Branches, and add a rule for `main`:
- require a pull request before merging, with **zero** required approvals;
- require status checks to pass, and select all eight, spelled exactly like this:
  - `Secret scan`
  - `Plan coverage`
  - `API and worker`
  - `Web app`
  - `Generated types`
  - `End-to-end smoke test`
  - `Migration check`
  - `Dependency audit`
- block force pushes and deletion.

Also turn on "Automatically delete head branches" and Dependabot security updates. Secret scanning and push protection are already on.
- **Default:** changes still go only through pull requests, but nothing enforces it.

### Q-003: What should Kyro do about Gemini?
Google's terms for Gemini answers grounded with Google Search appear to forbid caching and analysing them, and restrict storing them. Kyro does all three, and Gemini is the only engine on the Free plan (D-011). Choose one or more:
1. Ask Google for written permission.
2. Find another licensed source of Google's AI answers.
3. Give the Free plan another engine, and leave Gemini out of the paid plans until it is cleared. This changes the plans and the cost of Free.

- **Recommended:** 3 now, and 1 in parallel.
- **Default:** Gemini is built as a disabled option, and Phase 1 uses ChatGPT.
- **Needed by:** the start of Phase 3. Please have someone with legal knowledge read the terms.
- **Answer (18 December 2026):** keep Gemini as specified. The team accepts the terms risk (D-039). Asking Google for written permission is still advised, and someone with legal knowledge should read the terms before launch.

### Q-006: Accounts, keys and a development budget
**Partly answered, 24 December 2026:** the five `GITHUB_APP_*` values are set in a developer's `.env` and work. Open: the engine keys, the budget and hosting.

Please create these in the team's name. Add keys to the secret store, and confirm here by name only.

| Needed for | Account | Variable name |
|---|---|---|
| Staging | Supabase (staging project, Postgres 17). Locally, Docker replaces it (D-031) | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, and the connection string as `DATABASE_URL` |
| **Phase 1 exit check** | OpenAI, with a monthly limit set in the account | `OPENAI_API_KEY` |
| Phase 3 | Anthropic. Phase 1 reads answers with OpenAI's model (D-030) | `ANTHROPIC_API_KEY` |
| Phase 1 | Sending domain and Resend | `RESEND_API_KEY` |
| Phase 1 | Cloudflare Turnstile | `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` |
| Phase 1 | Vercel, Hetzner, Sentry for staging | `SENTRY_DSN` |
| Phase 2 | Google and GitHub sign-in apps (a Google OAuth client and a GitHub OAuth app; callback `<SUPABASE_URL>/auth/v1/callback`; sign-in only, email and name). Then set the two flags to true | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`; flags `GOOGLE_SIGN_IN_ENABLED`, `GITHUB_SIGN_IN_ENABLED` |
| Phase 3 | Perplexity; Serper | `PERPLEXITY_API_KEY`, `SERPER_API_KEY` |
| Phase 3 | Google AI Studio (Gemini API, paid tier, with a spending limit). Grounding with Google Search has no free tier on Gemini 3 and newer (D-041) | `GEMINI_API_KEY` |
| Phase 4 | Google verification for Analytics and Search Console access. Start early: it can take weeks and needs a live privacy policy and domain | none |
| Phase 6 | GitHub App for pull requests (D-065). Permissions: contents and pull requests, read and write, nothing else. Setup URL `<SITE_URL>/settings/github/callback`, with "Request user authorization (OAuth) during installation" on. Until then, export is text or a file | `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET` |
| Phase 8 | Stripe test mode; Safepay sandbox (Q-016, Q-017). `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` and `SAFEPAY_API_KEY` reported present on 22 December 2026 | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_IDS`, `SAFEPAY_API_KEY`, `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET` |
| Phase 12 | DataForSEO; Serper (Q-023: approval first, then the flags) | `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `SERPER_API_KEY`; flags `DATAFORSEO_ENABLED`, `SERPER_ENABLED` |

The nightly live smoke test (`.github/workflows/nightly.yml`) stays off until the engine keys are added as GitHub Actions secrets with the names above. After Phase 1, switch it on with a repository variable named `LIVE_SMOKE_ENABLED` set to `true`.

How much may development spend on paid APIs each month, and what daily cap should production have?
- **Default:** $1 a day in development and $5 a day in production, enforced by the spend guard. No paid call happens before keys exist.

### Q-012: Please confirm the reading of OpenAI's terms
OpenAI's terms appear to allow storing, analysing and showing the answers, with conditions that Kyro follows (D-030). Two points are unclear: whether one stored answer may serve several customers, and how far the rule against extracting data reaches. Someone with legal knowledge should read the Services Agreement and the Service Terms before the first paying customer.
- **Default:** ChatGPT is used, and no answer is shared between customers.
- **Needed by:** the first paying customer.

### Q-014: Perplexity: may one answer serve several customers, and is Pakistan served?
Perplexity's API terms (updated 23 January 2026) let the customer own the output and show it in its own application. They neither allow nor forbid one stored answer serving several customers, and no list of countries was found (D-042). Please ask Perplexity (api@perplexity.ai) both questions, and have someone with legal knowledge read the terms.
- **Default:** Perplexity is built and used, and its answers are not shared between customers (`may_cache` false).
- **Needed by:** the first paying customer.

### Q-015: A Google OAuth client and a test property for Phase 4
**Partly answered, 24 December 2026:** `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET` and `GOOGLE_TOKEN_KEYS` are set in a developer's `.env`, and Connect Google works. Open: a test property with data, and verification.

Phase 4's exit check compares Kyro's Google cards with Google's own screens on a test property. Please supply, by name only:
1. In a Google Cloud project of the team, enable the **Google Analytics Data API**, the **Google Analytics Admin API** and the **Google Search Console API**.
2. Create an OAuth client of type "Web application" with the redirect URI `<WEB_URL>/settings/google/callback` (locally `http://localhost:3000/settings/google/callback`). Store it as `GOOGLE_DATA_CLIENT_ID` and `GOOGLE_DATA_CLIENT_SECRET`. It may be the same client as Google sign-in (Q-006) if that redirect URI is added.
3. Generate the token key with `uv run python scripts/new_token_key.py` and store the printed value as `GOOGLE_TOKEN_KEYS`. Never paste it in chat.
4. A Google account with read access to one GA4 property and one Search Console site that have real traffic (the team's own site is enough), added as a test user on the OAuth consent screen.

While the app is in "Testing" status, Google ends its refresh tokens after 7 days, so customers would see "Reconnect" every week. Before the first paying customer the consent screen must pass Google's verification for these scopes (Q-006, Phase 4 row), which needs the live privacy policy and domain.
- **Default:** everything is built and tested on recorded Google replies; the Connect button stays hidden until the three variables exist.

### Q-016: Stripe test-mode setup for Phase 8
**Answered, 23 December 2026:** the team uses its own test keys. Products, 8 prices and the Customer Portal exist in the test account, and `STRIPE_PRICE_IDS` is stored. Open: step 4 (Smart Retries), and a public webhook endpoint once the API is hosted. The steps below are kept for reference.

The team reports that `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` are in `.env`. Kyro never creates or changes anything in the Stripe dashboard. Please do these steps in **test mode** and confirm here by name only; `docs/runbooks/billing-setup.md` gives the exact clicks and amounts:
1. Create one Product per plan (Starter, Pro, Agency) with a monthly and a yearly Price, plus a "10 credits" one-time Price and a "25 extra questions" monthly Price, in USD, with the amounts of the `prices` table. Store the IDs as `STRIPE_PRICE_IDS` (format in the runbook).
2. Create a webhook endpoint for `<API_URL>/api/webhooks/stripe` with the events listed in the runbook, on API version `2026-12-16.endive`, and store its signing secret as `STRIPE_WEBHOOK_SECRET`. For local tests, `stripe listen --forward-to localhost:8000/api/webhooks/stripe` prints a separate secret.
3. Configure the Customer Portal (payment methods and invoices only; plan changes off, because Kyro makes them).
4. Set Smart Retries so that the last retry is within 7 days, then "cancel the subscription" (BR-52).
5. Add `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET` and `STRIPE_PRICE_IDS` to the secret store for staging. Leave `BILLING_LIVE_MODE` unset.
- **Default:** without `STRIPE_PRICE_IDS`, checkout answers "Payments are not set up yet" and nothing is charged. CI never calls Stripe.

### Q-017: Safepay sandbox for Phase 8
**Partly answered, 23 December 2026 (D-109):** `SAFEPAY_API_KEY` and `SAFEPAY_SECRET_KEY` are set, and the request, amount unit, report path and checkout page are confirmed in the sandbox. Open: `SAFEPAY_WEBHOOK_SECRET`, what the webhook signature covers, and one completed payment.

`SAFEPAY_API_KEY` is reported in `.env`. Still needed, by name: `SAFEPAY_SECRET_KEY` (the merchant secret for server calls, if it differs from the API key) and `SAFEPAY_WEBHOOK_SECRET` (Developers > Endpoints > shared secret, for the endpoint `<API_URL>/api/webhooks/safepay`). Then one sandbox payment must be made by hand to confirm three points the documentation leaves open (D-075): what the signature covers, the hosted checkout address, and the event fields. Until then the adapter is labelled "Unverified" and stays behind `SAFEPAY_ENABLED`, which is off.
- **Default:** PKR prices are shown, and PKR checkout says "PKR payments are not open yet".
- **Also to confirm in the sandbox** (the adapter assumes them, `billing/safepay.py`): where the `sec_` API key goes in `POST /order/payments/v3/`; the path that reports a payment's state (assumed `/reporter/api/v1/payments/{tracker}`); that `amount` is in paisa (Rs 3,999 sent as 399900), since a rupee amount would charge 100 times the price; and whether checkout needs a TBT token or a `cks_` checkout secret. The orders, proration and webhook are built and tested on recorded shapes.

### Q-018: History retention (FR-10.20, BR-49)
BR-49 keeps history 30 days on Free, 6 months on Starter and in full on Pro and Agency; the plans configuration says the same (`history_days`, `history_months`). The daily retention job is built and tested, but it deletes nothing until `RETENTION_DELETE_ENABLED=true`, because it removes customer data for good; until then it only counts and logs what it would remove.
- **Needed:** may the job delete on staging and production (`RETENTION_DELETE_ENABLED=true`)?
- **Default:** the job only counts.
### Q-019: Sending billing and weekly emails (D-079, D-083, D-084)
Billing emails and the weekly email are built and tested but send nothing until the team sets them up. Needed by name:
- `RESEND_API_KEY`: a Resend API key with sending access only, in the server environment (and staging).
- `EMAIL_FROM`: an address on a sending domain verified in Resend, with SPF, DKIM and DMARC records (Section 8, `docs/runbooks/email-domain.md`), for example `Kyro <hello@<domain>>`.
- `EMAIL_TOKEN_KEY`: a long random string that signs the one-click unsubscribe links. Without it no weekly email is queued. Changing it voids every link already sent.
- `RESEND_WEBHOOK_SECRET`: the signing secret of a Resend webhook for `email.bounced` and `email.complained`, so Kyro stops mailing dead or complaining addresses.
- **Default:** no emails are sent; queued ones are dropped after 3 days.

## Needed before launch

### Q-004: Which legal entity will take payments?
Stripe live mode does not accept businesses registered in Pakistan, so it needs a company elsewhere, usually a US LLC. Stripe Tax registration and the Safepay merchant account also need the team.
- **Default:** test and sandbox modes only, labelled on screen.

### Q-005: Limits the SRS does not define

| Limit | Suggested |
|---|---|
| Page Builder batch size | Pro 20 (as in the prototype), Agency 50 |
| Accuracy Check claims per plan | All claims found in stored answers; at most 50 new judgments a brand a week |
| Reddit drafts a day per brand | 5 |
| Assistant messages a day | Free 5, Starter 20, Pro 50, Agency 100 |
| First run of a newly added question | Immediate, at most the plan's question count a month, so that deleting and adding again cannot create unlimited calls |
| Credits for an FAQ and JSON-LD | 2 for an FAQ, 0 for JSON-LD, which needs no writing model |
| Weekly re-crawl on Free | None; a user may scan again by hand |

- **Default:** the suggested values, in configuration. Please confirm, because they affect cost.

### Q-007: Which plans open for sale at launch?
Agency brands, white-label, PDF reports, keyword tables, new competitor pages and Page Builder are built after the launch line (D-019).
- **Recommended:** sell Starter, sell Pro with unfinished items marked "Coming soon", and take a waiting list for Agency.
- **Default:** as recommended, unless the team objects before Phase 8.

### Q-010: Legal pages and data protection
Who will review the Terms, Privacy, Refund and Cookie pages? Who will confirm the current status of Pakistan's data protection law?
- **Default:** plain drafts marked "to be reviewed by the team".
- **Drafts on the site since Phase 9 (D-082):** `/terms`, `/privacy`, `/refunds` and `/cookies` (source in `apps/web/app/(public)/`). Each says "Draft: to be reviewed by the team". The team must supply or decide, by name:
  - `[COMPANY LEGAL NAME]` and `[REGISTERED ADDRESS]` (Q-004), and `[CONTACT EMAIL]`;
  - `[TAX TREATMENT TO BE CONFIRMED BY THE TEAM]` (Stripe is not a merchant of record);
  - `[LIMITATION OF LIABILITY TO BE WRITTEN WITH THE LEGAL REVIEW]`;
  - `[GOVERNING LAW AND COURTS TO BE CONFIRMED BY THE TEAM]`;
  - `[STATUS OF PAKISTAN'S DATA PROTECTION LAW TO BE CONFIRMED BY THE TEAM]`, `[TRANSFER SAFEGUARDS AND DATA REGIONS]` and `[HOSTING PROVIDERS]`;
  - how long invoices are kept after an account is deleted (`[RETENTION PERIOD TO BE CONFIRMED]`);
  - the refund rule for a partly used period. The draft's default: no refund of the unused part, because access continues to the end of the period; a double or wrong charge is refunded in full.
- Also for the review: Kyro keeps a SHA-256 hash of each address and domain that had a trial, after the account is deleted, so that the trial is not repeated (D-076). The Privacy Policy must say so.

### Q-011: How should repeat trials be limited?
**Answered 27 December 2026:** there is no trial (D-138).

The SRS refuses a second trial only for the same email address.
- **Recommended:** also one trial per website domain.
- **Default:** as recommended.

### Q-013: May a Free account edit its suggested questions?
**Answered 27 December 2026:** no. What the plan table locks is locked (D-138).

Table 3.3 says Free has no question review: Free measures 10 recommended questions. The Phase 1 setup lets every account edit the 10 questions before the first measurement, and Phase 2 keeps that. Editing costs nothing: the limit of 10 questions is enforced either way.
- **Recommended:** keep it. Owners know which questions their customers ask, and a better question gives a truer snapshot.
- **Default:** kept until the full setup flow of Phase 3, which then follows the answer. If there is no answer by then, Free skips the review as the SRS says.

### Q-020: Refunds for discarded articles (D-087)
An article costs 3 credits. CLAUDE.md says credits come back when the user rejects the output, and D-086 refunds a generated article that is discarded before any export. But the owner can read and copy the text in the editor before discarding it, so unlimited refunds would make articles free and leave only the spend cap to limit the writing cost.
- **Recommended:** refund at most 2 discarded articles per account in 30 days, counted from the date each article was charged. After that, a discard clears the draft and keeps the charge, and the editor says so before the owner confirms.
- **Default:** as recommended (`DISCARD_REFUNDS_PER_30_DAYS = 2` in `kyro_api/blog/drafts.py`). It is reversible.

### Q-021: What Blog Writer needs from the team (Phase 10)
Blog Writer is built and tested on recorded model replies and a fake GitHub. To run it for real:
- **`ANTHROPIC_API_KEY`** (Q-006, Phase 3 row). The writer is `claude-sonnet-5-5`. Without the key, Generate and Suggest metadata answer "not available" and reserve nothing. With it, the fact-guard evaluation on real articles can run: 20 generated articles, checked by hand for any fact the guard let through.
- **The GitHub App** (Q-006, Phase 6 row: `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`) for the Pro article pull request.
- **Q-020:** the number of refunded discards a month (default 2).
- **Check the plan features:** the article pull request is Pro and Agency only (`article_pull_request`), and the article costs 3 credits, as `credit_costs` says. Both follow CLAUDE.md Section 11. Say if either should change.

### Q-022: What Off-Site needs from the team (Phase 11)
Off-Site is built and runs on stored answers only, so it needs no key of its own. It shows real rows once engines run (Q-006). Please check:
- **The daily pace of Reddit reply drafts:** 5 a day per brand on paid plans (`reddit_drafts_per_brand_day`, a Q-005 default). Say if it should change.
- **The monthly Off-Site draft caps:** 30, 150 and 500 (`offsite_drafts_month`), as CLAUDE.md Section 11 says. Say if they should change.
- **The Urdu and Roman Urdu templates** in `kyro_api/offsite/replies.py` and `review_requests.py`: a native speaker should read them before launch.
- **The source lists** in `kyro_api/offsite/sources.py` (directories, review sites and media): add the Pakistani sites your customers know, so fewer cited sources fall into "other".

### Q-023: What Phase 12 (keywords, alerts, Agency) needs from the team
- **Approve and pay for the keyword data providers, or say no** (CLAUDE.md Section 3.4). Kyro never signs up or pays. The adapters are built and off:
  - **DataForSEO** (Labs "Ranked Keywords", Live mode). Its price page on 23 December 2026: $0.012 a request plus $0.00012 a row; the minimum top-up is $50. Store `DATAFORSEO_LOGIN` and `DATAFORSEO_PASSWORD` (the API password from app.dataforseo.com/api-access, not the account password), then set `DATAFORSEO_ENABLED=true` on staging.
  - **Serper** (Google top 10). Its home page lists credit packs from $1.00 per 1,000 credits. Its API documentation could not be reached on 23 December 2026, so check the request and response against the playground before turning it on. Store `SERPER_API_KEY`, then set `SERPER_ENABLED=true`.
  - Until then, the keyword tables show "Keyword data is not connected yet" and no number.
- **Agency deletion:** a deleted brand is archived at once and its Google data deleted; the rest of its history waits for the retention answer (Q-018). Say if a deleted brand should be removed sooner.
- **Check the plan limits used:** 5 brands, 75 pooled questions and 200 pooled credits on Agency; keyword rows 10 on Starter and full on Pro and Agency; new competitor pages on Pro and Agency; white-label PDF on Agency only. All come from the plans table, as CLAUDE.md Section 11 says. Say if any should change.
- **Alerts:** a score-change email only when the bands do not overlap, on ended weeks; a usage email at 80% of a monthly allowance (D-098). Say if 80% should be different. Nothing is sent until Q-019.
- **FT-44 in the SRS:** it says white label is on Pro with 403 for Starter, but FR-8.3 and the plans table say Agency and 402. Kyro follows FR-8.3 (D-097); please correct FT-44 in the Word file (Q-008).

### Q-024: What Page Builder needs from the team (Phase 13)
Page Builder is built and tested on recorded model replies. It writes nothing for real until the key exists.
- **`ANTHROPIC_API_KEY`** (Q-006, Q-021). The writer is `claude-sonnet-5-5`. Without the key, "Generate pages" answers "not available" and reserves nothing.
- **Labelled real pages for evaluation 9** (Q-009). The thresholds (similarity 0.85, unique share 0.18, 3 facts) are calibrated on 48 made-up pages from 6 batches (D-102). Please have two people label about 50 real generated pilot pages as good or thin, then re-run `uv run python -m eval.harness page_builder`.
- **Check the plan limits used:** Page Builder on Pro and Agency only; 20 pages a batch on Pro and 50 on Agency; 2 credits a page. All come from the plans table and `credit_costs`, as CLAUDE.md Section 11 says. Say if any should change.
- **The GitHub pull request for a batch (FR-6.6)** is not built; the owner downloads a ZIP. It is in `BACKLOG.md`. Say if it must come before the pilot.
- **A local hazard, for whoever runs the tools:** `scripts/check_migrations.py` reads `DATABASE_URL` from the local `.env`, which on this machine points at a hosted Supabase pooler. A run on 23 December 2026 stopped while parsing that address, before connecting, so nothing ran against the hosted database. Run the migration check only in CI, or set a local `DATABASE_URL` first. Consider removing the hosted address from `.env` until staging exists.
  - **Update (23 December 2026, D-104):** the tests, the migration check, `migrate.py`, `grant_admin.py` and the evaluation exports now refuse any database that is not local unless `ALLOW_REMOTE_DATABASE_HOST` names it for one command. The API and the worker are not guarded (staging needs its database), so the advice to remove the hosted address stands.

### Q-026: What the sign-up rules need from the team (D-113)
- **Keys:** `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY` for the real web address. **Update, 27 December 2026 (D-133):** the check is off, so sign-up works without the keys and bots are not stopped. Before real customers, set both keys and `HUMAN_CHECK_ENABLED=true` on Vercel and the API.
- **One free scan for each website:** an owner whose site was already scanned by somebody else must take a paid plan. May support free a domain when the owner proves it is theirs? **Default:** no, and nothing in the product does it.
- **How many websites a free account may scan:** Kyro stops at 3, so that one person cannot use up the free scan of many other businesses. Is 3 right? **Default:** 3 (`FREE_SCAN_WEBSITES` in `apps/api/kyro_api/billing/plans.py`).
- **Terms:** when the reviewed legal texts replace the drafts, change the version in `apps/web/lib/terms.ts` and `apps/api/kyro_api/terms.py`. Must existing customers accept again? **Default:** no; Kyro keeps the version each account accepted.

### Q-027: Two-factor sign-in (D-114)
- **Lost phone:** `docs/runbooks/lost-phone.md` says how to check who asks before an owner turns it off. Are the checks enough? **Default:** as written there.
- **The team's own accounts:** should everybody with a role in the admin console have to use it? **Default:** recommended, not required.

### Q-028: Setup's questions (D-116)
- **Wording:** Kyro's 50 suggestions are written by templates in English (`apps/api/kyro_api/measure/questions.py`). Please read them as a customer would, and mark the ones nobody would ask. Urdu and Roman Urdu sets need a native speaker (as in Q-022). **Default:** as written there.
- **Agency:** 15 questions are chosen for a new brand (75 for 5 brands). **Default:** that share; the owner can choose more.

### Q-029: What a new query uses (D-118)
One test asks 1 question and uses one spot-check, which can hold 5. It is the only way to add a question after setup, so an owner on Starter can add 4 a month. **Default:** one spot-check for each. Tell us if new questions should have an allowance of their own.

### Q-030: Support tickets (D-119)
**Defaults:** 5 tickets and 20 messages a day for each account; everybody in the admin console gets the email about a new ticket; Kyro promises no answer time. Tell us if you want other limits, one support address, or a promised answer time on the page.

### Q-031: Turn the assistant on (D-120)
The assistant is built and switched off. Its migration, `20261227130000_assistant_flag.sql`, is on the main database (checked 25 December 2026). Before customers see it, somebody on the team should set `OPENROUTER_API_KEY` (D-143), turn on the flag `assistant` in the admin console on staging, ask about 20 real questions in English, Urdu and Roman Urdu, and read the answers.
**Defaults:** off; Claude Haiku 5.5; answers in English also to Urdu questions, because the checks against promises read only English; 5, 20, 50 and 100 messages a day, as the plans configuration already said. Tell us if you want another model (Sonnet costs about 20 times as much a message) or other limits.

### Q-032: The monthly report as a file (D-122)
The monthly email links to the report, and the owner saves it as a PDF. **Default:** a link. Tell us if customers ask for the file itself: the worker would then need a browser and a safe way to open one customer's report.

## Report and study

### Q-025: Review the fact guard's labels (D-107)
Two "clean" cases of evaluation 3, rev4-c3 ("Same-day salaried returns cost Rs 5,000 excluding tax") and rev4-c5 ("Get your salaried return filed from home: Rs 5,000 excluding tax"), add a claim the evidence does not have ("same-day", "from home"). The guard flags them, and they are the last article false alarm on the old set. We think they should be labelled planted; nothing was relabelled without the team. The two held-out sets (`eval/labels/factguard_heldout.json`, `factguard_heldout2.json`) were written by an AI reviewer, not by people, and some of their clean cases drop a fact of the original.
- **Asked:** a person (ideally the two labellers of Q-009) checks rev4-c3, rev4-c5 and the 192 held-out cases, and marks any label they disagree with.
- **Default:** labels stay as written, and the reports count them as they are.

### Q-008: Corrections to the SRS document
Please make these in the Word file; `inputs/` is read-only for development. Exact texts are in `docs/SRS_CHANGES.md`.
- Change the cover to Version 1.7.
- Replace "Implemented" and "Completed" with the true status. No code existed on 16 December 2026, and an examiner can see that in this repository.
- Replace the screenshots. They come from an older prototype and show "+N pts projected", which the SRS itself forbids (BR-27).
- Fill the empty test and deployment placeholders only with real results.
- Correct the chapter summaries: 36 use cases, 53 business rules and 16 algorithms, not 26, 33 and 9.
- FT-43 tests the Reddit monitor (FR-7.6, future work), but FR-7.5 names FT-43 as its test. Give FR-7.5 its own test, or point it at FT-21, which also checks the progress percentage.

### Q-009: Pilot businesses and labellers
Evaluation needs 3 to 5 real business sites for four to six weeks, with owners willing to publish changes and connect Google data. It also needs two people to label claims and answers.
- **Default:** none can be assumed. Please start asking now, so they can join after Phase 3.
- **Update (23 December 2026, D-103):** Phase 14 is built to run the pilot the day these exist. What to ask each business, and every step, is in `docs/runbooks/pilot.md`. The full list of team items is `docs/TEAM_ACTIONS.md`.
