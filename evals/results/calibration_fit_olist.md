# Calibration fit, olist (D-092)

Fitted on step5_fit_dev, step5_fit_v2s: 125 cases, 374 answered agent runs, 263 right.

| feature | share of runs off its most common value | coefficient |
|---|---|---|
| own_test | 0.03 | +0.629 |
| rivals | 0.49 | -1.297 |
| rules_agree | 0.22 | +0.571 |
| note_backed | 0.21 | +2.846 |
| strength | 0.51 | +2.082 |
| level_high | 0.12 | +1.329 |
| (intercept) | | -3.064 |

Penalty chosen by 5-fold CV grouped by case: 1.0.

| | Brier | calibration error |
|---|---|---|
| the number, out-of-fold | 0.1215 | 0.0582 |
| the levels (medium 0.36, high 0.75) | 0.1933 | 0.0473 |

Reliability of the out-of-fold number (mean p, share right, runs):

| mean p | share right | runs |
|---|---|---|
| 0.21 | 0.23 | 74 |
| 0.69 | 0.64 | 74 |
| 0.82 | 0.92 | 74 |
| 0.84 | 0.74 | 74 |
| 0.95 | 0.97 | 78 |

The 10 worst out-of-fold misses:

| case | run | right | p | features |
|---|---|---|---|---|
| dev-072 | 2 | 0 | 0.97 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 2, level_high 1 |
| dev-012 | 2 | 0 | 0.95 | own_test 1, rivals 3, rules_agree 1, note_backed 1, strength 2, level_high 1 |
| dev-108 | 0 | 0 | 0.85 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1.11744, level_high 1 |
| dev-108 | 1 | 0 | 0.85 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1.11744, level_high 1 |
| dev-108 | 2 | 0 | 0.85 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1.11744, level_high 1 |
| dev-001 | 0 | 0 | 0.83 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1, level_high 1 |
| dev-001 | 1 | 0 | 0.83 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1, level_high 1 |
| dev-007 | 1 | 0 | 0.83 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1, level_high 1 |
| dev-001 | 2 | 0 | 0.83 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1, level_high 1 |
| dev-007 | 2 | 0 | 0.83 | own_test 1, rivals 0, rules_agree 1, note_backed 0, strength 1, level_high 1 |

GATE: pass
