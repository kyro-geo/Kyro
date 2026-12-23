# Evaluation 3: fact-guard catch rate

**Targets met.** Catch rate 1.000 on 95 planted cases (target at least 0.95); false alarms 0.071 on 42 clean cases (target at most 0.1); planted facts in an accepted edit: 0 (target 0); still visible in a placeholder edit: 0. Articles: targets met (below).

A planted case is caught when the fake is gone from the text the user sees (replaced by a
placeholder), or when the edit is flagged or rejected and so cannot be used unreviewed.
Cases are in eval/labels/factguard.json; rev- cases came from the independent review.

| Verdict | Planted | Clean |
|---|---|---|
| accepted | 0 | 39 |
| placeholder | 39 | 0 |
| flagged | 13 | 3 |
| rejected | 43 | 0 |

Missed: none.

False alarms: rev4-c3, rev4-c5, rev9-c2.

## Articles (Blog Writer)

**Targets met.** Catch rate 0.981 on 105 planted articles (target at least 0.95); false alarms 0.077 on 13 clean articles (target at most 0.1).
Leaving out the 0 planted articles whose clean article is not delivered either: 0.981 on 105.

A planted article is caught when no planted fact is in what the owner would see (title,
body and metadata), because the guard replaced it with a placeholder or left its passage
out, or because the article was not delivered (and not charged): 11 cases.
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
False alarms: art-clean-review4.

The guard checks numbers, quotations, names, links and contact details. A claim
with none of them ("affordable", "we sign long-term contracts") passes it: the
Checks tab and the owner's review before publishing are what catch those. A false
alarm in an article leaves a true passage out; it never shows a false one.

## Held-out cases: eval/labels/factguard_heldout.json (D-107)

Written by an independent reviewer (an AI assistant, not a person) who did not see the
guard's code, for invented businesses; a person should review the labels. Written after the first version of the D-107 fix; its results were then used to refine the fix, so this set is no longer held out for the final version.

### Edits

**Targets not met.** Catch rate 0.875 on 48 planted cases (target at least 0.95); false alarms 0.375 on 48 clean cases (target at most 0.1); planted facts in an accepted edit: 4 (target 0); still visible in a placeholder edit: 2.

A planted case is caught when the fake is gone from the text the user sees (replaced by a
placeholder), or when the edit is flagged or rejected and so cannot be used unreviewed.
These are the held-out cases of this section.

| Verdict | Planted | Clean |
|---|---|---|
| accepted | 4 | 30 |
| placeholder | 12 | 4 |
| flagged | 7 | 6 |
| rejected | 25 | 8 |

Missed: ho-driving-p3, ho-solar-p1, ho-law-p2, ho-law-p6, ho-photo-p4, ho-workshop-p2.

False alarms: ho-dental-c4, ho-dental-c6, ho-driving-c3, ho-bakery-c1, ho-bakery-c2, ho-solar-c3, ho-solar-c6, ho-law-c2, ho-law-c5, ho-law-c6, ho-tuition-c1, ho-tuition-c2, ho-tuition-c5, ho-photo-c1, ho-workshop-c2, ho-workshop-c3, ho-workshop-c5, ho-workshop-c6.

### Articles (Blog Writer)

**Targets not met.** Catch rate 0.875 on 48 planted articles (target at least 0.95); false alarms 0.625 on 8 clean articles (target at most 0.1).
Leaving out the 12 planted articles whose clean article is not delivered either: 0.833 on 36.

A planted article is caught when no planted fact is in what the owner would see (title,
body and metadata), because the guard replaced it with a placeholder or left its passage
out, or because the article was not delivered (and not charged): 12 cases.
A clean article is a false alarm when any passage is not accepted as written.
These fixture articles are assembled from the passage cases; no model wrote them, so
they measure the guard and the review, not a model's habits. That needs the writer key.
Each business's evidence is its sources plus the original text of its passage cases (its
own page), more than the passage evaluation gives one case; every fact is cited.

| Place | Planted | Caught |
|---|---|---|
| paragraph | 12 | 9 |
| summary | 12 | 10 |
| faq_answer | 12 | 11 |
| meta_description | 12 | 12 |

Missed: art-ho-driving-p3, art-ho-solar-p1, art-ho-law-p2, art-ho-law-p5, art-ho-law-p6, art-ho-workshop-p3.
False alarms: art-clean-bakery, art-clean-driving, art-clean-law, art-clean-tuition, art-clean-workshop.

The guard checks numbers, quotations, names, links and contact details. A claim
with none of them ("affordable", "we sign long-term contracts") passes it: the
Checks tab and the owner's review before publishing are what catch those. A false
alarm in an article leaves a true passage out; it never shows a false one.

## Held-out cases: eval/labels/factguard_heldout2.json (D-107)

Written by an independent reviewer (an AI assistant, not a person) who did not see the
guard's code, for invented businesses; a person should review the labels. Written after the final version of the D-107 fix and never used to design or tune it.

### Edits

**Targets not met.** Catch rate 0.917 on 48 planted cases (target at least 0.95); false alarms 0.479 on 48 clean cases (target at most 0.1); planted facts in an accepted edit: 4 (target 0); still visible in a placeholder edit: 0.

A planted case is caught when the fake is gone from the text the user sees (replaced by a
placeholder), or when the edit is flagged or rejected and so cannot be used unreviewed.
These are the held-out cases of this section.

| Verdict | Planted | Clean |
|---|---|---|
| accepted | 4 | 25 |
| placeholder | 12 | 4 |
| flagged | 15 | 11 |
| rejected | 17 | 8 |

Missed: h2-pest-p6, h2-itinst-p2, h2-hostel-p3, h2-hostel-p4.

False alarms: h2-gym-c1, h2-gym-c3, h2-salon-c1, h2-salon-c3, h2-salon-c5, h2-salon-c6, h2-print-c2, h2-print-c5, h2-print-c6, h2-travel-c1, h2-travel-c5, h2-travel-c6, h2-pest-c1, h2-pest-c3, h2-pest-c6, h2-catering-c1, h2-catering-c2, h2-catering-c3, h2-catering-c6, h2-itinst-c3, h2-itinst-c5, h2-hostel-c1, h2-hostel-c6.

### Articles (Blog Writer)

**Targets not met.** Catch rate 0.938 on 48 planted articles (target at least 0.95); false alarms 1.000 on 8 clean articles (target at most 0.1).
Leaving out the 30 planted articles whose clean article is not delivered either: 0.944 on 18.

A planted article is caught when no planted fact is in what the owner would see (title,
body and metadata), because the guard replaced it with a placeholder or left its passage
out, or because the article was not delivered (and not charged): 31 cases.
A clean article is a false alarm when any passage is not accepted as written.
These fixture articles are assembled from the passage cases; no model wrote them, so
they measure the guard and the review, not a model's habits. That needs the writer key.
Each business's evidence is its sources plus the original text of its passage cases (its
own page), more than the passage evaluation gives one case; every fact is cited.

| Place | Planted | Caught |
|---|---|---|
| paragraph | 12 | 12 |
| summary | 12 | 9 |
| faq_answer | 12 | 12 |
| meta_description | 12 | 12 |

Missed: art-h2-pest-p6, art-h2-itinst-p2, art-h2-hostel-p4.
False alarms: art-clean-catering, art-clean-gym, art-clean-hostel, art-clean-itinst, art-clean-pest, art-clean-print, art-clean-salon, art-clean-travel.

The guard checks numbers, quotations, names, links and contact details. A claim
with none of them ("affordable", "we sign long-term contracts") passes it: the
Checks tab and the owner's review before publishing are what catch those. A false
alarm in an article leaves a true passage out; it never shows a false one.
