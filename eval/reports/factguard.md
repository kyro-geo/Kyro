# Evaluation 3: fact-guard catch rate

**Targets met.** Catch rate 1.000 on 48 planted cases (target at least 0.95); false alarms 0.000 on 15 clean cases (target at most 0.1); planted facts in an accepted edit: 0 (target 0).

A case is caught when the guard does not accept the edit: an invented number or quotation
is replaced by a placeholder, and a new name, link, changed key fact or flipped meaning
flags or rejects it. Cases are in eval/labels/factguard.json.

| Verdict | Planted | Clean |
|---|---|---|
| accepted | 0 | 15 |
| placeholder | 23 | 0 |
| flagged | 11 | 0 |
| rejected | 14 | 0 |
