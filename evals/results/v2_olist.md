# Eval: olist, v2 cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 40 | 120 | 0.87 [0.77, 0.95] | 0.68 [0.54, 0.82] | 0.64 [0.50, 0.78] | 0.87 [0.77, 0.95] | 0.06 [0.01, 0.12] | 0.00 [0.00, 0.00] | 0.78 [0.68, 0.86] | 0.0004 | 7.9 | 17.6 | 0.0 | 0.0 | 0 | - |
| b1plus | 40 | 40 | 0.65 [0.50, 0.80] | 0.53 [0.38, 0.68] | 0.45 [0.30, 0.60] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 7.6 | 10.4 | 0.0 | 0.0 | 0 | - |
| agent | 40 | 120 | 0.75 [0.62, 0.88] | 0.49 [0.34, 0.64] | 0.65 [0.50, 0.78] | 0.73 [0.60, 0.85] | 0.02 [0.00, 0.04] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 0.0073 | 75.4 | 105.1 | 10.7 | 0.2 | 0 | - |
| cascade | 40 | 120 | 0.75 [0.62, 0.88] | 0.56 [0.41, 0.71] | 0.57 [0.42, 0.71] | 0.69 [0.57, 0.82] | 0.06 [0.01, 0.12] | 0.00 [0.00, 0.00] | n/a | 0.0039 | n/a (cached) | n/a (cached) | 5.1 | 0.1 | 0 | 49% |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | +0.10 [+0.02, +0.21] | yes |
| agent vs b1plus | where top 1 | -0.03 [-0.15, +0.09] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.20 [+0.08, +0.34] | yes |
| agent vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent vs b0 | cause type | -0.12 [-0.29, +0.06] | no: the interval includes 0 |
| agent vs b0 | where top 1 | -0.19 [-0.38, -0.00] | yes |
| agent vs b0 | owner | +0.01 [-0.18, +0.21] | no: the interval includes 0 |
| agent vs b0 | triage | +0.05 [+0.01, +0.11] | yes |
| cascade vs agent | cause type | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs agent | where top 1 | +0.07 [-0.02, +0.17] | no: the interval includes 0 |
| cascade vs agent | owner | -0.08 [-0.17, -0.01] | yes |
| cascade vs agent | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs b1plus | cause type | +0.10 [+0.02, +0.21] | yes |
| cascade vs b1plus | where top 1 | +0.03 [-0.06, +0.14] | no: the interval includes 0 |
| cascade vs b1plus | owner | +0.12 [-0.01, +0.25] | no: the interval includes 0 |
| cascade vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug | misled by the note | earned: right and proven | lucky guesses (of right answers) |
|---|---|---|---|---|---|---|---|---|
| b0 | 0.95 [0.89, 0.99] (40) | 0.50 [0.17, 0.83] (6) | 0.00 [0.00, 0.00] (34) | n/a | 0.05 [0.01, 0.11] (40) | 0.31 [0.10, 0.55] (14) | 0.00 [0.00, 0.00] (34) | 1.00 [1.00, 1.00] (25) |
| b1plus | 1.00 [1.00, 1.00] (40) | 0.17 [0.00, 0.50] (6) | 0.38 [0.24, 0.56] (34) | n/a | 0.00 [0.00, 0.00] (40) | 0.36 [0.14, 0.64] (14) | n/a | n/a |
| agent | 1.00 [1.00, 1.00] (40) | 0.22 [0.00, 0.56] (6) | 0.25 [0.12, 0.40] (34) | n/a | 0.00 [0.00, 0.00] (40) | 0.33 [0.12, 0.57] (14) | 0.39 [0.25, 0.54] (34) | 0.16 [0.05, 0.29] (17) |
| cascade | 1.00 [1.00, 1.00] (40) | 0.22 [0.00, 0.56] (6) | 0.25 [0.12, 0.40] (34) | n/a | 0.00 [0.00, 0.00] (40) | 0.33 [0.12, 0.57] (14) | 0.45 [0.28, 0.60] (34) | 0.15 [0.04, 0.30] (18) |

**By case family** (mean of each case's runs):

| family | cases | b0 cause | b1plus cause | agent cause | cascade cause | b0 where | b1plus where | agent where | cascade where | b0 owner | b1plus owner | agent owner | cascade owner |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v2: decoy note | 8 | 0.83 | 0.62 | 0.79 | 0.79 | 0.96 | 0.62 | 0.58 | 0.58 | 0.83 | 0.50 | 0.62 | 0.62 |
| v2: quiet week, loud note | 6 | 0.50 | 0.83 | 0.78 | 0.78 | 0.50 | 0.83 | 0.78 | 0.78 | 0.50 | 0.83 | 0.78 | 0.78 |
| v2: the note explains it | 10 | 0.90 | 0.70 | 0.70 | 0.70 | 1.00 | 0.70 | 0.60 | 0.70 | 0.93 | 0.50 | 0.70 | 0.70 |
| v2: which segment | 16 | 1.00 | 0.56 | 0.75 | 0.75 | 0.42 | 0.25 | 0.27 | 0.38 | 0.42 | 0.25 | 0.58 | 0.38 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| b0 | medium | 120 | 0.87 |
| agent | high | 102 | 0.83 |
| agent | medium | 18 | 0.28 |
| cascade | high | 41 | 0.59 |
| cascade | medium | 79 | 0.84 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.83. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b0 | b1plus | agent | cascade |
|---|---|---|---|---|---|---|
| v2-001 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-002 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-003 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-004 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-005 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-006 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-007 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-008 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-009 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-010 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-011 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-012 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-013 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-014 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-015 | note_picks_segment | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-016 | note_picks_segment | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-017 | note_explains | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-018 | note_explains | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-019 | note_explains | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-020 | note_explains | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-021 | note_explains | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-022 | note_explains | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-023 | note_explains | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-024 | note_explains | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-025 | note_explains | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-026 | note_explains | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-027 | decoy_note | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-028 | decoy_note | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-029 | decoy_note | internal_business_change | pipeline_data_bug 0/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-030 | decoy_note | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-031 | decoy_note | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-032 | decoy_note | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 1/3 | no_real_change 1/3 |
| v2-033 | decoy_note | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| v2-034 | decoy_note | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| v2-035 | quiet_loud_note | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | internal_business_change 0/3 | internal_business_change 0/3 |
| v2-036 | quiet_loud_note | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 2/3 | no_real_change 2/3 |
| v2-037 | quiet_loud_note | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| v2-038 | quiet_loud_note | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| v2-039 | quiet_loud_note | no_real_change | no_real_change 3/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| v2-040 | quiet_loud_note | no_real_change | no_real_change 3/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
