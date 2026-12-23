# What the team must supply or decide

One list of everything that waits on the team, taken from every open question in `docs/QUESTIONS.md`, ordered by how much each item unblocks. The details, exact steps and defaults are in the question named on each line.

Step by step, with the providers' sign-up and spend-limit pages: [`docs/runbooks/main-db-and-keys.md`](runbooks/main-db-and-keys.md) (finishing the main database, and every engine key, the GitHub App and the Google OAuth client).

Give names only. Never paste a key, password or token into chat, an issue, a pull request or this repository: put it in the secret store and confirm here by variable name.

Last updated: 23 December 2026 (Phase 14).

## 1. Unblocks the most: measurement, the pilot and every evaluation

1. **Engine keys and a budget** (Q-006, Q-021, Q-024). `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`, each from an account with a monthly limit set. Also the daily caps: `SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD`. Unblocks: probing and scores, AI Queries, the Accuracy Check, competitors, Improve Pages rewrites, Blog Writer, Page Builder, the nightly live smoke test, evaluations 1, 2, 3 (on a real model), 7, 8 and 10, and the exit checks of Phases 1, 3 and 5.
2. **Finish the main database** (Q-006). A hosted Supabase project exists since 19 December 2026, with the first 25 of today's 40 migrations applied (`docs/PROGRESS.md`); its keys are in a developer's `.env` only. Still needed: move `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY` and `DATABASE_URL` to the secret store, apply the other 15 migrations on purpose (`docs/runbooks/pilot.md`, section 1), and host the API and worker (Hetzner) with `SENTRY_DSN`. The web app is on Vercel. Unblocks: real sign-ups (evaluation 12), the pilot, the backup restore test.
3. **Pilot businesses and two labellers** (Q-009). 3 to 5 businesses for 4 to 6 weeks, with written consent (`docs/runbooks/pilot.md`, section 0). Unblocks: evaluations 1, 2, 8, 9 (real pages) and 11, real verdicts, and Phase 14's exit check.
4. **The FYP submission date** (Q-001). The pilot needs 4 to 6 weeks and a verdict needs 3 weekly snapshots after a change; neither can be shortened.

## 2. Unblocks the launch line

5. **The legal entity that takes payments** (Q-004). Unblocks: Stripe live mode, Stripe Tax, the Safepay merchant account, and the legal pages' `[COMPANY LEGAL NAME]` and `[REGISTERED ADDRESS]`.
6. **Legal review of the Terms, Privacy, Refund and Cookie drafts** (Q-010), with `[CONTACT EMAIL]` and the other bracketed placeholders listed there. Also confirm the readings of OpenAI's and Perplexity's terms (Q-012, Q-014) and have someone with legal knowledge read Gemini's (Q-003's answer).
7. **Sending email** (Q-019). A sending domain with SPF, DKIM and DMARC (`docs/runbooks/email-domain.md`), then `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET`. Unblocks: the weekly email, billing emails, alerts by email, confirmation emails outside local.
8. **Stripe test-mode setup** (Q-016). Products and prices, the webhook, the Customer Portal and Smart Retries (`docs/runbooks/billing-setup.md`), then `STRIPE_PRICE_IDS`. Unblocks: checkout, plan changes and top-ups end to end, and the pilot's paid plans.
9. **A Safepay sandbox payment** (Q-017). `SAFEPAY_SECRET_KEY`, `SAFEPAY_WEBHOOK_SECRET`, and one payment by hand to confirm the open points. Unblocks: PKR checkout.
10. **Google data** (Q-015). A Google Cloud project with the three APIs, `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET`, `GOOGLE_TOKEN_KEYS`, a test property, and Google's OAuth verification before customers. Unblocks: the Phase 4 exit check and the dashboard's Google cards.
11. **The GitHub App** (Q-006, Q-021). `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET`; contents and pull requests only. Unblocks: the Phase 6 exit check and pull requests for fixes and articles.
12. **Cloudflare Turnstile and sign-in apps** (Q-006). `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`; `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Turnstile and password reset must exist before sign-up opens to the public.
13. **May the retention job delete?** (Q-018). `RETENTION_DELETE_ENABLED=true` on production, or not.

## 3. Decisions on defaults already in place

Each runs on the stated default until the team says otherwise. They affect cost, price or what customers see.

14. **Limits the SRS does not define** (Q-005): Page Builder batch sizes, Accuracy Check judgments, Reddit drafts a day, assistant messages, first runs, FAQ and JSON-LD credits, re-crawl on Free.
15. **Which plans open for sale** (Q-007): Starter, Pro with "Coming soon" items, an Agency waiting list.
16. **Repeat trials** (Q-011): one trial per email and per website domain.
17. **Free accounts editing their questions** (Q-013).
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
