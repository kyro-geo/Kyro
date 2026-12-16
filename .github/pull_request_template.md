## Summary

<!-- What changes and why. Requirement IDs: FR, BR, UC, FT, D. -->

## Value loop

- Step served (measure, understand, act, verify, repeat):
- Decision or action it enables:
- How we will know it helped:

## Tests and evidence

<!-- Tests added and how to run them. Evidence from a real or recorded site. State what was not tested. -->

## Screenshots

<!-- For UI changes: light theme, dark theme and 360 px wide. Otherwise write "No UI change". -->

## Cost impact

<!-- New external calls, model IDs and expected cost per customer. Otherwise write "None". -->

## Risk

<!-- Low, medium or high. High-risk work needs the independent review result here (CLAUDE.md, Section 10). -->

## Records

<!-- Decisions, SRS changes and questions added. -->

## Self-review

- [ ] Honest: no placeholder numbers, no promised results, no implied causation
- [ ] Limits and feature gates are enforced on the server
- [ ] Retries are safe, and money and credits are exact
- [ ] External calls log their cost and respect the spend caps
- [ ] Crawled and generated text is treated as data; SSRF rules hold
- [ ] Every user table has Row Level Security
- [ ] Loading, empty, error and locked states exist
- [ ] No secrets or personal data in code, logs or fixtures
- [ ] `docs/PROGRESS.md` and `docs/TEST_STATUS.md` are up to date
