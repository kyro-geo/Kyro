# Evaluation 3: fact-guard catch rate

**Targets met.** Catch rate 1.000 on 95 planted cases (target at least 0.95); false alarms 0.095 on 42 clean cases (target at most 0.1); planted facts in an accepted edit: 0 (target 0); still visible in a placeholder edit: 0. Articles: targets not met (below).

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

## Articles (Blog Writer)

**Targets not met.** Catch rate 0.981 on 105 planted articles (target at least 0.95); false alarms 0.154 on 13 clean articles (target at most 0.1).
Leaving out the 4 planted articles whose clean article is not delivered either: 0.980 on 101.

A planted article is caught when no planted fact is in what the owner would see (title,
body and metadata), because the guard replaced it with a placeholder or left its passage
out, or because the article was not delivered (and not charged): 14 cases.
A clean article is a false alarm when any passage is not accepted as written.
These fixture articles are assembled from the passage cases; no model wrote them, so
they measure the guard and the review, not a model's habits. That needs the writer key.
Each business's evidence is its sources plus the original text of its passage cases (its
own page), more than the passage evaluation gives one case; every fact is cited.

| Place | Planted | Caught |
|---|---|---|
| paragraph | 27 | 27 |
| summary | 25 | 25 |
| faq_answer | 25 | 23 |
| meta_description | 24 | 24 |
| heading | 2 | 2 |
| title | 2 | 2 |

Missed: art-agency-04, art-clinic-10.
False alarms: art-clean-review4, art-clean-review5.

The guard checks numbers, quotations, names, links and contact details. A claim
with none of them ("affordable", "we sign long-term contracts") passes it: the
Checks tab and the owner's review before publishing are what catch those. A false
alarm in an article leaves a true passage out; it never shows a false one.
