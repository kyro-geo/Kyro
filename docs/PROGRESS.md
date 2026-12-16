# Progress

Read this first in every session, then `BACKLOG.md`, `DECISIONS.md` and `QUESTIONS.md`.

## Next task

**Phase 0b: the monorepo scaffold, local Docker and CI.** Start it in a new session, on a branch from an up-to-date `main`. The tasks are listed in `BACKLOG.md` under Phase 0b. Do not start the database schema (Phase 0c) in that session.

## Status of modules

Values: **not started**, **demo-ready**, **launch-ready**.

| Module | Status | First phase | Complete in |
|---|---|---|---|
| M1 Web Crawler | not started | 1 | 3 |
| M2 Query Simulator (measurement) | not started | 1 | 3 |
| M3 Competitor Intelligence | not started | 5 | 12 |
| M4 Content Optimizer (Improve Pages) | not started | 6 | 7 |
| M5 Blog Writer | not started | 10 | 10 |
| M6 Page Builder | not started | 13 | 13 |
| M7 Off-Site | not started | 11 | 11 |
| M8 Reports and Analysis | not started | 1 | 14 |
| M9 Public site | not started | 9 | 9 |
| M10 Accounts, plans and billing | not started | 1 | 12 |
| Admin console | not started | 2 | 9 |

## Status of phases

| Phase | Status |
|---|---|
| 0a Plan and documents | done on 17 December 2026 |
| 0b Scaffold and CI | next |
| 0c Schema and Row Level Security | not started |
| 1 to 14 | not started |

## Session log

### Phase 0a, 16 to 17 December 2026

- **What works for a real user:** nothing yet. There is no application code.
- **Delivered:** the implementation plan; a searchable copy of the SRS; decisions, questions, backlog, test status and SRS changes; scripts to convert the SRS and to check that every ID is in the plan.
- **Tests:** no automated tests. `python scripts/check_plan_coverage.py` passes: 108 FRs, 53 BRs, 36 use cases, 18 screens, 55 routes, 20 NFRs and 181 tests are mapped.
- **Decisions:** D-001 to D-020.
- **Measured costs:** none. No paid API was called.
- **Known gaps and risks:**
  - Gemini's terms may rule out how Kyro uses it, and Free depends on it (D-011, Q-003).
  - The submission date is unknown (Q-001).
  - `main` is not protected (Q-002).
  - The prototype was read as code and not yet compared visually.
  - OpenAI's, Perplexity's and Anthropic's terms have not been checked.
- **Pull request:** https://github.com/kyro-geo/Kyro/pull/1, from branch `phase-0a/plan`. No checks ran, because CI does not exist until Phase 0b.
