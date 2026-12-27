# What the team must supply or decide

One list of everything that waits on the team, taken from every open question in `docs/QUESTIONS.md`, ordered by how much each item unblocks. The details, exact steps and defaults are in the question named on each line.

Step by step, with the providers' sign-up and spend-limit pages: [`docs/runbooks/main-db-and-keys.md`](runbooks/main-db-and-keys.md) (finishing the main database, and every engine key, the GitHub App and the Google OAuth client).

Give names only. Never paste a key, password or token into chat, an issue, a pull request or this repository: put it in the secret store and confirm here by variable name.

Last updated: 25 December 2026.

## 0. Waiting now: settings of the hosted site

The web app deploys from `main` by itself. The API and the worker are not hosted yet, so nothing below breaks a page that works today, except new sign-ups (item B).

- **A. Done: the migrations are applied.** Checked on 25 December 2026: `scripts/migrate.py --dry-run` had nothing to apply, and `scripts/check_access.py` reported `44 of 44 migrations applied` and `access check: no problems`. When they were applied, and whether a backup was taken first, is not recorded here. The last four were:
  - `20261227100000_sign_up.sql` (full name, accepted terms, one free scan for each website; D-113)
  - `20261227110000_setup_details.sql` (the details typed in setup, and whether the setup is finished; D-116)
  - `20261227120000_new_questions.sql` (the week a new question starts to count; D-118)
  - `20261227130000_assistant_flag.sql` (the switch of the assistant, off; D-120, and Q-031 for turning it on)
- **B. Turnstile keys on Vercel** (Q-026): `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY`. The check is off for now, so sign-up is open to bots (D-133). **Before real customers:** add both keys, and set `HUMAN_CHECK_ENABLED=true` on Vercel and the API. Do not switch on Supabase's own CAPTCHA setting.
- **C. Supabase Auth, URL configuration:** the redirect allow-list must contain `<SITE_URL>/auth/confirm**`, so that the reset link (`/auth/confirm?next=reset`) returns to Kyro.

## 1. Unblocks the most: measurement, the pilot and every evaluation

1. **Engine keys and a budget** (Q-006, Q-021, Q-024). `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`, each from an account with a monthly limit set. Also the daily caps: `SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD`. Unblocks: probing and scores, AI Queries, the Accuracy Check, competitors, Improve Pages rewrites, Blog Writer, Page Builder, the nightly live smoke test, evaluations 1, 2, 3 (on a real model), 7, 8 and 10, and the exit checks of Phases 1, 3 and 5.
2. **Finish the main database** (Q-006). A hosted Supabase project exists since 19 December 2026, with **all 44 migrations applied** (the first 40 on 23 December 2026 after a backup; all 44 checked on 25 December 2026), and the read-only access check passed (`access check: no problems`); its keys are in a developer's `.env` only. Still needed: move `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` and `DATABASE_URL` to the secret store, and host the API and worker (Hetzner) with `SENTRY_DSN`. The web app is on Vercel. Unblocks: real sign-ups (evaluation 12), the pilot, the backup restore test.
3. **Pilot businesses and two labellers** (Q-009). 3 to 5 businesses for 4 to 6 weeks, with written consent (`docs/runbooks/pilot.md`, section 0). Unblocks: evaluations 1, 2, 8, 9 (real pages) and 11, real verdicts, and Phase 14's exit check.
4. **The FYP submission date** (Q-001). The pilot needs 4 to 6 weeks and a verdict needs 3 weekly snapshots after a change; neither can be shortened.

## 2. Unblocks the launch line

5. **The legal entity that takes payments** (Q-004). Unblocks: Stripe live mode, Stripe Tax, the Safepay merchant account, and the legal pages' `[COMPANY LEGAL NAME]` and `[REGISTERED ADDRESS]`.
6. **Legal review of the Terms, Privacy, Refund and Cookie drafts** (Q-010), with `[CONTACT EMAIL]` and the other bracketed placeholders listed there. Also confirm the readings of OpenAI's and Perplexity's terms (Q-012, Q-014) and have someone with legal knowledge read Gemini's (Q-003's answer).
7. **Sending email** (Q-019). A sending domain with SPF, DKIM and DMARC (`docs/runbooks/email-domain.md`), then `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET`. Unblocks: the weekly email, billing emails, alerts by email, confirmation emails outside local.
8. **Stripe test mode: done on 23 December 2026** (Q-016). The team uses its own test keys; the products, all 8 prices and the Customer Portal exist. Nothing to supply until live mode (item 5).
9. **Finish checking Safepay** (Q-017, D-109). The keys are set and the sandbox checkout opens. Still needed: one sandbox payment by hand and, once the API has a public address, `SAFEPAY_WEBHOOK_SECRET`.
10. **Google data** (Q-015). The Google Cloud project, the OAuth client and `GOOGLE_TOKEN_KEYS` exist, and Connect Google works (24 December 2026). Still needed: a Search Console site and a GA4 property with real data, and Google's OAuth verification before customers. In testing mode the connection ends after 7 days. Unblocks: the Phase 4 exit check and the dashboard's Google cards.
11. **A real pull request** (Q-006, Q-021). The GitHub App is registered and connected to a test repository (24 December 2026). Still needed: `ANTHROPIC_API_KEY` for the rewrites (item 1), and the test site scanned as a brand. Install the App on the one repository it needs, never on all of them. Unblocks: the Phase 6 exit check.
12. **Cloudflare Turnstile and sign-in apps** (Q-006). `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`; `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Password reset and the Turnstile check are built (D-113); the hosted site needs the two Turnstile keys before it takes new accounts (section 0).
13. **May the retention job delete?** (Q-018). `RETENTION_DELETE_ENABLED=true` on production, or not.

## 3. Decisions on defaults already in place

Each runs on the stated default until the team says otherwise. They affect cost, price or what customers see.

14. **Limits the SRS does not define** (Q-005): Page Builder batch sizes, Accuracy Check judgments, Reddit drafts a day, assistant messages, first runs, FAQ and JSON-LD credits, re-crawl on Free.
15. **Which plans open for sale** (Q-007): Starter, Pro with "Coming soon" items, an Agency waiting list.
16. ~~Repeat trials (Q-011)~~ Answered 27 December 2026: there is no trial (D-138).
17. ~~Free accounts editing their questions (Q-013)~~ Answered 27 December 2026: Free asks the recommended questions as they are (D-138).
18. **Refunds for discarded articles** (Q-020): 2 per account in 30 days.
19. **Plan features and caps to confirm** (Q-021, Q-022, Q-023, Q-024): article pull requests on Pro and Agency; Off-Site draft caps and the Reddit pace; Agency's pooled limits and keyword rows; Page Builder on Pro and Agency, 20 and 50 pages a batch, 2 credits a page; the 80% usage alert.
20. **Keyword data providers** (Q-023): approve and pay for DataForSEO and Serper, or say no. Then `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD`, `SERPER_API_KEY`.
21. **Content checks by a native speaker** (Q-022): the Urdu and Roman Urdu reply and review-request templates; Pakistani sites for the source lists.
22. **The batch pull request for Page Builder** (Q-024): must it come before the pilot?

## 4. Repository and report

23. **Protect `main`** (Q-002): require a pull request and the eight checks named there, block force pushes, turn on automatic deletion of head branches and Dependabot security updates.
24. **Corrections to the SRS Word file** (Q-008), including FT-44 (Q-023).

## 5. On the development computer

25. **The local `.env` holds a hosted `DATABASE_URL`** (Q-024). The tools and tests now refuse it (D-104), but the API and the worker would still use it if started locally. Remove the hosted address from `.env` until the main database is set up, and keep the main database address in the secret store. The settings loader also warns that it cannot parse several lines of that `.env` (lines 29, 36, 44, 50 and 56 on 23 December 2026); check their format.
