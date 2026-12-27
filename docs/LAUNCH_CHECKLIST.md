# Launch checklist

The real status of every item that must hold before the first paying customer (CLAUDE.md Sections 5 and 8). Update a row only with evidence: a test, a run, a document or the team's answer. "Done" means shown, not written.

Status values: **Done** (with evidence), **Built, not verified** (code and tests on fixtures, never run against the real provider), **Blocked** (waiting on the named question), **Not started**.

Last updated: 27 December 2026. Everything the team must supply, in one ordered list: `docs/TEAM_ACTIONS.md`.

**Overall: the launch line is NOT met.** The blocking items are listed at the end.

## Section 8 checklist

| Item | Status | Evidence or blocker |
|---|---|---|
| Legal pages live | Built, not verified | Terms, Privacy, Refund and Cookie pages are on the site, marked "Draft: to be reviewed by the team". They need the team's legal review and the company's legal name (Q-010, Q-004). |
| Payment providers approved | Blocked | Stripe runs in test mode only and live mode needs a company in a supported country (Q-004). Stripe test mode is set up (Q-016), and a Pro plan was bought with a test card on 27 December 2026. Safepay opens its sandbox checkout, but no sandbox payment has been completed yet (Q-017, D-109). When live mode starts, write `public-config.json` again, so the public pages stop saying "test mode" during an outage (D-132). |
| Backups tested | Not started | The hosted project exists (D-108). No restore has been tested, and no regular backup is recorded. |
| Alerts tested | Built, not verified | Alerts are raised into `ops_alerts` and shown in the admin console (Phase 2), including `weekly_email_failed`. They are not yet emailed to the team: that needs the sending domain (Q-019) and is in the backlog. |
| Spend caps set | Built, not verified | Daily global and per-user caps exist (`SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD`, BR-30) with development values ($1 and $0.50). Production values need the team's budget (Q-006). |
| SSRF tests passing | Done | `apps/api/tests/test_network.py` and the crawler tests pass in CI on every pull request (Phase 1, reviewed in three rounds). |
| Evaluation targets met | Blocked | `docs/EVALUATION.md` has all 12. On fixtures: evaluation 3 meets its targets on edits but not on articles (false alarms 0.154 against at most 0.10); 6 meets its target; 9 is calibrated on made-up pages. Evaluations 1, 2, 7, 8, 10, 11 and 12 are not run: they need engine keys, the main database, labellers and pilot sites (Q-006, Q-009). The tools for 10 (cost per plan) and 12 (time to first value) are built (#128). |
| Pilot reviewed | Blocked | The runbook is ready (`docs/runbooks/pilot.md`, D-103). The pilot needs Q-006, Q-009 and Q-021. |
| Tools cannot touch a hosted database by accident | Done | The tests, the migration check and the operator scripts refuse any non-local host unless one is named for one command (#127, D-104, reviewed independently). |

## Launch line (Section 5)

| Item | Status | Evidence or blocker |
|---|---|---|
| Accounts and email verification | Built, not verified | Phase 1 and 2. Password reset, Turnstile on sign-up and the free scan, and one free scan per website are built (D-113). Sign-up is open on the live site and the emailed link works (27 December 2026), but without the Turnstile check, so bots are not stopped (D-133, `docs/TEAM_ACTIONS.md`, item 0). |
| Plans, entitlements, credits ledger | Done (fixtures) | Phase 2 tests on real Postgres, including concurrency. Which plans open for sale is open (Q-007). |
| Crawler and Website Scan | Built, not verified | Phase 1 and 3. Not yet run on the three agreed real sites (Phase 1 exit check). |
| Setup flow with Back on every step | Done (fixtures) | Phase 3 browser tests. |
| Probing and scoring with bands | Blocked | No engine has been called with a real key (Q-006). |
| AI Queries and Accuracy Check | Blocked | Same as above. |
| Dashboard with GA4 and Search Console | Blocked | Connect Google works (24 December 2026). Needs a test property with data (Q-015). |
| Competitors | Blocked | Needs one real week of answers (Phase 5 exit check). |
| Improve Pages | Built, not verified | The GitHub App is connected to a test repository (24 December 2026). No real pull request yet. `ANTHROPIC_API_KEY` is set on the backend computer but has not been used (Q-006). |
| Results with held-out verdicts | Done (fixtures) | Phase 7 hand calculation. No real answers yet. |
| Weekly email | Built, not verified | Phase 9 (#95, D-084): composed from stored measurements with bands and "not updated" engines, queued after Monday 08:00 local time, checked again at send time (`supabase/tests/test_weekly_email.py`). The Sources section is tested with citations in two weeks (Phase 14). Sends nothing until Q-019 is answered; never run against Resend. |
| Billing (Stripe, Safepay, plan changes, top-ups) | Built, not verified | Phase 8 on recorded fixtures. On 23 December 2026 every Stripe test price opened a real checkout, signed Stripe events reached the API, and Safepay's sandbox page opened with the right amount. On 27 December 2026 a Pro plan was bought with a Stripe test card and became active (D-134). The corrected Stripe webhook has not delivered an event yet. A Safepay test purchase is still to be made by hand (Q-017). |
| Settings, all tabs | Done (fixtures) | All seven tabs. Notifications in Phase 9 (#94, D-080, D-083): only the weekly email has a working switch; the others say "Not available yet". |
| Public site: landing, pricing, Documentation, legal pages | Built, not verified | Phase 9 (#91 to #93): landing, pricing from the plans configuration (FT-45, FT-105), 20 Documentation pages, 9 articles, the four legal drafts. Not indexed until `PUBLIC_INDEXING=true` (D-082), which waits for the legal review (Q-010) and the launch line. |
| Internal admin console | Done (fixtures) | Phase 2. |
| Hosting that is always on | Not started | The web app is on Vercel. The API, worker and Redis run on a team computer behind a tunnel, and `beat` does not run (D-140). Customers need a server (Q-006). |

## Email deliverability (Section 8)

| Item | Status | Evidence or blocker |
|---|---|---|
| SPF, DKIM and DMARC on the sending domain | Blocked | Steps in `docs/runbooks/email-domain.md`. Needs the domain and the Resend account (Q-019). |
| Unsubscribe on every non-billing email | Done (fixtures) | The weekly email, the only non-billing email, carries RFC 8058 headers and a signed one-click link; the link page asks before changing anything (#94, #95, D-083). |
| Bounce handling | Built, not verified | Signed Resend webhook: a permanent bounce or a complaint stops non-billing mail until the address changes (#95, `test_email_events.py`). The webhook must be created in Resend (Q-019, runbook step 4). |

## What blocks the launch

By question, so the team can unblock them by name (in order of what each unblocks: `docs/TEAM_ACTIONS.md`):
- Q-004: the legal entity that takes payments (Stripe live mode, Stripe Tax, Safepay merchant account).
- Q-006: engine keys, a server for the API, worker and scheduler (today a team computer, D-140), and a development budget.
- Q-009: pilot businesses and labellers.
- Q-010: the legal review of the four legal pages.
- Q-015: a Google test property with data, and Google's verification.
- Q-017: a completed Safepay sandbox payment and its webhook secret.
- Q-019: `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET` and the sending domain.
- `docs/TEAM_ACTIONS.md`, item 0: the Turnstile keys, the Stripe webhook check and the scheduler.
