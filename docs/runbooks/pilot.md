# Runbook: the Phase 14 pilot

The pilot runs Kyro for 3 to 5 real businesses for 4 to 6 weeks. It produces the evidence for `docs/EVALUATION.md`: real answers, real costs per plan, real verdicts, and the fixes that the owners' feedback asks for (CLAUDE.md Section 7, D-103). Nothing in it is simulated. If a step cannot be done, write down why in `docs/EVALUATION.md` and leave the result as "Not run".

Never paste a key, password or token into chat, an issue, a pull request or this repository. Give names only.

## 0. Before the pilot: what the team supplies

The pilot cannot start until each item below exists. `docs/TEAM_ACTIONS.md` lists them in order.

| Item | Question | Where it goes |
|---|---|---|
| The main hosted Supabase project (Postgres 17) | Q-006 | Secret store: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_KEY`, `DATABASE_URL` |
| Engine keys, each with a monthly limit set in the provider's account | Q-006, Q-021 | `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY` |
| A development and pilot budget, and the daily caps | Q-006 | `SPEND_CAP_TOTAL_USD`, `SPEND_CAP_USER_USD` |
| A sending domain and Resend | Q-019 | `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_TOKEN_KEY`, `RESEND_WEBHOOK_SECRET` |
| Google data client and token key | Q-015 | `GOOGLE_DATA_CLIENT_ID`, `GOOGLE_DATA_CLIENT_SECRET`, `GOOGLE_TOKEN_KEYS` |
| GitHub App (contents and pull requests only) | Q-006 | `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_APP_PRIVATE_KEY`, `GITHUB_APP_CLIENT_ID`, `GITHUB_APP_CLIENT_SECRET` |
| 3 to 5 pilot businesses, with written consent | Q-009 | A private list outside this repository |
| Two labellers | Q-009 | Their initials only, in the label files |
| The FYP date, to fit 4 to 6 weeks before it | Q-001 | `docs/QUESTIONS.md` |

**Pilot businesses.** Choose a mix: at least one WordPress and one Wix or Shopify site; at least one with Urdu or Roman Urdu content; at least one in Lahore, Karachi or Islamabad and one outside them. Each owner must agree, in writing:
- to let Kyro read the public site and ask AI engines about their market;
- to connect Google Analytics 4 and Search Console (read-only);
- to publish at least two of Kyro's suggested fixes themselves, during weeks 1 to 3;
- that results are reported in the FYP without their name unless they agree otherwise;
- that they may leave at any time and have their data deleted (Settings > Security & data).

Kyro never publishes for them (BR-15, BR-19), and nothing promises them a result (BR-27).

## 1. Set up the main database (week 0)

1. Apply the migrations to the main database. The guard refuses a remote host unless it is named for this one command (D-104):
   ```
   ALLOW_REMOTE_DATABASE_HOST=<main database host> uv run python scripts/migrate.py --dry-run
   ALLOW_REMOTE_DATABASE_HOST=<main database host> uv run python scripts/migrate.py
   ```
   Roles and default rights on a hosted project may differ from the local image (Phase 0c). Before the first owner signs up, run the read-only access check against the main database with the same opt-in: `ALLOW_REMOTE_DATABASE_HOST=<main database host> uv run python scripts/check_access.py` (D-106). It must print `access check: no problems`. Step by step: `docs/runbooks/main-db-and-keys.md`, A4.
2. Turn on Supabase backups and point-in-time recovery. Restore one backup into a scratch project and record the date and result in `docs/LAUNCH_CHECKLIST.md` ("Backups tested").
3. Set `ENVIRONMENT=production`, the keys above, and the spend caps the team chose. Leave `BILLING_LIVE_MODE` unset: the pilot uses Stripe test mode (CLAUDE.md Section 0.1). Leave `RETENTION_DELETE_ENABLED` unset unless Q-018 says otherwise.
4. Run the live smoke test once by hand, with a budget of cents: `uv run python scripts/live_smoke.py`. Then set the repository variable `LIVE_SMOKE_ENABLED=true` so the nightly workflow runs it.
5. Give the team their admin roles: `ALLOW_REMOTE_DATABASE_HOST=<host> uv run python scripts/grant_admin.py <email> owner`.

## 2. Enrol each business (week 0)

For each business, on the main database, as the team member running the pilot, with the owner present:

1. Sign up with the owner's own email, confirm it, and enter the website. Write down the time the URL was entered: evaluation 12 measures from it.
2. Go through setup with the owner. Keep the suggested questions the owner agrees their customers ask; aim for the plan's full number. Add up to 5 competitors the owner names.
3. Put the account on the plan the pilot needs. Spread the businesses over Starter, Pro and Agency so evaluation 10 has every paid plan. The 14-day Starter trial ends before the pilot does, so every paid plan, Starter included, goes through Stripe test-mode checkout with Stripe's test card (Q-016), never a real charge. The admin console grants credits, not plans.
4. Connect Google (Settings > Connections) with the owner's own Google account.
5. If the site is on GitHub, connect the GitHub App on the one repository the owner picks. Otherwise the owner exports fixes as text.
6. Record in the private pilot list: the business, the plan, the site's platform, the date enrolled. Never record it in this repository.

## 3. Weekly routine (weeks 1 to 6)

Every Monday, after the weekly run and the weekly email:

1. Admin console: check failed jobs, open alerts, provider health and spend by provider and customer. A provider outage follows its runbook; note the affected week.
2. Each brand: note which engines show "not updated", any model-change marker, and the Measured Score with its band.
3. With each owner (a 15-minute call or message): what they did, what was unclear, what they could not act on. Write their feedback, without names, in `docs/EVALUATION.md` under "Pilot feedback". Each problem becomes a backlog item or a fix on its own branch.
4. In weeks 1 to 3, help each owner choose and publish at least two fixes from Improve Pages. Kyro records the change and assigns held-out pages when it is created (Algorithm 10).
5. Export the rows for evaluations 10 and 12 and run them:
   ```
   ALLOW_REMOTE_DATABASE_HOST=<host> uv run python eval/export_pilot.py --days 30
   uv run python eval/harness.py costs ttfv
   ```
   `eval/work/` is never committed. The reports in `eval/reports/` hold no names or IDs.

## 4. Labelling (weeks 2 to 4)

Follow `eval/labels/README.md`.

1. Export answers: `ALLOW_REMOTE_DATABASE_HOST=<host> uv run python eval/export_answers.py --limit 100`.
2. Evaluation 1: one labeller labels 100 answers (mentioned, rank, sentiment); the second labels 20 of them again.
3. Evaluation 2: both labellers label the same 50 claims from the Accuracy Check.
4. Evaluation 8: compare 30 questions by hand in the consumer apps on the same day as the API answers.
5. Evaluation 9: both label about 50 real Page Builder pages as good or thin, if a Pro or Agency business uses Page Builder.
6. Evaluation 7 needs no labels: its pairs come from the export.
7. Run `make eval` and copy each result into `docs/EVALUATION.md`.

## 5. End of the pilot (week 6)

1. Evaluation 11 (the held-out study): for each change, the Results page's verdict with its band. Report every verdict, including "Unclear" and "Too early". Never report only the good ones.
2. Evaluation 10: compare each plan's margin with the targets (55% at full use, 65% at typical use, on USD plans). If a plan falls below, write a pricing proposal in `docs/QUESTIONS.md`. Never change a price without the team (CLAUDE.md Section 3.4).
3. Re-check the guessed thresholds against pilot data (CLAUDE.md Section 3.5): the 20 to 80% re-run band, the CVI weights, the Page Builder gates. Record each result as a decision.
4. Run the open exit checks of Phases 1, 3, 4, 5 and 6 with the pilot data (steps in `docs/PROGRESS.md`) and tag each phase that passes.
5. Update `docs/EVALUATION.md`, `docs/LAUNCH_CHECKLIST.md` and `docs/PROGRESS.md`. If the exit check passes, tag `v0.14.0`.
6. Ask each owner whether they want to keep their account or have it deleted. Delete on request through Settings > Security & data, and confirm to them in writing.

## If something goes wrong

- **The spend cap is reached:** every paid call stops until the next UTC day. Do not raise the cap without the team. Note the day in `docs/EVALUATION.md`.
- **An engine changes its model:** a model marker appears on the charts. Note the week. Verdicts that cross it are read with care (D-070).
- **An owner leaves:** keep their results in the report without their name if they agreed; otherwise delete them.
- **A real bug:** fix it on its own branch with a test, as in any phase. Note in `docs/EVALUATION.md` which weeks it affected.
