# Eval: olist, v4 cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 58 | 58 | 0.81 [0.71, 0.90] | 0.72 [0.60, 0.83] | 0.67 [0.55, 0.79] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 9.2 | 11.2 | 0.0 | 0.0 | 0 | - |
| agent | 58 | 174 | 0.90 [0.82, 0.97] | 0.79 [0.69, 0.88] | 0.84 [0.76, 0.92] | 0.90 [0.82, 0.97] | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.05] | 1.00 [1.00, 1.00] | 0.0072 | 67.8 | 91.5 | 10.3 | 0.4 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | +0.09 [-0.00, +0.18] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | +0.06 [-0.05, +0.17] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.17 [+0.06, +0.29] | yes |
| agent vs b1plus | triage | -0.02 [-0.05, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug | misled by the note | earned: right and proven | lucky guesses (of right answers) |
|---|---|---|---|---|---|---|---|---|
| b1plus | 1.00 [1.00, 1.00] (58) | 0.10 [0.00, 0.25] (20) | 0.24 [0.11, 0.37] (38) | 0.00 [0.00, 0.00] (4) | 0.00 [0.00, 0.00] (54) | 0.17 [0.00, 0.33] (18) | n/a | n/a |
| agent | 0.98 [0.95, 1.00] (58) | 0.13 [0.02, 0.28] (20) | 0.06 [0.00, 0.14] (38) | 0.00 [0.00, 0.00] (4) | 0.00 [0.00, 0.00] (54) | 0.20 [0.07, 0.37] (18) | 0.65 [0.51, 0.77] (34) | 0.11 [0.03, 0.20] (28) |

**By case family** (mean of each case's runs):

| family | cases | b1plus cause | agent cause | b1plus where | agent where | b1plus owner | agent owner |
|---|---|---|---|---|---|---|---|
| business, no trace | 4 | 0.75 | 0.75 | 0.75 | 0.33 | 0.75 | 0.75 |
| pipeline_data_bug | 4 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| quiet week | 10 | 1.00 | 0.93 | 1.00 | 0.93 | 1.00 | 0.93 |
| v2: decoy note | 8 | 1.00 | 1.00 | 1.00 | 0.92 | 0.88 | 0.83 |
| v2: quiet week, loud note | 10 | 0.80 | 0.80 | 0.80 | 0.80 | 0.80 | 0.80 |
| v2: the note explains it | 6 | 0.83 | 0.83 | 0.83 | 0.83 | 0.67 | 0.83 |
| v2: which segment | 16 | 0.56 | 0.92 | 0.25 | 0.67 | 0.19 | 0.81 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| agent | high | 140 | 0.91 |
| agent | medium | 31 | 0.90 |
| agent | low | 3 | 0.00 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $1.22. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus | agent |
|---|---|---|---|---|
| v4-001 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-002 | note_picks_segment | internal_business_change | no_real_change 0/1 | no_real_change 0/3 |
| v4-003 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-004 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-005 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-006 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-007 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-008 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-009 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-010 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-011 | note_picks_segment | internal_business_change | no_real_change 0/1 | internal_business_change 2/3 |
| v4-012 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-013 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-014 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-015 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-016 | note_picks_segment | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-017 | note_explains | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-018 | note_explains | internal_business_change | no_real_change 0/1 | internal_business_change 3/3 |
| v4-019 | note_explains | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-020 | note_explains | internal_business_change | internal_business_change 1/1 | abstain 0/3 |
| v4-021 | note_explains | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-022 | note_explains | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-023 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-024 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-025 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-026 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-027 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-028 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-029 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-030 | decoy_note | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-031 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-032 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-033 | quiet_loud_note | no_real_change | internal_business_change 0/1 | internal_business_change 0/3 |
| v4-034 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-035 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-036 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-037 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-038 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-039 | quiet_loud_note | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-040 | quiet_loud_note | no_real_change | internal_business_change 0/1 | internal_business_change 0/3 |
| v4-041 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-042 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-043 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-044 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-045 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 2/3 |
| v4-046 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-047 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-048 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-049 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 3/3 |
| v4-050 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 2/3 |
| v4-051 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-052 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-053 | segment_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/3 |
| v4-054 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 3/3 |
| v4-055 | missing_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 |
| v4-056 | missing_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 |
| v4-057 | duplicate_load | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 |
| v4-058 | duplicate_load | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 |
