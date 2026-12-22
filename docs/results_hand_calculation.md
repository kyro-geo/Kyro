# Results verdicts: the fixtures and their hand calculation

The Phase 7 exit check: "fixture verdicts match a hand calculation, and 'Too early' is shown under 3 snapshots". This file is the hand calculation. `apps/api/tests/test_verdict.py` runs the same fixtures through `kyro_api.verdict.decide` and checks every number below to 3 decimals. The method is D-070.

Notation for one question: before `a1/n1` (first runs that named the brand, of all first runs in the weeks before the change), after `a2/n2`. Its change is `d = a2/n2 - a1/n1`. A group's numbers are the mean of its questions' `d`, and the sample variance `s²` of those `d` (divided by `n - 1`).

The steps (D-070):

1. Under 3 weekly snapshots after the live week: Too early.
2. Fewer than 2 counted questions in a group: Unclear (before and after only: No visible change yet).
3. Net change = mean `d` of the changed questions - mean `d` of the held-out questions.
4. Spread variance = `s²_c / q_c + s²_h / q_h` (q = questions in the group). If it is 0 (every question moved by exactly the same amount): Unclear, no band.
5. Floor variance (Algorithm 10, line 4) = the sum of `p (1 - p) / n` over the four pooled rates. A pooled count of 0 or n is counted as `(k + 1) / (n + 2)` with `n + 2` runs (Agresti-Caffo), so that a few answers never look certain. Only fixture 6 has such a count.
6. Two half-widths: Welch = t(1 - α/2, Welch df) × sqrt(spread); pooled = z(1 - α/2) × sqrt(floor). The band is net ± the wider one.
7. α = 0.05 / T for T changes under test at once. Helped if the band is above 0 and the changed questions' own mean change is above 0; Lower if the band is below 0 and their own change is below 0; otherwise Unclear.

## Fixture 1: a small page, 3 changed and 4 held-out questions (floor applies)

One engine, 4 weeks before and 3 weeks after.

| Group | Question | Before | After | d |
|---|---|---|---|---|
| Changed | q1 | 0/4 | 3/3 | 1.0000 |
| Changed | q2 | 1/4 | 3/3 | 0.7500 |
| Changed | q3 | 0/4 | 2/3 | 0.6667 |
| Held out | q4 | 0/4 | 0/3 | 0.0000 |
| Held out | q5 | 1/4 | 1/3 | 0.0833 |
| Held out | q6 | 2/4 | 1/3 | -0.1667 |
| Held out | q7 | 0/4 | 0/3 | 0.0000 |

- Mean d: changed (1 + 0.75 + 0.6667) / 3 = 0.80556; held out (0 + 0.08333 - 0.16667 + 0) / 4 = -0.02083. Net = 0.82639.
- s²: changed (0.19444² + 0.05556² + 0.13889²) / 2 = 0.030093, over 3 = 0.010031. Held out (0.02083² + 0.10417² + 0.14583² + 0.02083²) / 3 = 0.010995, over 4 = 0.002749. Spread = 0.012780.
- Pooled: changed 1/12 → 8/9, held out 3/16 → 2/12. Floor = 0.08333 × 0.91667 / 12 + 0.88889 × 0.11111 / 9 + 0.1875 × 0.8125 / 16 + 0.16667 × 0.83333 / 12 = 0.006366 + 0.010974 + 0.009521 + 0.011574 = 0.038435.
- Welch df = 0.012780² / (0.010031² / 2 + 0.002749² / 3) = 3.092, t = 3.130 (between 3.182 at df 3 and 2.776 at df 4), Welch half-width = 3.130 × 0.11305 = 0.35381. Pooled half-width = 1.95996 × sqrt(0.038435) = 1.95996 × 0.19605 = 0.38425. The pooled one is wider.
- Band = 0.82639 ± 0.38425 = **0.44214 to 1.21064**. Above zero, and the page's own rate rose (+0.806): **Helped**. The band can pass +100 points because a difference of two changes ranges from -200 to +200 points.
- With 2 snapshots instead of 3: **Too early**, no band.

## Fixture 2: the SRS fixture (FR-8.8): 3/30 → 14/30 against 3/30 → 5/30

10 changed and 10 held-out questions, one engine, 3 weeks on each side.

| Changed question | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Before | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| After | 3/3 | 3/3 | 2/3 | 2/3 | 2/3 | 1/3 | 1/3 | 0/3 | 0/3 | 0/3 |

| Held-out question | 1 | 2 | 3 | 4 | 5 to 10 |
|---|---|---|---|---|---|
| Before | 1/3 | 1/3 | 1/3 | 0/3 | 0/3 each |
| After | 2/3 | 1/3 | 1/3 | 1/3 | 0/3 each |

- Pooled: changed 3/30 → 14/30, held out 3/30 → 5/30. Net = (0.46667 - 0.1) - (0.16667 - 0.1) = **0.30000** (30 points).
- Changed d: 0.6667, 0.6667, 0.3333, 0.6667, 0.6667, 0.3333, 0.3333, 0, 0, 0; mean 0.36667; s² = 0.08519, over 10 = 0.008519. Held-out d: 0.3333, 0, 0, 0.3333, 0 × 6; mean 0.06667; s² = 0.01975, over 10 = 0.001975. Spread = 0.010494.
- Floor = 0.1 × 0.9 / 30 + 0.46667 × 0.53333 / 30 + 0.1 × 0.9 / 30 + 0.16667 × 0.83333 / 30 = 0.003 + 0.008296 + 0.003 + 0.004630 = 0.018926.
- Welch df = 0.010494² / (0.008519² / 9 + 0.001975² / 9) = 12.96, t = 2.161, Welch half-width = 2.161 × sqrt(0.010494) = 0.22137. Pooled half-width = 1.95996 × 0.13757 = 0.26964: wider.
- Band = 0.30 ± 0.26964 = **0.03036 to 0.56964**. The page's own rate rose (+0.367): **Helped**, with the hand-computed band of Algorithm 10, as FT-91 asks.
- The same change with T = 2 changes under test at once: α = 0.025. Pooled half-width = 2.24140 × 0.13757 = 0.30835; Welch = 2.534 × 0.10244 = 0.25954. Band = 0.30 ± 0.30835 = **-0.00835 to 0.60835**. **Unclear**: one lucky result among two is not called a win.
- With 2 snapshots: **Too early** (FT-92).

## Fixture 3: questions that disagree (spread applies)

Two of the changed questions moved against the others, as after an engine model change. One engine, 4 weeks before and 3 after.

| Group | Before | After | d |
|---|---|---|---|
| Changed | 0/4, 0/4, 0/4, 0/4, 4/4 | 3/3, 3/3, 0/3, 3/3, 1/3 | 1, 1, 0, 1, -0.6667 |
| Held out | 0/4, 1/4, 4/4, 0/4, 2/4 | 0/3, 1/3, 3/3, 0/3, 0/3 | 0, 0.0833, 0, 0, -0.5 |

- Mean d: changed 0.46667, held out -0.08333. Net = **0.55000**.
- s²: changed 0.58889, over 5 = 0.11778; held out 0.05556, over 5 = 0.01111. Spread = 0.12889.
- Floor (changed 4/20 → 10/15, held out 7/20 → 4/15) = 0.008 + 0.014815 + 0.011375 + 0.013037 = 0.047227. Pooled half-width = 1.95996 × 0.21732 = 0.42593.
- SE = sqrt(0.12889) = 0.35901. Welch df = 0.12889² / (0.11778² / 4 + 0.01111² / 4) = 4.748. t(0.975, 4.748) = 2.612 (between 2.776 at df 4 and 2.571 at df 5). Welch half-width = 0.93776: wider.
- Band = 0.55 ± 0.93776 = **-0.38779 to 1.48779**. **Unclear**: a large average change, but the questions do not agree.

## Fixture 4: no held-out page (before and after only)

Fixture 1's changed questions alone. Spread = 0.010031, df = 2, t = 4.303, Welch half-width = 4.303 × 0.10015 = 0.43094. Floor = 0.006366 + 0.010974 = 0.017340, pooled half-width = 1.95996 × 0.13168 = 0.25809. Welch is wider: band = 0.80556 ± 0.43094 = **0.37463 to 1.23648**. Never Helped without held-out pages (BR-36): **Higher after you published**, labelled weaker evidence.

## Fixture 5: one changed question

A page that answers one tracked question cannot show the spread of its questions' changes: **Unclear**, with the reason "too few questions", and no band.

## Fixture 6: the page's own rate fell, the unchanged pages fell further

One engine, 4 weeks before and 3 after.

| Group | Before | After | d |
|---|---|---|---|
| Changed | 4/4, 4/4, 4/4 | 3/3, 3/3, 2/3 | 0, 0, -0.3333 |
| Held out | 4/4, 4/4, 4/4 | 0/3, 0/3, 1/3 | -1, -1, -0.6667 |

- Mean d: changed -0.11111 (the page's own rate fell), held out -0.88889. Net = **0.77778**.
- s²: changed 0.037037, over 3 = 0.012346; held out 0.037037, over 3 = 0.012346. Spread = 0.024691, SE = 0.15713, Welch df = 0.024691² / (2 × 0.012346² / 2) = 4, t = 2.776, Welch half-width = 0.43627.
- Floor: both before counts are 12/12, so each is counted as 13/14 over 14 runs (Agresti-Caffo): 0.92857 × 0.07143 / 14 = 0.004738, twice. Changed after 8/9: 0.010974; held out after 1/9: 0.010974. Floor = 2 × 0.004738 + 2 × 0.010974 = 0.031423, pooled half-width = 1.95996 × 0.17727 = 0.34744. Welch is wider.
- Band = 0.77778 ± 0.43627 = **0.34150 to 1.21405**: above zero. But the page's own rate fell, so the verdict is **Unclear**, with the reason "own rate opposite". Kyro does not call a change Helped because the unchanged pages fell further.
