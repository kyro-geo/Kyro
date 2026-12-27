# Evaluation

The status of every evaluation in CLAUDE.md Section 9. A result is reported only when it was measured. "Not run" gives the reason and what is needed. "Fixture only" means the code was measured on made-up or hand-written data, not on real customers' sites, answers or costs.

Data as of 23 December 2026. No real customer, real engine answer or real cost exists yet: no engine key has been supplied (Q-006, Q-021) and no pilot business or labeller has been named (Q-009). Phase 14 started without them, as the team chose (D-103). The pilot steps are in `docs/runbooks/pilot.md`.

Run everything with `make eval` (or `uv run python eval/harness.py <name>`). The reports are written to `eval/reports/`. Nothing in the harness calls a paid API.

## Summary

| # | Evaluation | Status | Result | Report |
|---|---|---|---|---|
| 1 | Mention, rank and sentiment parsing | Not run | Needs 100 labelled real answers | `eval/reports/parse.md` |
| 2 | Accuracy Check | Not run | Needs 50 real claims, two labellers | `eval/reports/accuracy.md` |
| 3 | Fact-guard catch rate | Fixture only | Old set: targets met (D-107). Held-out sets: catch and false alarms miss their targets | `eval/reports/factguard.md` |
| 4 | Edit-quality gates | Fixture only | Shares on the fact-guard cases; no real run; no jump alert yet | `eval/reports/factguard.md` |
| 5 | Diagnosis | Fixture only | Unit tests on known-problem pages; the real-site corpus is not built | `apps/api/tests/test_diagnose.py` |
| 6 | JSON-LD validity | Fixture only | 28 of 28 pass (target 100%) | `eval/reports/jsonld.md` |
| 7 | Repeatability | Not run | Needs a real week of measurement | `eval/reports/repeatability.md` |
| 8 | API answers versus the consumer app | Not run | Needs 30 questions compared by hand | `eval/reports/api_gap.md` |
| 9 | Page Builder thresholds | Fixture only | Calibrated on 48 made-up pages; held-out accuracy 0.812 | `eval/reports/page_builder.md` |
| 10 | Cost per task and per customer | Not run | No `llm_calls` rows; the comparison with the pricing model is built | `eval/reports/costs.md` |
| 11 | Held-out study | Not run | Needs pilot sites; the method is checked by simulation and by hand | `eval/reports/w01_verdict.md` |
| 12 | Time to first value | Not run | Needs 10 real sign-ups on the main database | `eval/reports/ttfv.md` |

**Phase 14 exit check:** "`docs/EVALUATION.md` complete; margins inside targets, or a pricing proposal in `QUESTIONS.md`." **Not passed.** This file lists every evaluation, but margins cannot be judged without measured costs (evaluation 10), and no pricing proposal is made on estimates alone.

## 1. Mention, rank and sentiment parsing

- **Status:** Not run.
- **Why:** there are no real engine answers to label (Q-006), and no labellers (Q-009).
- **Built:** the harness (`parse`), the label format (`eval/labels/README.md`) and the export of answers to label (`eval/export_answers.py`).
- **Target:** mention accuracy at least 0.95; rank accuracy and sentiment macro-F1 reported.
- **To run:** pilot runbook, section 4, step 2.

## 2. Accuracy Check

- **Status:** Not run.
- **Why:** no real claims, and no two labellers (Q-006, Q-009).
- **Built:** the harness (`accuracy`): precision and recall of "contradicted", and Cohen's kappa between the labellers, checked by hand in `eval/tests/test_harness.py`.
- **To run:** pilot runbook, section 4, step 3. The quality figures then go into the Accuracy Check tab.

## 3. Fact-guard catch rate

- **Status:** Fixture only. The guard is code, so this is its real behaviour on these cases. The writing model has never run with a key (Q-021), so the model's own rate of unsupported claims is not measured.
- **Edits (Improve Pages):** catch rate 1.000 on 95 planted cases (target at least 0.95). False alarms 0.095 on 42 clean cases (target at most 0.10). No planted fact in an accepted edit. **Targets met.**
- **Edits, after D-107:** catch rate 1.000; false alarms 0.071 on 42 clean cases.
- **Articles (Blog Writer):** catch rate 0.981 on 105 planted articles (target met). False alarms 0.077 on 13 clean articles after D-107 (0.154 before): **targets met on this set.** The one left (review4) adds "same-day" and "from home", which the evidence lacks; Q-025 asks whether its label is wrong. Two planted cases in FAQ answers were missed (art-agency-04, art-clinic-10).
- **Held-out sets (D-107), not met:** two sets of 96 cases written after the fix by an AI reviewer that did not see the guard's code. On the one never used to change the guard: edits catch 0.917 and false alarms 0.479; articles catch 0.938 and false alarms 1.000 (8 of 8 clean articles lose a passage); 4 planted qualifiers reach an accepted edit ("including stamp duty", "non-refundable", "for all students", a changed day range). **The targets hold only on cases written alongside the guard.** The causes and the next steps are in D-107 and `BACKLOG.md`.
- **Known limit:** claims without a number, quotation, name, link or contact ("affordable") pass the guard (`BACKLOG.md`).
- **Re-run:** whenever a model or prompt changes, and on 20 real generated articles once `ANTHROPIC_API_KEY` exists (Q-021).

## 4. Edit-quality gates

- **Status:** Fixture only.
- **On the fact-guard cases:** of 42 clean edits, 38 accepted, 3 flagged and 1 rejected; of 95 planted edits, 39 had the fake replaced by a placeholder, 13 were flagged and 43 rejected.
- **Not built:** the per-run shares from real edits (the `edits` table) and the alert when a share jumps (`BACKLOG.md`, Phase 14).
- **Why not run:** no real edit exists (Q-021).

## 5. Diagnosis

- **Status:** Fixture only.
- **Measured:** `apps/api/tests/test_diagnose.py` builds known-problem pages (JavaScript only, blocked by robots, no answer-first summary, vague wording, error pages) and checks the exact flags and priorities. All pass in CI. The Website Scan checks are in `test_crawl.py`, `test_readiness.py` and `test_sitemaps.py`.
- **Not built:** the real-site corpus of about 20 saved Pakistani sites. Saved sites are other people's work and stay out of this public repository (D-020); where to keep them privately is open (`BACKLOG.md`).
- **Known gap:** pages that need JavaScript are reported, not read (D-029).

## 6. JSON-LD validity

- **Status:** Fixture only.
- **Result:** 28 of 28 generated blocks pass the schema.org type check (target 100%). 13 are complete; the others carry marked placeholders for facts Kyro does not have.
- **Next:** re-run on every block generated during the pilot.

## 7. Repeatability

- **Status:** Not run.
- **Why:** it needs the same panel measured twice in one week on real engines (Q-006). The pairs come from the export; no labels are needed.
- **Related, simulated:** `eval/reports/w02_bands.md` checks how often the Measured Score's 95% band holds the true rate on simulated panels (D-044). That is a property of the method, not a measurement of the engines.

## 8. API answers versus the consumer app

- **Status:** Not run.
- **Why:** no engine key and no one to compare 30 questions by hand (Q-006, Q-009).
- **Shown meanwhile:** the dashboard's standing note says the answers come from the engine maker's official API and that the engine's own app can answer differently (`apps/web/app/dashboard/view.tsx`). No equivalence is claimed.

## 9. Page Builder thresholds

- **Status:** Fixture only (made-up businesses, one labeller).
- **Result:** 48 labelled pages in 6 batches (26 good, 22 thin). The starting thresholds (similarity 0.85, unique share 0.18, 3 facts) are kept, because no fitted choice beat them on held-out batches. Held-out accuracy 0.812 (balanced 0.795). No good page flagged; 13 of 22 thin pages flagged (D-102).
- **Next:** about 50 real pilot pages labelled by two people (Q-009, Q-024).

## 10. Cost per task and per customer

- **Status:** Not run. No paid API has been called, so `llm_calls` holds no real rows.
- **Built:** `eval/export_pilot.py` and `harness.py costs`. Per plan: the median and highest cost per account per 30 days, the estimated payment fee, the margin, and the CLAUDE.md Section 11 estimates side by side; and a breakdown by purpose and exact model. It reports "Not run" until it has at least 7 days of calls.
- **Planned figures to compare with (estimates, not results):** Starter $6.67 full / $5.20 typical (65% / 73%); Pro $19.97 / $15.42 (59% / 69%); Agency $44.54 / $34.90 (55% / 65%).
- **Targets:** on USD plans, at least 55% at full use and 65% at typical use. If a plan falls short, a pricing proposal goes into `QUESTIONS.md`.

## 11. Held-out study

- **Status:** Not run. It needs pilot sites with published changes, 3 or more weekly snapshots after each change (Q-009).
- **The method is checked, not the outcome:**
  - the simulation `eval/w01_verdict.py` (`eval/reports/w01_verdict.md`) compares seven methods on modelled data; the shipped method's share of false verdicts stays at or under 0.048 in all 21 simulated scenarios (target at most 0.05); the highest shares come with uncertain questions and drift on all engines (D-070);
  - `docs/results_hand_calculation.md` works six fixtures by hand, and the tests check each number;
  - "Too early" is shown under 3 snapshots.
- **Next:** every verdict from the pilot, with its band, including "Unclear" and "Too early".

## 12. Time to first value

- **Status:** Not run. Sign-up is open on the live site and a few accounts of the team exist, but no pilot business has signed up. The main database has all 47 migrations (27 December 2026), and the API and worker run on a team computer (D-140). No engine has been called with a real key, so no account has a measured snapshot (Q-006).
- **Built:** `harness.py ttfv`: p50 and p90 minutes from URL to the readiness score and to the first measured snapshot, and how many arrived within 10 minutes. Brands without a snapshot count as not reached, so they are not hidden.
- **Only earlier measurement:** in Phase 1, one public site (python.org) on a local computer showed readiness after 21 seconds. That run had no engine key, so no snapshot, and it is not a customer sign-up.

## Pilot feedback

No pilot has run. Owners' feedback, without names, goes here week by week (`docs/runbooks/pilot.md`, section 3).
