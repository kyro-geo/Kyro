# Evaluation 9: Page Builder quality thresholds

**Calibrated.** 48 labelled pages in 6 batches (22 thin, 26 good; 0 more rows were rejected by row validation and never reach the checks). Similarity is measured on the text that changes per page. Kept: the starting values: the grid search's thresholds did worse on held-out batches (balanced accuracy 0.748 against 0.795). Thresholds: similarity above 0.85, unique share below 0.18, fewer than 3 facts. Held-out accuracy 0.812 (balanced 0.795), thin pages flagged 0.591, good pages flagged 0.000. The same values on whole pages gave 0.729.

One labeller and fictional businesses: re-calibrate on pilot sites (Q-009). The pages are scored as the checks see them before any credit is used, without the opening the model writes later. The held-out figure is the honest one: the all-pages figure is measured on the pages the thresholds were chosen on.

Two ways to measure similarity:

| Thresholds | Accuracy | Balanced accuracy | Thin pages flagged | Good pages flagged |
|---|---|---|---|---|
| whole pages: start (0.85, 0.18, 3) | 0.729 | 0.729 | 0.727 | 0.269 |
| whole pages: chosen (0.86, 0.24, 3), all pages | 0.854 | 0.862 | 0.955 | 0.231 |
| whole pages: chosen on the other batches (leave one batch out) | 0.708 | 0.717 | 0.818 | 0.385 |
| the text that changes per page: start (0.85, 0.18, 3) | 0.812 | 0.795 | 0.591 | 0.000 |
| the text that changes per page: chosen (0.82, 0.24, 3), all pages | 0.875 | 0.878 | 0.909 | 0.154 |
| the text that changes per page: chosen on the other batches (leave one batch out) | 0.750 | 0.748 | 0.727 | 0.231 |

Each check alone, at the kept values (the text that changes per page):

| Check | Accuracy | Balanced accuracy | Thin pages flagged | Good pages flagged |
|---|---|---|---|---|
| Similarity | 0.542 | 0.500 | 0.000 | 0.000 |
| Unique share | 0.771 | 0.750 | 0.500 | 0.000 |
| Unique facts | 0.667 | 0.636 | 0.273 | 0.000 |

What the grid search chose with each batch left out:

| Batch left out | Similarity | Unique share | Facts | Accuracy on it |
|---|---|---|---|---|
| agency-audiences | 0.85 | 0.24 | 3 | 0.750 |
| audit-areas | 0.82 | 0.24 | 3 | 0.875 |
| cake-cities | 0.82 | 0.24 | 3 | 0.625 |
| dental-services | 0.82 | 0.18 | 3 | 0.750 |
| plumber-areas | 0.82 | 0.24 | 3 | 0.750 |
| school-cities | 0.85 | 0.30 | 3 | 0.750 |

Every page:

| Batch | Value | Label | Similarity | Unique share | Facts | Flags (kept values) |
|---|---|---|---|---|---|---|
| audit-areas | Gulberg III | good | 0.408 | 0.340 | 4 | none |
| audit-areas | DHA Phase 5 | good | 0.399 | 0.314 | 4 | none |
| audit-areas | Johar Town | good | 0.721 | 0.309 | 4 | none |
| audit-areas | Model Town | thin | 0.721 | 0.214 | 3 | none |
| audit-areas | Township | thin | 0.306 | 0.125 | 3 | low_unique_share |
| audit-areas | Cantt | good | 0.474 | 0.206 | 4 | none |
| audit-areas | Bahria Town | thin | 0.412 | 0.123 | 1 | low_unique_share, few_facts |
| audit-areas | Iqbal Town | thin | 0.470 | 0.151 | 3 | low_unique_share |
| dental-services | Teeth whitening | good | 0.481 | 0.348 | 4 | none |
| dental-services | Root canal treatment | good | 0.734 | 0.391 | 4 | none |
| dental-services | Braces | good | 0.610 | 0.400 | 4 | none |
| dental-services | Dental implants | good | 0.610 | 0.313 | 3 | none |
| dental-services | Scaling and polishing | thin | 0.743 | 0.231 | 3 | none |
| dental-services | Veneers | thin | 0.743 | 0.229 | 4 | none |
| dental-services | Children's dentistry | good | 0.558 | 0.443 | 4 | none |
| dental-services | Wisdom tooth removal | thin | 0.734 | 0.333 | 2 | few_facts |
| school-cities | Lahore | good | 0.689 | 0.360 | 4 | none |
| school-cities | Islamabad | good | 0.589 | 0.302 | 4 | none |
| school-cities | Multan | good | 0.520 | 0.250 | 3 | none |
| school-cities | Faisalabad | thin | 0.824 | 0.177 | 3 | low_unique_share |
| school-cities | Sialkot | thin | 0.824 | 0.167 | 3 | low_unique_share |
| school-cities | Peshawar | good | 0.689 | 0.275 | 4 | none |
| school-cities | Gujranwala | thin | 0.391 | 0.088 | 1 | low_unique_share, few_facts |
| school-cities | Quetta | thin | 0.587 | 0.225 | 3 | none |
| plumber-areas | G-11 | good | 0.731 | 0.464 | 4 | none |
| plumber-areas | F-7 | good | 0.561 | 0.423 | 4 | none |
| plumber-areas | E-11 | thin | 0.692 | 0.232 | 3 | none |
| plumber-areas | Bahria Enclave | thin | 0.355 | 0.241 | 2 | few_facts |
| plumber-areas | DHA Phase 2 | good | 0.517 | 0.432 | 3 | none |
| plumber-areas | I-8 | thin | 0.731 | 0.371 | 3 | none |
| plumber-areas | Gulberg Greens | good | 0.561 | 0.364 | 4 | none |
| plumber-areas | Bani Gala | thin | 0.692 | 0.271 | 4 | none |
| agency-audiences | restaurants | good | 0.440 | 0.383 | 4 | none |
| agency-audiences | clinics | good | 0.390 | 0.404 | 3 | none |
| agency-audiences | schools | good | 0.266 | 0.424 | 4 | none |
| agency-audiences | real estate agents | thin | 0.821 | 0.295 | 3 | none |
| agency-audiences | law firms | thin | 0.821 | 0.262 | 3 | none |
| agency-audiences | boutiques | good | 0.440 | 0.379 | 4 | none |
| agency-audiences | gyms | thin | 0.178 | 0.135 | 1 | low_unique_share, few_facts |
| agency-audiences | software houses | good | 0.390 | 0.357 | 3 | none |
| cake-cities | Lahore | good | 0.796 | 0.257 | 4 | none |
| cake-cities | Karachi | good | 0.796 | 0.191 | 3 | none |
| cake-cities | Islamabad | good | 0.800 | 0.237 | 4 | none |
| cake-cities | Faisalabad | thin | 0.809 | 0.093 | 3 | low_unique_share |
| cake-cities | Multan | thin | 0.589 | 0.070 | 1 | low_unique_share, few_facts |
| cake-cities | Rawalpindi | thin | 0.800 | 0.174 | 3 | low_unique_share |
| cake-cities | Sialkot | thin | 0.809 | 0.082 | 3 | low_unique_share |
| cake-cities | Peshawar | good | 0.774 | 0.183 | 4 | none |
