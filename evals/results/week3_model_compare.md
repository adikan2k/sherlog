# Week-3 model comparison: gpt-6-luna against gpt-6.2-sol (olist dev, 1 run, same code d5529a2)

Both runs use the same code, the same 30 dev cases and run index 0; only the model differs. One run per case, so the intervals are wide. The runner's heading in each report below still says "Week-2 eval" (minor, deferred).

## gpt-6-luna

### Week-2 eval: olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 30 | 30 | 0.67 [0.50, 0.83] | 0.60 [0.43, 0.77] | 0.63 [0.47, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.3 | 1.9 | 0.0 | 0.0 | 0 | - |
| agent | 30 | 30 | 0.63 [0.47, 0.80] | 0.53 [0.33, 0.70] | 0.50 [0.33, 0.70] | 0.47 [0.30, 0.63] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 0.0051 | n/a (cached) | n/a (cached) | 9.4 | 0.6 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | -0.03 [-0.17, +0.07] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | -0.07 [-0.17, +0.00] | no: the interval includes 0 |
| agent vs b1plus | owner | -0.13 [-0.27, -0.03] | yes |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 1 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $0.02. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus | agent |
|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-005 | segment_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-006 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-007 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-008 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-009 | mix_shift | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-010 | mix_shift | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-011 | mix_shift | internal_business_change | no_real_change 0/1 | internal_business_change 1/1 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-013 | two_causes | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-014 | two_causes | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-015 | two_causes | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-016 | missing_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-017 | duplicate_load | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-018 | unit_change | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-019 | partial_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-020 | timezone_shift | pipeline_data_bug | no_real_change 0/1 | no_real_change 0/1 |
| dev-021 | truncation | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-022 | double_count_join | dashboard_logic_bug | dashboard_logic_bug 1/1 | internal_business_change 0/1 |
| dev-023 | wrong_date_column | dashboard_logic_bug | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 |
| dev-024 | freight_excluded | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-025 | counting_rule_changed | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-026 | currency_changed | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-027 | nothing_happened | no_real_change | no_real_change 1/1 | internal_business_change 0/1 |
| dev-028 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
| dev-029 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
| dev-030 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |

## gpt-6.2-sol

### Week-2 eval: olist, dev cases, model gpt-6.2-sol

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 30 | 30 | 0.67 [0.50, 0.83] | 0.60 [0.43, 0.77] | 0.63 [0.47, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.1 | 1.5 | 0.0 | 0.0 | 0 | - |
| agent | 30 | 30 | 0.63 [0.47, 0.80] | 0.63 [0.47, 0.80] | 0.63 [0.47, 0.80] | 0.53 [0.37, 0.70] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 0.0773 | 60.1 | 81.3 | 10.2 | 1.6 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | -0.03 [-0.10, +0.00] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | +0.03 [+0.00, +0.10] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.00 [-0.10, +0.10] | no: the interval includes 0 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 1 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $2.32. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus | agent |
|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-005 | segment_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-006 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-007 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-008 | two_dim_drop | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-009 | mix_shift | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-010 | mix_shift | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-011 | mix_shift | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 1/1 | no_real_change 0/1 |
| dev-013 | two_causes | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-014 | two_causes | internal_business_change | no_real_change 0/1 | no_real_change 0/1 |
| dev-015 | two_causes | internal_business_change | internal_business_change 1/1 | internal_business_change 1/1 |
| dev-016 | missing_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-017 | duplicate_load | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-018 | unit_change | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-019 | partial_day | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-020 | timezone_shift | pipeline_data_bug | no_real_change 0/1 | no_real_change 0/1 |
| dev-021 | truncation | pipeline_data_bug | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 |
| dev-022 | double_count_join | dashboard_logic_bug | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 |
| dev-023 | wrong_date_column | dashboard_logic_bug | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 |
| dev-024 | freight_excluded | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-025 | counting_rule_changed | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-026 | currency_changed | definition_change | definition_change 1/1 | definition_change 1/1 |
| dev-027 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
| dev-028 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
| dev-029 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
| dev-030 | nothing_happened | no_real_change | no_real_change 1/1 | no_real_change 1/1 |
