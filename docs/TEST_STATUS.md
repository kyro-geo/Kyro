# Test status

Status of every SRS test. The SRS marks modules as implemented, but no code or test existed when this file was created on 16 December 2026, so every row starts at "Not written".

Status values: **Not written**, **Failing**, **Passing** (automated, in CI), **Manual pass** (with date and evidence), **Replaced** (with the decision ID).

The "Phase" column is the phase in which the test must pass. `python scripts/check_plan_coverage.py` fails if an SRS test ID is missing here.

| Type | Total | Passing | Failing | Not written |
|---|---|---|---|---|
| Unit | 19 | 12 | 0 | 7 |
| Functional | 120 | 77 | 0 | 42 |
| Business rules | 12 | 7 | 0 | 5 |
| Integration | 10 | 0 | 0 | 10 |
| Non-functional | 20 | 4 | 0 | 16 |

Counted from the rows on 23 December 2026 (after Phase 14, which changed no SRS test: its new tests cover the database guard, evaluations 10 and 12, Urdu text and the weekly email's Sources section, listed in `PROGRESS.md`). "Passing" includes rows passing with a stated limit (for example "on made-up answers"); FT-76 is written but not run (Q-006).

The SRS says in its summary that it has 109 tests (49 functional). The tables hold 120 functional tests, and FR-8.9 also names IT-10, which has no row. The total is 181.

The scaffold has its own tests (Phase 0b), listed in `PROGRESS.md`. They cover no SRS test, so they are not counted here.

Many "Verified by" references in the SRS point to the wrong test, because tests were renumbered. `docs/SRS_CHANGES.md` (SC-09) lists them. Use the test names below, not the numbers in the requirement blocks.

## Unit tests

| ID | Test | Phase | Status | Change to the SRS expectation |
|---|---|---|---|---|
| UT-01 | wilson(k, n) with n = 0 | 1 | Passing | `apps/api/tests/test_score.py` |
| UT-02 | wilson(k, n) typical value | 1 | Passing | `apps/api/tests/test_score.py` |
| UT-03 | Prominence value | 1 | Passing | `apps/api/tests/test_score.py` |
| UT-04 | Sentiment mapping | 1 | Passing | `apps/api/tests/test_score.py` |
| UT-05 | Measured Score bounds | 1 | Passing | `apps/api/tests/test_score.py` |
| UT-06 | CVI formula | 3 | Passing | `apps/api/tests/test_stats.py` (CVI tests) |
| UT-07 | Probe day scheduling | 3 | Passing | `supabase/tests/test_schedule.py` |
| UT-08 | Credit reservation limit | 2 | Passing | `supabase/tests/test_ledger.py` |
| UT-09 | Fact guard | 6 | Not written |  |
| UT-10 | URL validation | 1 | Passing | `apps/api/tests/test_network.py` |
| UT-11 | robots.txt check | 1 | Passing | `apps/api/tests/test_crawl.py` |
| UT-12 | Thin content rule | 1 | Passing | `apps/api/tests/test_extract.py` |
| UT-13 | Edit validation: unsupported number | 6 | Not written |  |
| UT-14 | Edit validation: new entity | 6 | Not written |  |
| UT-15 | Edit validation: protected element | 6 | Not written |  |
| UT-16 | Edit validation: length bound | 6 | Not written | Flagged (D-014) |
| UT-17 | Edit validation: meaning preservation | 6 | Not written | A contradiction is rejected, a weaker mismatch is flagged (D-014) |
| UT-18 | Task routing: JavaScript-only page | 6 | Not written |  |
| UT-19 | Passage ID stability | 1 | Passing | `apps/api/tests/test_extract.py` |

## Functional tests

| ID | Test | Phase | Status | Change to the SRS expectation |
|---|---|---|---|---|
| FT-01 | Crawl a reference website | 2 | Not written |  |
| FT-02 | Weekly re-crawl skips unchanged pages | 3 | Not written |  |
| FT-03 | Prompt generation | 3 | Not written |  |
| FT-04 | Edit prompt panel | 3 | Not written |  |
| FT-05 | Probe three engines | 3 | Not written |  |
| FT-06 | Shared cache | 3 | Passing | `supabase/tests/test_measure.py` (cache tests; feature off by flag, D-046) |
| FT-07 | Measured Score per engine | 1 | Not written |  |
| FT-08 | CVI and estimate label | 3 | Not written |  |
| FT-09 | Readiness rubric | 1 | Passing | `apps/api/tests/test_readiness.py` and the dashboard in `apps/web/tests` |
| FT-10 | Google presence | 3 | Not written |  |
| FT-11 | Rolling score and band | 3 | Passing | `apps/api/tests/test_stats.py` (rolling); not shown on screen yet |
| FT-12 | Alert only beyond band | 3 | Passing | Dashboard label: `supabase/tests/test_brands_api.py`, `apps/web/tests/dashboard.test.tsx`; the email: `supabase/tests/test_alerts.py` (inside the band sends nothing, beyond it one email after the week ends, model change named, off-plan engines and the switch) (D-098) |
| FT-13 | Accuracy Check | 3 | Passing | With a fake model: `supabase/tests/test_accuracy.py`, `apps/web/tests/queries.test.tsx`. Not run with a real model (no key) |
| FT-14 | Competitor analysis | 5 | Passing | Statuses shared across modules: `supabase/tests/test_topic_gaps.py` |
| FT-15 | Citation gaps | 5 | Not written |  |
| FT-16 | Sitemap diff alert | 12 | Passing | `supabase/tests/test_new_pages.py` (baseline, one email per brand and day, skipped sitemap reason, Pro only, the alert switch, the email's own unsubscribe); `apps/api/tests/test_sitemaps.py` (robots.txt, index, gzip and bomb, soft 404, own site only) |
| FT-17 | Page rewrite with edit validation | 6 | Passing | On recorded model answers: `apps/api/tests/test_factguard.py`, `apps/api/tests/test_writer.py`, `supabase/tests/test_generation.py` (placeholder for an unsupported number; each edit accepted, flagged or rejected with a reason); split view in `apps/web/tests/improve.test.tsx` and the browser test |
| FT-18 | Export and GitHub PR | 6 | Passing | Files: `supabase/tests/test_export.py` (text, HTML, Word). Pull request on a recorded fake GitHub: `apps/api/tests/test_github.py`, `supabase/tests/test_github_api.py` (branch `kyro/change-<id>`, diff, default branch unchanged, no merge call). Not yet on a real repository (Q-006: GitHub App) |
| FT-19 | Article generation | 10 | Passing | Recorded model replies: `supabase/tests/test_blog_generation.py` (reserve, charge on delivery, release on every failure, one draft per topic); `apps/api/tests/test_blog_review.py`; evaluation 3, articles. A real model run needs `ANTHROPIC_API_KEY` (Q-006) |
| FT-20 | Programmatic batch | 13 | Passing | Similarity threshold is 0.85, not 0.9 (D-102). A flagged page is still written and the warning is shown before and after; rows that only change a name are rejected: `supabase/tests/test_pb_checks.py`, `supabase/tests/test_pb_generation.py` |
| FT-21 | Off-page targets | 11 | Passing | On made-up answers: `supabase/tests/test_offsite.py` (gaps from stored citations) and `test_offsite_progress.py` (the progress percentage moves on Done and back on undo) |
| FT-22 | Dashboard and weekly email | 9 | Passing | Dashboard part from Phase 3; email content in `supabase/tests/test_weekly_email.py` (bands, within noise, not updated engines, fixes, Share of Voice, verdicts), on fixtures (D-084) |
| FT-23 | Assistant | 9 | Pass on recorded replies | `supabase/tests/test_assistant.py`, `apps/api/tests/test_assistant_rules.py`, `apps/web/tests/assistant.test.tsx`: every listed field, the check of the numbers, the daily limit with its reset time. Not checked: a real model, and the 10 seconds |
| FT-24 | Plan limits and upgrade | 2 | Passing | `supabase/tests/test_credits.py`: no credits gives 402 with the offer; a provider failure charges nothing. The upgrade prompt on screen comes with the first paid action (Phase 6) |
| FT-25 | Page diagnosis | 6 | Passing | `apps/api/tests/test_diagnose.py` (JavaScript-only page with a robots block raises blocking flags), `supabase/tests/test_improve_diagnosis.py` (zero credits) |
| FT-26 | Task routing | 6 | Passing | `apps/api/tests/test_diagnose.py::test_four_kinds_of_task_with_three_priorities`, `supabase/tests/test_improve_diagnosis.py` |
| FT-27 | Context pack | 6 | Passing | `apps/api/tests/test_pack.py`, `supabase/tests/test_evidence.py::test_the_context_pack_holds_only_allowed_evidence` |
| FT-28 | Passage-level generation | 6 | Passing | On recorded model answers: `supabase/tests/test_generation.py` (JSON edits with evidence references, reserved once, charged on delivery, refunded when every edit is rejected, released on failure) |
| FT-29 | Evidence store | 6 | Passing | `supabase/tests/test_evidence.py` (add, edit, delete with source; a deleted fact never comes back) |
| FT-30 | Sandbox test | 6 | Not written | Feature is off by default (D-013) |
| FT-31 | Measured effect | 7 | Passing | On recorded answers: `supabase/tests/test_live.py::test_detected_confirmed_and_measured` (the same question panel before and after the change goes live, with 95% bands, "Waiting", "No visible change yet" and "Higher after you published"), and `supabase/tests/test_outcomes.py` (the held-out effect through the weekly job) |
| FT-32 | Assistant human escalation | 9 | Pass | `supabase/tests/test_support.py`, `supabase/tests/test_assistant.py`, `apps/web/tests/help.test.tsx`, `apps/web/e2e/admin.spec.ts`: a ticket from the form and from the assistant, confirmation, status, email to the team |
| FT-33 | Queue position display (FR-1.5) | 1 | Not written |  |
| FT-34 | Probe results table (FR-2.4) | 3 | Not written |  |
| FT-35 | Competitor topic gaps (FR-3.3) | 5 | Passing | `apps/api/tests/test_gaps.py`, `supabase/tests/test_topic_gaps.py` |
| FT-36 | FAQ generation (FR-4.3) | 6 | Passing | On recorded model answers: `apps/api/tests/test_writer.py` (labelled with the lost question; placeholder without evidence; question guarded too), `supabase/tests/test_export.py` (stored and exported as question then answer) |
| FT-37 | Heading and entity suggestions (FR-4.4) | 6 | Passing | `apps/api/tests/test_structure.py` (outline for a page with no headings, placeholders, no repeats), `supabase/tests/test_improve_diagnosis.py` (on Free; another account gets 404). Accept, edit and dismiss are by copying; dismissals are not stored |
| FT-38 | JSON-LD generation (FR-4.5) | 6 | Passing | `apps/api/tests/test_jsonld.py`, `supabase/tests/test_jsonld_api.py`; evaluation 6: 28 of 28 blocks pass the schema.org type check (`eval/reports/jsonld.md`) |
| FT-39 | Content gap topics (FR-5.1) | 10 | Passing | `supabase/tests/test_blog_topics.py`; topic gaps route here (`test_topic_gaps.py`) |
| FT-40 | Pattern detection and template (FR-6.1, FR-6.2) | 13 | Passing in part | Detection: "plumber in Lahore/Karachi/Islamabad" gives "plumber in {city}" (the shared word stays fixed, D-101), `apps/api/tests/test_pb_patterns.py`. The template part is tested with the template endpoints |
| FT-41 | Batch limit, estimate and ZIP (FR-6.4–FR-6.6) | 13 | Passing | Above the plan's batch size: 402 with `required_plan` before anything is held; the estimate shows the credits; cancelling uses nothing: `supabase/tests/test_pb_generation.py`. ZIP: one .html and .txt per written page, `urls.txt`, the sitemap snippet, the hub page and a README naming flagged pages and placeholders; colliding addresses refuse the whole ZIP: `supabase/tests/test_pb_output.py` |
| FT-42 | Off-page drafts and communities (FR-7.2–FR-7.4) | 11 | Passing | On made-up answers: `supabase/tests/test_offsite_reviews.py` (platforms from cited review pages, a request in the chosen language, no send action), `test_offsite_reddit.py` (cited communities), `test_offsite_drafts.py` (copy-ready listing text) |
| FT-43 | Reddit monitor flag (FR-7.6) | 11 | Passing | Reduced to "no Reddit call is made" (D-012): `scripts/tests/test_no_reddit_fetch.py` scans shipped code and dependencies; `apps/api/tests/test_network.py` refuses every Reddit host, also after a redirect. The monitor itself is future work (FR-7.6) |
| FT-44 | PDF report and white label (FR-8.3) | 12 | Passing | `supabase/tests/test_report.py` (Free 402, Starter and Pro standard, white label 402 off Agency, Agency white label); `apps/web/e2e/agency.spec.ts` (Starter's request shows the standard report with a note; Agency hides Kyro's name); `supabase/tests/test_monthly_report.py` (the monthly email with the link). D-097, D-122 |
| FT-45 | Landing page content (FR-9.1, FR-9.2, FR-9.4) | 9 | Passing | `apps/web/tests/landing.test.tsx`, `e2e/public.spec.ts` (logged out, title and meta, pricing, friendly 404, articles). The "sample score" is a labelled walk-through with no invented number (D-082, SC-42) |
| FT-46 | Self-serve sign-up (FR-9.3) | 9 | Not written |  |
| FT-47 | Free audit (FR-9.6) | 9 | Not written | No new AI calls before email verification (D-016) |
| FT-48 | Registration, login, logout (FR-10.1) | 1 | Passing | `apps/web/e2e/first-value.spec.ts` and `settings.spec.ts` (sign up, confirm, sign in, sign out, reset the password), `apps/web/tests/sign-up.test.tsx`, `supabase/tests/test_sign_up.py` |
| FT-49 | Upgrade, downgrade, cancel (FR-10.6) | 8 | Passing | On Stripe fixtures: `supabase/tests/test_billing_api.py` (upgrade prorated at once, declined upgrade keeps the plan, downgrade scheduled and undone, cancel), `supabase/tests/test_stripe_events.py` (applied only from signed events). Not yet in Stripe test mode (Q-016) |
| FT-50 | URL-only setup | 3 | Passing | `apps/web/e2e/first-value.spec.ts`, `supabase/tests/test_setup.py` |
| FT-51 | Uncrawlable site | 3 | Not written |  |
| FT-52 | AI Queries engine filter | 3 | Not written |  |
| FT-53 | Share of voice | 5 | Not written |  |
| FT-54 | Runs per prompt | 3 | Not written | One run per question per engine, plus a re-run; not two runs |
| FT-55 | Within noise label | 3 | Not written |  |
| FT-56 | Prompt review counter | 3 | Passing | `apps/web/tests/setup.test.tsx`, `supabase/tests/test_setup.py` |
| FT-57 | Contradicted claim routing | 3 | Not written | Task is created in Phase 3 and opens its workspace in Phase 6 |
| FT-58 | Competitor chips | 5 | Passing | `supabase/tests/test_competitors_api.py`, `apps/web/tests/competitors.test.tsx` |
| FT-59 | Where they win | 5 | Passing | `supabase/tests/test_share_of_voice.py` |
| FT-60 | Topic gap Optimize | 10 | Passing | Routes to Blog Writer: `supabase/tests/test_topic_gaps.py` |
| FT-61 | Incoming links | 6 | Passing | `supabase/tests/test_improve_diagnosis.py::test_incoming_links_open_the_right_task`; `apps/api/tests/test_diagnose.py::test_no_task_promises_a_gain` |
| FT-62 | Key-point check | 6 | Passing | `apps/api/tests/test_factguard.py` (an edit dropping a key fact is rejected); evaluation 3 |
| FT-63 | Measure tab | 6 | Passing | `supabase/tests/test_live.py` (Search Console fixture: before and after clicks and impressions; waiting, no visible change and observed states with 95% bands; never causal); `apps/web/tests/improve.test.tsx` |
| FT-64 | Topics table routing | 10 | Passing | `supabase/tests/test_blog_topics.py`; `apps/web/tests/blog.test.tsx` |
| FT-65 | Brief and existing-page check | 10 | Passing | `supabase/tests/test_blog_topics.py` (brief, target questions, existing page) |
| FT-66 | Article editor | 10 | Passing | `supabase/tests/test_blog_drafts.py` (versions, conflict, restore, discard and its refund cap); `apps/web/tests/blog.test.tsx`; `e2e/first-value.spec.ts` (light, dark, 360 px) |
| FT-67 | Article pull request | 10 | Passing | Recorded GitHub fake: `supabase/tests/test_blog_output.py` (adds only the article file on a `kyro/` branch, never overwrites, Pro only). A real repository needs the GitHub App (Q-006) |
| FT-68 | Page Builder patterns | 13 | Passing | Patterns with priority: `apps/api/tests/test_pb_patterns.py`, `supabase/tests/test_pb_patterns.py`. Starter sees the list with the template locked (`can_build` false; `apps/web/tests/page-builder.test.tsx` and the browser check); Starter cannot batch (402, `supabase/tests/test_pb_generation.py`). Downloaded pages are found by their slug pattern after a crawl and the pattern is verified only by the system, with bands apart after two weekly snapshots: `supabase/tests/test_pb_live.py` |
| FT-69 | Row validation | 13 | Passing | Duplicates, thin rows, rows that only change a name and unticked places are rejected before any credit: `apps/api/tests/test_pb_template_rows.py`, `supabase/tests/test_pb_batches.py` |
| FT-70 | Quality checks | 13 | Passing | Evaluation 9 on 48 labelled pages: held-out accuracy 0.812, good pages flagged 0.000, thin pages flagged 0.591 (`eval/reports/page_builder.md`, D-102). Each check flags its own case: `apps/api/tests/test_pb_quality.py`; the free check job and the warning: `supabase/tests/test_pb_checks.py` |
| FT-71 | Listing workspace | 11 | Passing | `supabase/tests/test_offsite_drafts.py` and `apps/api/tests/test_offsite_drafting.py`: "#1" fails the claims check; edits are re-checked free |
| FT-72 | Subreddits cited | 11 | Passing | `supabase/tests/test_offsite_reddit.py`: only communities of cited threads |
| FT-73 | Dashboard with and without Google | 4 | Passing | On recorded data: `supabase/tests/test_google_summary.py` (API, 402 on Free, no numbers without data), `apps/web/e2e/first-value.spec.ts` (Free lock, then cards and graphs on `e2e/google.sql`, light, dark, 360 px). Real property: IT-10 |
| FT-74 | Before/after report | 7 | Passing | On recorded data: the Measure tab (`supabase/tests/test_live.py`, `apps/web/tests/improve.test.tsx`) shows probe before and after with bands, Search Console clicks and impressions when connected, and the Results verdict label (FR-8.4, #80) |
| FT-75 | Assistant | 9 | Pass on recorded replies | `supabase/tests/test_assistant.py`, `apps/api/tests/test_assistant_rules.py`, `apps/web/tests/assistant.test.tsx`: verdicts from Results are in the context; a promise is declined without a model |
| FT-76 | Google and GitHub sign-in | 2 | Written, not run | Needs the OAuth apps (Q-006). Checked locally with a dummy GitHub app: only switched-on buttons show, the redirect carries a PKCE challenge, state and scope `user:email`, and a cancelled or failed return lands on a clear notice. The browser test checks that no button shows while sign-in is off. Linking by verified email is GoTrue behaviour (D-036), not yet seen with a real provider |
| FT-77 | Setup resume | 3 | Not written |  |
| FT-78 | Website Scan order | 3 | Not written |  |
| FT-79 | Keyword tables | 12 | Passing | `supabase/tests/test_keywords.py` (7-day fetch through the spend guard, opportunities, improvement from Search Console, Starter's 10 rows, Free 402, provider off shows nothing, Optimize); `apps/web/tests/competitors.test.tsx` (estimate labels, lock line, empty states). Recorded replies only: no provider key yet (Q-023) |
| FT-80 | Optimize statuses | 5 | Passing | `supabase/tests/test_topic_gaps.py` |
| FT-81 | Refresh cooldown | 5 | Passing | Two a day per section: `supabase/tests/test_topic_gaps.py` |
| FT-82 | Free Diagnostics | 6 | Passing | `supabase/tests/test_improve_diagnosis.py::test_free_sees_the_diagnosis_with_zero_credits`; the rewrite is locked on screen (`apps/web/tests/improve.test.tsx`) |
| FT-83 | Evidence list | 6 | Passing | `supabase/tests/test_evidence.py::test_facts_from_pages_and_a_deleted_one_never_comes_back` |
| FT-84 | Apply detection and stale edit | 6 | Passing | `supabase/tests/test_live.py` (detected after the page holds the text; a changed passage marks its edit stale), `supabase/tests/test_export.py` (a stale change set is refused) |
| FT-85 | Write my own | 10 | Passing | `supabase/tests/test_blog_drafts.py` (free, checks flag but never change the owner's text) |
| FT-86 | Article verification | 10 | Passing | `supabase/tests/test_blog_live.py` (detection after a crawl, pasted URL, confirm, before/after with bands, Verified by the system only) |
| FT-87 | Page Builder schema | 13 | Passing | FAQPage only when the page has its FAQ; LocalBusiness only for rows with an address; every block passes the schema.org check: `supabase/tests/test_pb_output.py` |
| FT-88 | Reddit panel | 11 | Passing | `apps/api/tests/test_offsite_threads.py` and `supabase/tests/test_offsite_reddit.py` (Algorithm 11 points); no Reddit call (FT-43 row) |
| FT-89 | Reply workspace | 11 | Passing | `apps/api/tests/test_offsite_replies.py` and `supabase/tests/test_offsite_replies.py`: no disclosure fails the check; the web test asserts no post action |
| FT-90 | Weekly changes | 11 | Passing | `apps/api/tests/test_offsite_progress.py` and `supabase/tests/test_offsite_progress.py`: new and lost lists from two weekly sets; one week says changes appear after the second |
| FT-91 | Results verdict | 7 | Passing | `apps/api/tests/test_verdict.py`: the SRS fixture is Helped with the hand-computed band +3.0 to +57.0 points, and Unclear with two changes under test at once (D-070, `docs/results_hand_calculation.md`); through the weekly job, fixture 1 is stored as Helped with band 0.44214 to 1.21064 (`supabase/tests/test_outcomes.py`); the screen shows it (`apps/web/tests/results.test.tsx`, browser check) |
| FT-92 | Results too early | 7 | Passing | `apps/api/tests/test_verdict.py`: 0, 1 and 2 snapshots give Too early with no band; `supabase/tests/test_outcomes.py::test_two_snapshots_are_too_early` through the weekly job; `apps/web/tests/results.test.tsx` draws no number for it |
| FT-93 | Google connection | 4 | Passing | On recorded replies: `supabase/tests/test_google_api.py` (consent, choose, revoke shows Reconnect, history kept, disconnect), `supabase/tests/test_google_import.py`, `apps/api/tests/test_google_oauth.py`. The Measure tab part waits for Phase 6 |
| FT-94 | Outcome check | 14 | Not written |  |
| FT-95 | Account | 8 | Not written |  |
| FT-96 | Billing | 8 | Passing | `apps/web/e2e/settings.spec.ts` (test-mode banner, plan cards from the configuration, PKR closed, light, dark, 360 px), `supabase/tests/test_billing_api.py` (invoices from stored events) |
| FT-97 | Usage | 8 | Passing | `supabase/tests/test_account_api.py::test_usage_equals_the_ledger` (API); the Usage tab follows in Phase 2 |
| FT-98 | Theme toggle | 1 | Not written |  |
| FT-99 | AI Queries per plan | 3 | Not written |  |
| FT-100 | Question pool | 3 | Passing | `supabase/tests/test_agency.py`: counted across brands, a pause frees a slot, two brands at once cannot pass the pool (D-093) |
| FT-101 | Setup Back | 3 | Passing | `apps/web/e2e/first-value.spec.ts` |
| FT-102 | Share of Voice trend | 5 | Passing on made-up answers | `apps/api/tests/test_sov.py`, `supabase/tests/test_share_of_voice.py`, `apps/web/tests/competitors.test.tsx`; shown as "+8 pts, within noise" (D-055, SC-32). Not yet run on real engine answers |
| FT-103 | Page Builder credits | 13 | Passing | 4 pages reserve 8 credits and charge 8 on delivery; only delivered pages are charged; nothing delivered, a provider failure or the spend cap releases everything; a retry or a same-key race reserves once; a crashed job never leaves the batch stuck: `supabase/tests/test_pb_generation.py`. Independent review: no blocking problem after fixes |
| FT-104 | Draft caps | 11 | Passing | `supabase/tests/test_offsite_drafts.py`: Starter at 30 gets 402 naming Pro, nothing saved, no credit; two drafts at once never pass the cap |
| FT-105 | Pricing toggles | 9 | Passing | `apps/web/tests/pricing.test.tsx` and `e2e/public.spec.ts`: every price equals the plans configuration in USD/PKR and Monthly/Yearly |
| FT-106 | Email verification | 1 | Not written |  |
| FT-107 | Entitlements | 2 | Passing | `supabase/tests/test_entitlements.py` checks every gate and limit of Table 3.3 per plan; `supabase/tests/test_account_api.py` calls the routes. Each later route adds its own case |
| FT-108 | Usage ledger | 2 | Passing | `supabase/tests/test_account_api.py`, `supabase/tests/test_credits.py` (cycles, no rollover). Agency pooling: one pool per account; credits for five brands at once draw on one balance (`supabase/tests/test_agency.py`) |
| FT-109 | Payment webhooks | 8 | Passing | `supabase/tests/test_webhooks.py` (replay, double delivery, failed then retried, bad signature), `test_stripe_events.py`, `test_safepay.py` (Safepay unverified, D-075) |
| FT-110 | Plan changes | 8 | Passing (single brand) | `supabase/tests/test_plan_limits.py` (questions above the limit paused newest first and back on upgrade; archived brands stay archived). Agency part completes in Phase 12 |
| FT-111 | Credit charging | 2 | Passing | `supabase/tests/test_credits.py`: 100 retries generate once and charge once; failure charges nothing; monthly before top-up |
| FT-112 | Spot-checks | 3 | Passing | `supabase/tests/test_spot_checks.py`, `apps/web/tests/queries.test.tsx` |
| FT-113 | Brands | 12 | Passing | `supabase/tests/test_agency.py` (add, sixth refused, delete needs the domain, one-brand plans cannot delete) and `apps/web/e2e/agency.spec.ts` (add through setup, switch, delete after typing the domain; 360 px) |
| FT-114 | Lock states | 2 | Passing | `supabase/tests/test_plan_matrix.py` asks 25 locked features and the limits of all four plans. `apps/web/tests/locks.test.ts` picks the cheapest plan that unlocks a feature; `apps/web/e2e/settings.spec.ts` checks that a Free account sees "Needs Starter" on the Settings locks. The API side (402 with the plan) is FT-107. Each later screen adds its own locks |
| FT-115 | Trial | 8 | Replaced by D-138: no trial | `supabase/tests/test_plan_matrix.py` (a new account with a website stays on Free), `test_plan_limits.py` (a trial that was already running ends on Free with every row kept) |
| FT-116 | Top-ups | 8 | Passing | `supabase/tests/test_billing_api.py` (a paid plan needed, one-off checkout), `test_stripe_events.py` (credits granted once on the event), `test_safepay.py` (PKR, unverified) |
| FT-117 | Connections | 4 | Passing | `apps/web/e2e/settings.spec.ts` (Free locked), `apps/web/e2e/first-value.spec.ts` (connected rows, Disconnect, forged callback refused), `supabase/tests/test_google_api.py` (disconnect removes the token and, if asked, the data) |
| FT-118 | Notifications | 9 | Passing | `supabase/tests/test_notifications.py` and `test_weekly_email.py`: switching off or one-click unsubscribing stops the weekly email, also at send time; billing emails have no switch (D-080, D-083) |
| FT-119 | Security | 8 | Passing | `supabase/tests/test_profile_api.py` (sessions, sign out one or all), `test_second_factor.py`, `test_account_data.py` (export, delete with the typed domain), `apps/web/e2e/settings.spec.ts` |
| FT-120 | Retention | 8 | Passing (counting) | `supabase/tests/test_history_by_plan.py`: every screen shows what it would show if the old rows were deleted (D-139). `supabase/tests/test_account_data.py`: Free rows older than 30 days and Starter rows older than 6 months go when deletion is on; Pro keeps all; while `RETENTION_DELETE_ENABLED` is off nothing is deleted (Q-018) |

## Business-rule tests

| ID | Test | Phase | Status | Change to the SRS expectation |
|---|---|---|---|---|
| BR-T01 | Free user, site with 30 pages | 2 | Not written | Crawl stops at 10 pages, not 20 |
| BR-T02 | Path disallowed by robots.txt | 1 | Passing | `apps/api/tests/test_crawl.py`. The setup screen counts the closed paths |
| BR-T03 | Brand-specific prompt | 3 | Not written |  |
| BR-T04 | Starter user adds a third competitor | 5 | Passing | 402 naming Pro: `supabase/tests/test_competitors_api.py` |
| BR-T05 | Concurrent retries of one reservation | 2 | Passing | `supabase/tests/test_ledger.py` |
| BR-T06 | User A requests user B brand | 1 | Passing | `supabase/tests/test_brands_api.py` and NF-08 |
| BR-T07 | Brand never mentioned | 1 | Passing | `apps/api/tests/test_score.py` |
| BR-T08 | Prompt mention rate 0.5, 0.1 | 3 | Passing | `apps/api/tests/test_stats.py` (re-run rule) |
| BR-T09 | Generated number or new entity absent from the evidence store, protected element changed | 6 | Not written |  |
| BR-T10 | Dashboard and methodology page | 9 | Passing | Documentation page replaces the methodology page: `apps/web/tests/docs.test.tsx` checks the no-guarantee statement on every page; weights come from `GET /api/method` (D-082) |
| BR-T11 | Diagnosis and routing run, then a generation task where every edit is rejected | 6 | Not written |  |
| BR-T12 | Same user submits a sixth crawl job on one day | 2 | Not written | The daily limit is per brand, not per user (C-06) |

## Integration tests

| ID | Test | Phase | Status | Change to the SRS expectation |
|---|---|---|---|---|
| IT-01 | Log in and call a protected route | 1 | Not written |  |
| IT-02 | Create brand and crawl | 1 | Not written |  |
| IT-03 | Probe three engines | 3 | Not written |  |
| IT-04 | Run parsing and scoring | 1 | Not written |  |
| IT-05 | Run Accuracy Check | 3 | Not written |  |
| IT-06 | Rewrite with insufficient then enough credits | 6 | Not written |  |
| IT-07 | Upgrade plan | 8 | Not written |  |
| IT-08 | Weekly email and alert | 9 | Not written | The beat task, outbox and send run on fixtures with a mocked Resend (`test_weekly_email.py`). Real delivery needs Q-019; the score-change alert email (UC-24) is queued and composed in `test_alerts.py` (D-098) |
| IT-09 | Diagnose, route, pack, generate, validate, export, and measure on a fixture site | 6 | Not written |  |
| IT-10 | Google connection end to end | 4 | Not written | Named by FR-8.9 but missing from the SRS test tables. The Phase 4 exit check; waits for the Google client and test property (Q-015) |

## Non-functional tests

| ID | Test | Phase | Status | Change to the SRS expectation |
|---|---|---|---|---|
| NF-01 | Lighthouse on 100-page brand dashboard | 3 | Not written |  |
| NF-02 | Locust, 50 concurrent users | 3 | Not written |  |
| NF-03 | Timed crawl of 50-page site, 2 browsers | 1 | Not written |  |
| NF-04 | Hash distribution of 1,000 IDs | 3 | Not written |  |
| NF-05 | 100 simulated retries and failures | 2 | Passing | `supabase/tests/test_ledger.py`. The provider failures are simulated; repeat with real jobs in Phase 6 |
| NF-06 | Fault injection per provider | 1 | Not written |  |
| NF-07 | Uptime monitor for evaluation month | 9 | Not written |  |
| NF-08 | Two-account RLS test on every user table | 0c | Passing | `supabase/tests/test_isolation.py`. Covers every new table, or fails |
| NF-09 | TLS scan, secret scan in CI | 0b | Not written |  |
| NF-10 | Cache content audit | 3 | Not written |  |
| NF-11 | Data export and deletion request | 8 | Passing | `supabase/tests/test_account_data.py` (export holds only the account's rows; deletion cancels Stripe first and deletes nothing if Stripe still bills), `apps/web/e2e/settings.spec.ts` (export download, wrong then right confirmation) |
| NF-12 | Usability test, 5 users | 9 | Not written |  |
| NF-13 | UI inspection checklist | 1 | Not written |  |
| NF-14 | llm_calls audit and spend cap test | 2 | Passing | `supabase/tests/test_spend_caps.py`, `supabase/tests/test_measure.py` |
| NF-15 | Coverage report, CI review | 0b | Not written |  |
| NF-16 | Cross-browser smoke test | 0b | Not written |  |
| NF-17 | Cache hit-rate report | 3 | Not written |  |
| NF-18 | Fault-injection test | 6 | Not written |  |
| NF-19 | Run the same prompt set twice for the test brands under the same configuration | 3 | Not written |  |
| NF-20 | Run an Urdu and Roman Urdu prompt set through storage, probing, display, and matching | 3 | Not written |  |

## Tests added after Phase 14 (23 December 2026)

- **D-105, settings guard:** `apps/api/tests/test_settings.py`: local, Compose (only with `KYRO_IN_COMPOSE=1`), hosted, private and unreadable database addresses; Redis schemes, hosts and failover lists; the exact-host opt-ins, never read from `.env`; staging not held to local hosts; no password or host in the error. Passing.
- **D-106, access check command:** `supabase/tests/test_check_access_command.py` (local db-test only): the command on the local database, writes refused inside the check, a writable session refused, migration history complete, missing and unknown, the remote-host refusal and the exact-host opt-in. Passing.
- **D-107, fact guard:** `apps/api/tests/test_factguard.py`: qualifiers moved to the front or behind the price, fronted or dropped qualifiers not accepted, and the review's cross-clause and cross-price leak cases. Passing. Evaluation 3 now reports two held-out sets apart (`eval/reports/factguard.md`); on them the catch and false-alarm targets are **not met**.
- **D-110, interface:** `apps/web/tests/charts.test.ts` (round axis steps) is new. `queries`, `scan`, `improve` and `blog` tests and `e2e/first-value.spec.ts` open the new tabs or match the prototype's wording; what they check is the same. The comparison with the prototype was done by eye (`docs/UI_AUDIT.md`), with a script that checks every page for sideways scroll at 1280 and 360 px.

## Tests added on 25 December 2026 and later

- **D-113, sign-up and reset:** `apps/api/tests/test_human_check.py` (test keys only when local, refusal without real keys, anything but a clear yes refused, Cloudflare unreachable), `supabase/tests/test_sign_up.py` (name and terms from the sign-up, nonsense never stops one, the record cannot be written by a customer, terms in setup, the check before a free scan and not on a paid plan, one free scan for each website with four accounts at once, after deletion, and the backfill), `apps/web/tests/sign-up.test.tsx`, and a browser test of the whole reset in `apps/web/e2e/settings.spec.ts`. The browser tests use Cloudflare's test widget. Real keys were never used.
- **D-114, two-factor sign-in:** `supabase/tests/test_second_factor.py` (every route for customers and the console refuses a session that owes its code, odd token claims, the count of tries, the lost phone), `apps/web/tests/second-factor.test.tsx`, and `apps/web/e2e/settings.spec.ts` (a real code from a computed key: on, asked at sign-in and at a reset, off).
- **D-115, the index on the dashboard:** `supabase/tests/test_visibility.py` (the formula by hand, missing parts, an engine left out, up, down and within noise, weeks that cannot be compared), `supabase/tests/test_google_summary.py` (7, 30 and 90 days) and `apps/web/tests/dashboard.test.tsx`.
- **D-116, setup:** `supabase/tests/test_setup.py` (details, facts, topics, the plan's limit, the last step), `apps/web/tests/setup.test.tsx` and `apps/web/e2e/first-value.spec.ts` (all six steps with Back).
- **D-117, Improve Pages:** `apps/web/tests/improve.test.tsx` (hostile text is shown, never run; only accepted FAQs go into JSON-LD; Free cannot change facts), `supabase/tests/test_export.py` and `apps/web/e2e/first-value.spec.ts`.
- **D-118, Test new query:** `supabase/tests/test_spot_checks.py` (never in this week's score, counted once, no room, Free, queue down) and `apps/web/tests/queries.test.tsx`.
- **D-124, speed:** `supabase/tests/test_db_access.py` (another customer's rows hidden, writes refused in a read, rights gone after success, a broken query and an error in the middle). The page times in `PROGRESS.md` were measured by hand with a delay of 148 ms for each trip to the database.
- **D-125, Connections in setup:** `apps/web/tests/setup-connections.test.tsx` (none, each one, two, all three; signed in with GitHub; no repository chosen; Free; measuring off), `apps/web/tests/connect-place.test.ts` (back to setup or Settings, never to another address), `supabase/tests/test_github_api.py` (the only repository is chosen) and `apps/web/e2e/first-value.spec.ts`. Not tested against the real Google and GitHub from setup.
- **D-126, sign-in buttons:** `apps/web/tests/sign-up.test.tsx` and `apps/web/e2e/first-value.spec.ts` (shown on both pages, and a provider that is off says so).
