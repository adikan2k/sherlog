# Eval: olist_wide, v3_shakeout cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 12 | 12 | 0.58 [0.33, 0.83] | 0.17 [0.00, 0.42] | 0.17 [0.00, 0.42] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 2.1 | 2.4 | 0.0 | 0.0 | 0 | - |
| b1plus_scan | 12 | 12 | 0.83 [0.58, 1.00] | 0.75 [0.50, 1.00] | 0.75 [0.50, 1.00] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 17.4 | 19.6 | 0.0 | 0.0 | 0 | - |
| b1plus_pick | 12 | 36 | 0.67 [0.42, 0.89] | 0.28 [0.06, 0.53] | 0.28 [0.06, 0.53] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0004 | 19.3 | 24.0 | 0.0 | 0.0 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| b1plus_pick vs b1plus_scan | cause type | -0.17 [-0.36, +0.00] | no: the interval includes 0 |
| b1plus_pick vs b1plus_scan | where top 1 | -0.47 [-0.75, -0.19] | yes |
| b1plus_pick vs b1plus_scan | owner | -0.47 [-0.75, -0.19] | yes |
| b1plus_pick vs b1plus_scan | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| b1plus_pick vs b1plus | cause type | +0.08 [-0.06, +0.28] | no: the interval includes 0 |
| b1plus_pick vs b1plus | where top 1 | +0.11 [+0.00, +0.28] | no: the interval includes 0 |
| b1plus_pick vs b1plus | owner | +0.11 [+0.00, +0.28] | no: the interval includes 0 |
| b1plus_pick vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| b1plus_scan vs b1plus | cause type | +0.25 [+0.00, +0.50] | no: the interval includes 0 |
| b1plus_scan vs b1plus | where top 1 | +0.58 [+0.33, +0.83] | yes |
| b1plus_scan vs b1plus | owner | +0.58 [+0.33, +0.83] | yes |
| b1plus_scan vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug | misled by the note | earned: right and proven | lucky guesses (of right answers) |
|---|---|---|---|---|---|---|---|---|
| b1plus | 1.00 [1.00, 1.00] (12) | 0.50 [0.00, 1.00] (2) | 0.40 [0.10, 0.70] (10) | n/a | 0.00 [0.00, 0.00] (12) | 0.75 [0.25, 1.00] (4) | n/a | n/a |
| b1plus_scan | 1.00 [1.00, 1.00] (12) | 0.00 [0.00, 0.00] (2) | 0.20 [0.00, 0.50] (10) | n/a | 0.00 [0.00, 0.00] (12) | 0.00 [0.00, 0.00] (4) | n/a | n/a |
| b1plus_pick | 1.00 [1.00, 1.00] (12) | 0.50 [0.00, 1.00] (2) | 0.30 [0.07, 0.57] (10) | n/a | 0.00 [0.00, 0.00] (12) | 0.67 [0.25, 1.00] (4) | n/a | n/a |

**By case family** (mean of each case's runs):

| family | cases | b1plus cause | b1plus_scan cause | b1plus_pick cause | b1plus where | b1plus_scan where | b1plus_pick where | b1plus owner | b1plus_scan owner | b1plus_pick owner |
|---|---|---|---|---|---|---|---|---|---|---|
| internal_business_change | 10 | 0.60 | 0.80 | 0.70 | 0.10 | 0.70 | 0.23 | 0.10 | 0.70 | 0.23 |
| no_real_change | 2 | 0.50 | 1.00 | 0.50 | 0.50 | 1.00 | 0.50 | 0.50 | 1.00 | 0.50 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.01. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus | b1plus_scan | b1plus_pick |
|---|---|---|---|---|---|
| v3_shakeout-001 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-002 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-003 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 2/3 |
| v3_shakeout-004 | new_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| v3_shakeout-005 | new_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| v3_shakeout-006 | new_column_note | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-007 | hand_column | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-008 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-009 | decoy_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 1/3 |
| v3_shakeout-010 | decoy_column_note | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| v3_shakeout-011 | quiet_week | no_real_change | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| v3_shakeout-012 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
