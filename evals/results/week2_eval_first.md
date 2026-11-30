# Week-2 eval: olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 30 | 90 | 0.50 [0.33, 0.68] | 0.46 [0.30, 0.61] | 0.39 [0.22, 0.54] | 0.50 [0.33, 0.68] | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.00] | 0.83 [0.74, 0.91] | 0.0005 | 6.1 | 12.1 | 0.0 | 0.0 |
| b1plus | 30 | 30 | 0.63 [0.47, 0.80] | 0.60 [0.43, 0.77] | 0.60 [0.43, 0.77] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.2 | 1.8 | 0.0 | 0.0 |
| agent | 30 | 90 | 0.22 [0.10, 0.37] | 0.22 [0.10, 0.37] | 0.22 [0.10, 0.37] | 0.18 [0.07, 0.32] | 0.00 [0.00, 0.00] | 0.46 [0.32, 0.60] | 1.00 [0.99, 1.00] | 0.0047 | 47.2 | 67.9 | 9.8 | 0.5 |
| ablation | 30 | 90 | 0.60 [0.44, 0.74] | 0.51 [0.34, 0.68] | 0.54 [0.38, 0.70] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.87 [0.79, 0.94] | 0.0011 | 10.4 | 34.5 | 9.9 | 0.5 |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | -0.41 [-0.57, -0.26] | yes |
| agent vs b1plus | where top 1 | -0.38 [-0.53, -0.22] | yes |
| agent vs b1plus | owner | -0.38 [-0.53, -0.22] | yes |
| agent vs b0 | cause type | -0.28 [-0.53, -0.01] | yes |
| agent vs b0 | where top 1 | -0.23 [-0.46, +0.00] | no: the interval includes 0 |
| agent vs b0 | owner | -0.17 [-0.40, +0.08] | no: the interval includes 0 |
| agent vs ablation | cause type | -0.38 [-0.51, -0.24] | yes |
| agent vs ablation | where top 1 | -0.29 [-0.42, -0.16] | yes |
| agent vs ablation | owner | -0.32 [-0.46, -0.18] | yes |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $0.57.
- Every planned run completed.

| case | template | label | b0 | b1plus | agent | ablation |
|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 1/3 | internal_business_change 2/3 |
| dev-005 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-006 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-007 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-008 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-009 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-010 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-011 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | no_real_change 0/3 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | no_real_change 1/3 |
| dev-013 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 1/3 | internal_business_change 3/3 |
| dev-014 | two_causes | internal_business_change | internal_business_change 2/3 | no_real_change 0/1 | abstain 0/3 | internal_business_change 2/3 |
| dev-015 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-016 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | abstain 0/3 | pipeline_data_bug 3/3 |
| dev-017 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | abstain 1/3 | pipeline_data_bug 3/3 |
| dev-018 | unit_change | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-019 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 2/3 | pipeline_data_bug 3/3 |
| dev-020 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-021 | truncation | pipeline_data_bug | no_real_change 0/3 | pipeline_data_bug 1/1 | abstain 0/3 | pipeline_data_bug 3/3 |
| dev-022 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 2/3 | dashboard_logic_bug 2/3 |
| dev-023 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/3 | internal_business_change 1/3 |
| dev-024 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-025 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-026 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | abstain 0/3 | internal_business_change 1/3 |
| dev-027 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | abstain 1/3 | no_real_change 3/3 |
| dev-028 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| dev-029 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| dev-030 | nothing_happened | no_real_change | internal_business_change 1/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
