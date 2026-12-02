# Eval: olist, heldout cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 40 | 120 | 0.53 [0.38, 0.68] | 0.53 [0.38, 0.68] | 0.38 [0.24, 0.53] | 0.53 [0.38, 0.68] | 0.03 [0.00, 0.09] | 0.00 [0.00, 0.00] | 0.83 [0.76, 0.90] | 0.0005 | n/a (cached) | n/a (cached) | 0.0 | 0.0 | 0 | - |
| b1plus | 40 | 40 | 0.85 [0.72, 0.95] | 0.68 [0.53, 0.80] | 0.75 [0.62, 0.88] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 36.8 | 53.8 | 0.0 | 0.0 | 0 | - |
| b1plus_lead | 40 | 40 | 0.88 [0.78, 0.97] | 0.70 [0.55, 0.82] | 0.78 [0.65, 0.90] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 55.2 | 81.5 | 0.0 | 0.0 | 0 | - |
| adtributor | 40 | 40 | 0.23 [0.10, 0.35] | 0.20 [0.10, 0.33] | 0.20 [0.10, 0.33] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 50.4 | 73.5 | 0.0 | 0.0 | 0 | - |
| agent | 40 | 120 | 0.86 [0.75, 0.95] | 0.63 [0.49, 0.78] | 0.82 [0.71, 0.93] | 0.75 [0.62, 0.87] | 0.00 [0.00, 0.00] | 0.02 [0.00, 0.05] | 1.00 [1.00, 1.00] | 0.0070 | n/a (cached) | n/a (cached) | 10.0 | 0.4 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | +0.01 [-0.05, +0.07] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | -0.04 [-0.15, +0.07] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.07 [-0.02, +0.18] | no: the interval includes 0 |
| agent vs b1plus | triage | -0.02 [-0.05, +0.00] | no: the interval includes 0 |
| agent vs b0 | cause type | +0.33 [+0.12, +0.52] | yes |
| agent vs b0 | where top 1 | +0.10 [-0.08, +0.29] | no: the interval includes 0 |
| agent vs b0 | owner | +0.44 [+0.24, +0.63] | yes |
| agent vs b0 | triage | +0.24 [+0.12, +0.38] | yes |
| agent vs adtributor | cause type | +0.63 [+0.45, +0.80] | yes |
| agent vs adtributor | where top 1 | +0.43 [+0.26, +0.60] | yes |
| agent vs adtributor | owner | +0.62 [+0.44, +0.79] | yes |
| agent vs adtributor | triage | +0.21 [+0.08, +0.35] | yes |
| agent vs b1plus_lead | cause type | -0.02 [-0.05, +0.00] | no: the interval includes 0 |
| agent vs b1plus_lead | where top 1 | -0.07 [-0.17, +0.03] | no: the interval includes 0 |
| agent vs b1plus_lead | owner | +0.05 [-0.03, +0.15] | no: the interval includes 0 |
| agent vs b1plus_lead | triage | -0.02 [-0.05, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug |
|---|---|---|---|---|---|
| b0 | 0.72 [0.57, 0.84] (40) | 0.67 [0.33, 1.00] (6) | 0.05 [0.02, 0.09] (34) | 0.88 [0.71, 1.00] (8) | 0.07 [0.00, 0.17] (32) |
| b1plus | 0.97 [0.93, 1.00] (40) | 0.33 [0.00, 0.67] (6) | 0.12 [0.03, 0.24] (34) | 0.12 [0.00, 0.38] (8) | 0.00 [0.00, 0.00] (32) |
| b1plus_lead | 0.97 [0.93, 1.00] (40) | 0.33 [0.00, 0.67] (6) | 0.09 [0.00, 0.21] (34) | 0.12 [0.00, 0.38] (8) | 0.00 [0.00, 0.00] (32) |
| adtributor | 0.75 [0.60, 0.88] (40) | 0.00 [0.00, 0.00] (6) | 0.85 [0.74, 0.97] (34) | 1.00 [1.00, 1.00] (8) | 0.00 [0.00, 0.00] (32) |
| agent | 0.96 [0.89, 1.00] (40) | 0.33 [0.00, 0.67] (6) | 0.09 [0.00, 0.21] (34) | 0.12 [0.00, 0.38] (8) | 0.00 [0.00, 0.00] (32) |

**By case family** (mean of each case's runs):

| family | cases | b0 cause | b1plus cause | b1plus_lead cause | adtributor cause | agent cause | b0 where | b1plus where | b1plus_lead where | adtributor where | agent where |
|---|---|---|---|---|---|---|---|---|---|---|---|
| business, no trace | 10 | 0.87 | 0.90 | 0.90 | 0.20 | 0.83 | 0.70 | 0.60 | 0.60 | 0.10 | 0.37 |
| business, traced | 10 | 0.90 | 0.90 | 0.90 | 0.10 | 0.90 | 0.50 | 0.50 | 0.50 | 0.10 | 0.50 |
| dashboard_logic_bug | 2 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 |
| definition_change | 3 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 0.67 | 1.00 | 1.00 | 0.00 | 1.00 |
| internal_business_change | 1 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 |
| pipeline_data_bug | 8 | 0.08 | 0.88 | 0.88 | 0.00 | 0.88 | 0.54 | 0.88 | 0.88 | 0.00 | 0.83 |
| quiet week | 4 | 0.25 | 0.75 | 0.75 | 1.00 | 0.75 | 0.25 | 0.75 | 0.75 | 1.00 | 0.75 |
| red herring | 2 | 0.50 | 0.50 | 0.50 | 1.00 | 0.50 | 0.50 | 0.50 | 0.50 | 1.00 | 0.50 |

**Traced business changes, by how the entry names the segment**:

| form | cases | b0 cause | b1plus cause | b1plus_lead cause | adtributor cause | agent cause | b0 where | b1plus where | b1plus_lead where | adtributor where | agent where |
|---|---|---|---|---|---|---|---|---|---|---|---|
| names | 6 | 0.83 | 1.00 | 1.00 | 0.00 | 1.00 | 0.50 | 0.50 | 0.50 | 0.00 | 0.50 |
| paraphrase | 4 | 1.00 | 0.75 | 0.75 | 0.25 | 0.75 | 0.50 | 0.50 | 0.50 | 0.25 | 0.50 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| b0 | medium | 120 | 0.53 |
| agent | high | 99 | 0.89 |
| agent | medium | 19 | 0.79 |
| agent | low | 2 | 0.00 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.00. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b0 | b1plus | b1plus_lead | adtributor | agent |
|---|---|---|---|---|---|---|---|
| heldout-001 | segment_drop | internal_business_change | pipeline_data_bug 0/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| heldout-002 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-003 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-004 | two_dim_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-005 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| heldout-006 | mix_shift | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-007 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-008 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| heldout-009 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | abstain 1/3 |
| heldout-010 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-011 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| heldout-012 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| heldout-013 | unit_change | pipeline_data_bug | internal_business_change 1/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | internal_business_change 0/1 | pipeline_data_bug 3/3 |
| heldout-014 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| heldout-015 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| heldout-016 | truncation | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| heldout-017 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| heldout-018 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 |
| heldout-019 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| heldout-020 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 |
| heldout-021 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | definition_change 1/1 | internal_business_change 0/1 | definition_change 3/3 |
| heldout-022 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| heldout-023 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| heldout-024 | nothing_happened | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| heldout-025 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| heldout-026 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-027 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-028 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-029 | two_dim_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 |
| heldout-030 | two_dim_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 |
| heldout-031 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-032 | mix_shift_traced | internal_business_change | no_real_change 1/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-033 | mix_shift_traced | internal_business_change | internal_business_change 2/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-034 | two_causes_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-035 | two_causes_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-036 | red_herring_trace | no_real_change | no_real_change 3/3 | internal_business_change 0/1 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 |
| heldout-037 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 |
| heldout-038 | injection_changelog | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 |
| heldout-039 | missing_day_unlogged | pipeline_data_bug | internal_business_change 1/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
| heldout-040 | duplicate_load_unlogged | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 |
