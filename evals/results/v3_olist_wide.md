# v3: who picks the columns to scan (D-091)

Reading (D-091): scan beats pick. Scanning every shortlisted column beats the model's pick: published as a loss.

- Primary, b1plus_pick minus b1plus_scan on where top 1 (cases with a planted segment): -0.36 [-0.53, -0.21] over 32 cases. Met if at least +0.10 with the interval above 0: not met.
- Hand guard, b1plus_pick minus b1plus on where top 1 (hand-column cases): -0.29 [-0.54, -0.08] over 8 cases. Met if at least -0.05: failed.
- Quiet guard, false-alarm rate on quiet weeks: b1plus_pick 0.25, b1plus_scan 0.25. Met if the pick's is at most the scan's: met.
- b1plus_pick minus b1plus_scan on owner (every case): -0.30 [-0.43, -0.17] over 40 cases.
- b1plus_pick minus b1plus_scan on cause type (every case): -0.19 [-0.32, -0.08] over 40 cases.
- b1plus_scan minus b1plus (the hand list) on where top 1, cases with a planted segment: +0.44 [+0.28, +0.62] over 32 cases.
- The picks held the planted column in 37 of 96 runs on cases with a planted segment.
- The pick fell back to the whole shortlist in 0 of 120 runs.
- Model cost of the pick row: $0.0464.
- Reported only, not part of the reading: agent_pick (the agent on the model's pick, 1 run per case) minus b1plus_pick on where top 1: -0.01 [-0.08, +0.07] over 32 cases.

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 40 | 40 | 0.50 [0.35, 0.65] | 0.33 [0.17, 0.47] | 0.30 [0.17, 0.45] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 2.7 | 3.6 | 0.0 | 0.0 | 0 | - |
| b1plus_scan | 40 | 40 | 0.78 [0.62, 0.90] | 0.68 [0.53, 0.80] | 0.68 [0.53, 0.82] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 18.3 | 22.4 | 0.0 | 0.0 | 0 | - |
| b1plus_pick | 40 | 120 | 0.58 [0.43, 0.72] | 0.38 [0.24, 0.53] | 0.38 [0.23, 0.52] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0004 | 19.3 | 23.1 | 0.0 | 0.0 | 0 | - |
| agent_pick | 40 | 40 | 0.55 [0.40, 0.70] | 0.38 [0.23, 0.53] | 0.38 [0.23, 0.53] | 0.53 [0.38, 0.68] | 0.03 [0.00, 0.07] | 0.05 [0.00, 0.12] | 1.00 [1.00, 1.00] | 0.0072 | n/a (cached) | n/a (cached) | 9.9 | 0.2 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| b1plus_pick vs b1plus_scan | cause type | -0.19 [-0.32, -0.08] | yes |
| b1plus_pick vs b1plus_scan | where top 1 | -0.29 [-0.42, -0.17] | yes |
| b1plus_pick vs b1plus_scan | owner | -0.30 [-0.43, -0.17] | yes |
| b1plus_pick vs b1plus_scan | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| b1plus_pick vs b1plus | cause type | +0.08 [-0.03, +0.19] | no: the interval includes 0 |
| b1plus_pick vs b1plus | where top 1 | +0.06 [-0.06, +0.18] | no: the interval includes 0 |
| b1plus_pick vs b1plus | owner | +0.07 [-0.03, +0.19] | no: the interval includes 0 |
| b1plus_pick vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| b1plus_scan vs b1plus | cause type | +0.28 [+0.15, +0.42] | yes |
| b1plus_scan vs b1plus | where top 1 | +0.35 [+0.20, +0.50] | yes |
| b1plus_scan vs b1plus | owner | +0.38 [+0.23, +0.53] | yes |
| b1plus_scan vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent_pick vs b1plus_pick | cause type | -0.03 [-0.14, +0.07] | no: the interval includes 0 |
| agent_pick vs b1plus_pick | where top 1 | -0.01 [-0.07, +0.06] | no: the interval includes 0 |
| agent_pick vs b1plus_pick | owner | +0.00 [-0.06, +0.07] | no: the interval includes 0 |
| agent_pick vs b1plus_pick | triage | -0.05 [-0.12, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug | misled by the note | earned: right and proven | lucky guesses (of right answers) |
|---|---|---|---|---|---|---|---|---|
| b1plus | 1.00 [1.00, 1.00] (40) | 0.25 [0.00, 0.62] (8) | 0.56 [0.38, 0.72] (32) | n/a | 0.00 [0.00, 0.00] (40) | 0.62 [0.38, 0.88] (16) | n/a | n/a |
| b1plus_scan | 1.00 [1.00, 1.00] (40) | 0.25 [0.00, 0.62] (8) | 0.22 [0.09, 0.38] (32) | n/a | 0.00 [0.00, 0.00] (40) | 0.44 [0.19, 0.69] (16) | n/a | n/a |
| b1plus_pick | 1.00 [1.00, 1.00] (40) | 0.25 [0.00, 0.62] (8) | 0.46 [0.29, 0.62] (32) | n/a | 0.00 [0.00, 0.00] (40) | 0.58 [0.35, 0.81] (16) | n/a | n/a |
| agent_pick | 0.95 [0.88, 1.00] (40) | 0.25 [0.00, 0.62] (8) | 0.44 [0.25, 0.62] (32) | n/a | 0.00 [0.00, 0.00] (40) | 0.62 [0.38, 0.88] (16) | 0.25 [0.09, 0.41] (32) | 0.11 [0.00, 0.33] (9) |

**By case family** (mean of each case's runs):

| family | cases | b1plus cause | b1plus_scan cause | b1plus_pick cause | agent_pick cause | b1plus where | b1plus_scan where | b1plus_pick where | agent_pick where | b1plus owner | b1plus_scan owner | b1plus_pick owner | agent_pick owner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| internal_business_change | 32 | 0.44 | 0.78 | 0.54 | 0.50 | 0.22 | 0.66 | 0.29 | 0.28 | 0.19 | 0.66 | 0.28 | 0.28 |
| no_real_change | 8 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 | 0.75 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| agent_pick | high | 27 | 0.63 |
| agent_pick | medium | 11 | 0.45 |
| agent_pick | low | 2 | 0.00 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.33. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus | b1plus_scan | b1plus_pick | agent_pick |
|---|---|---|---|---|---|---|
| v3-001 | new_column | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-002 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-003 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | abstain 0/1 |
| v3-004 | new_column | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-005 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-006 | new_column | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-007 | new_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 2/3 | no_real_change 0/1 |
| v3-008 | new_column | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-009 | new_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-010 | new_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-011 | new_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-012 | new_column_note | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-013 | new_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-014 | new_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-015 | new_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-016 | new_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | internal_business_change 1/1 |
| v3-017 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-018 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | abstain 0/1 |
| v3-019 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-020 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-021 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-022 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-023 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-024 | hand_column | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-025 | decoy_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-026 | decoy_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-027 | decoy_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-028 | decoy_column_note | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 1/1 |
| v3-029 | decoy_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | internal_business_change 1/1 |
| v3-030 | decoy_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-031 | decoy_column_note | internal_business_change | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/1 |
| v3-032 | decoy_column_note | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 | internal_business_change 2/3 | no_real_change 0/1 |
| v3-033 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |
| v3-034 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |
| v3-035 | quiet_week | no_real_change | internal_business_change 0/1 | internal_business_change 0/1 | internal_business_change 0/3 | internal_business_change 0/1 |
| v3-036 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |
| v3-037 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |
| v3-038 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |
| v3-039 | quiet_week | no_real_change | internal_business_change 0/1 | internal_business_change 0/1 | internal_business_change 0/3 | internal_business_change 0/1 |
| v3-040 | quiet_week | no_real_change | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 1/1 |

