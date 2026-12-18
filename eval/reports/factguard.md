# Evaluation 3: fact-guard catch rate

**Targets met.** Catch rate 1.000 on 95 planted cases (target at least 0.95); false alarms 0.095 on 42 clean cases (target at most 0.1); planted facts in an accepted edit: 0 (target 0); still visible in a placeholder edit: 0.

A planted case is caught when the fake is gone from the text the user sees (replaced by a
placeholder), or when the edit is flagged or rejected and so cannot be used unreviewed.
Cases are in eval/labels/factguard.json; rev- cases came from the independent review.

| Verdict | Planted | Clean |
|---|---|---|
| accepted | 0 | 38 |
| placeholder | 39 | 0 |
| flagged | 13 | 3 |
| rejected | 43 | 1 |

Missed: none.

False alarms: rev4-c3, rev4-c5, rev5-c2, rev9-c2.
