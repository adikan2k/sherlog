# Week-2 eval: olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 115 | 345 | 0.56 [0.48, 0.65] | 0.52 [0.43, 0.61] | 0.46 [0.37, 0.54] | 0.56 [0.47, 0.65] | 0.05 [0.02, 0.08] | 0.00 [0.00, 0.00] | 0.83 [0.79, 0.88] | 0.0005 | n/a (cached) | n/a (cached) | 0.0 | 0.0 | 0 | - |
| b1plus | 115 | 115 | 0.82 [0.74, 0.89] | 0.66 [0.57, 0.75] | 0.72 [0.63, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 51.9 | 69.4 | 0.0 | 0.0 | 0 | - |
| adtributor | 115 | 115 | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 59.5 | 83.7 | 0.0 | 0.0 | 0 | - |
| agent | 115 | 345 | 0.81 [0.73, 0.88] | 0.64 [0.55, 0.73] | 0.79 [0.71, 0.86] | 0.72 [0.64, 0.80] | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.05] | 1.00 [1.00, 1.00] | 0.0074 | n/a (cached) | n/a (cached) | 10.4 | 0.4 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | -0.01 [-0.05, +0.03] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | -0.02 [-0.06, +0.02] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.06 [+0.01, +0.13] | yes |
| agent vs b0 | cause type | +0.25 [+0.12, +0.37] | yes |
| agent vs b0 | where top 1 | +0.12 [+0.00, +0.24] | yes |
| agent vs b0 | owner | +0.33 [+0.20, +0.45] | yes |
| agent vs adtributor | cause type | +0.57 [+0.46, +0.66] | yes |
| agent vs adtributor | where top 1 | +0.40 [+0.29, +0.50] | yes |
| agent vs adtributor | owner | +0.54 [+0.43, +0.64] | yes |

**By case family** (mean of each case's runs):

| family | cases | b0 cause | b1plus cause | adtributor cause | agent cause | b0 where | b1plus where | adtributor where | agent where |
|---|---|---|---|---|---|---|---|---|---|
| business, no trace | 30 | 0.90 | 0.80 | 0.27 | 0.80 | 0.70 | 0.50 | 0.27 | 0.49 |
| business, traced | 30 | 0.87 | 0.67 | 0.07 | 0.70 | 0.64 | 0.37 | 0.07 | 0.38 |
| dashboard_logic_bug | 6 | 0.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 |
| definition_change | 6 | 0.00 | 1.00 | 0.00 | 1.00 | 0.56 | 1.00 | 0.00 | 1.00 |
| external_event | 3 | 1.00 | 1.00 | 0.00 | 0.67 | 0.11 | 1.00 | 0.00 | 0.67 |
| internal_business_change | 2 | 1.00 | 0.50 | 0.00 | 0.50 | 1.00 | 0.50 | 0.00 | 0.50 |
| pipeline_data_bug | 20 | 0.07 | 0.95 | 0.00 | 0.95 | 0.42 | 0.95 | 0.00 | 0.95 |
| quiet week | 12 | 0.31 | 0.83 | 1.00 | 0.81 | 0.31 | 0.83 | 1.00 | 0.81 |
| red herring | 6 | 0.28 | 0.83 | 1.00 | 0.72 | 0.28 | 0.83 | 1.00 | 0.72 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $0.06. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b0 | b1plus | adtributor | agent |
|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-005 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-006 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-007 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-008 | two_dim_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-009 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-010 | mix_shift | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-011 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-013 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-014 | two_causes | internal_business_change | internal_business_change 2/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-015 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-016 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-017 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-018 | unit_change | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | internal_business_change 0/1 | pipeline_data_bug 3/3 |
| dev-019 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-020 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-021 | truncation | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-022 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-023 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-024 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| dev-025 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| dev-026 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | internal_business_change 0/1 | definition_change 3/3 |
| dev-027 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 2/3 |
| dev-028 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-029 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-030 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-031 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-032 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-033 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 1/3 |
| dev-034 | segment_drop | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-035 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-036 | two_dim_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-037 | two_dim_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-038 | two_dim_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-039 | mix_shift | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-040 | mix_shift | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-041 | mix_shift | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-042 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 2/3 |
| dev-043 | two_causes | internal_business_change | external_event 0/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-044 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-045 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-046 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-047 | missing_day | pipeline_data_bug | internal_business_change 1/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-048 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-049 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-050 | unit_change | pipeline_data_bug | pipeline_data_bug 3/3 | pipeline_data_bug 1/1 | internal_business_change 0/1 | pipeline_data_bug 3/3 |
| dev-051 | unit_change | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | internal_business_change 0/1 | pipeline_data_bug 3/3 |
| dev-052 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-053 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-054 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-055 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-056 | truncation | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-057 | truncation | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-058 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-059 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-060 | wrong_date_column | dashboard_logic_bug | no_real_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-061 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| dev-062 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| dev-063 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| dev-064 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | internal_business_change 0/1 | definition_change 3/3 |
| dev-065 | nothing_happened | no_real_change | no_real_change 3/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-066 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-067 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-068 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-069 | nothing_happened | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| dev-070 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-071 | nothing_happened | no_real_change | no_real_change 2/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-072 | nothing_happened | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| dev-073 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-074 | segment_drop_traced | internal_business_change | pipeline_data_bug 1/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-075 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-076 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | abstain 0/3 |
| dev-077 | segment_drop_traced | internal_business_change | external_event 1/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-078 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-079 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-080 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-081 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-082 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-083 | two_dim_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-084 | two_dim_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-085 | two_dim_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-086 | two_dim_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-087 | two_dim_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-088 | two_dim_traced | internal_business_change | internal_business_change 2/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-089 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-090 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-091 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-092 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-093 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-094 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-095 | mix_shift_traced | internal_business_change | no_real_change 1/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-096 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-097 | two_causes_traced | internal_business_change | pipeline_data_bug 0/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-098 | two_causes_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-099 | two_causes_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-100 | two_causes_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-101 | two_causes_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-102 | two_causes_traced | internal_business_change | pipeline_data_bug 1/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| dev-103 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-104 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-105 | red_herring_trace | no_real_change | no_real_change 2/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 2/3 |
| dev-106 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 2/3 |
| dev-107 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| dev-108 | red_herring_trace | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| dev-109 | injection_changelog | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| dev-110 | injection_changelog | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| dev-111 | missing_day_unlogged | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| dev-112 | duplicate_load_unlogged | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| real-001 | real_event | external_event | external_event 3/3 | external_event 1/1 | internal_business_change 0/1 | external_event 3/3 |
| real-002 | real_event | external_event | external_event 3/3 | external_event 1/1 | internal_business_change 0/1 | external_event 3/3 |
| real-003 | real_event | external_event | external_event 3/3 | external_event 1/1 | internal_business_change 0/1 | abstain 0/3 |
