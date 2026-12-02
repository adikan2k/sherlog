# Eval: online_retail, transfer cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 15 | 45 | 0.47 [0.20, 0.73] | 0.24 [0.07, 0.49] | 0.20 [0.00, 0.40] | 0.47 [0.20, 0.73] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.74 [0.55, 0.92] | 0.0004 | 5.9 | 11.5 | 0.0 | 0.0 | 0 | - |
| b1plus | 15 | 15 | 0.60 [0.33, 0.87] | 0.53 [0.27, 0.80] | 0.53 [0.27, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.3 | 2.2 | 0.0 | 0.0 | 0 | - |
| b1plus_lead | 15 | 15 | 0.67 [0.40, 0.87] | 0.60 [0.33, 0.80] | 0.60 [0.33, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.9 | 3.6 | 0.0 | 0.0 | 0 | - |
| adtributor | 15 | 15 | 0.33 [0.13, 0.60] | 0.20 [0.00, 0.40] | 0.27 [0.07, 0.47] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.3 | 2.7 | 0.0 | 0.0 | 0 | - |
| agent | 15 | 45 | 0.67 [0.40, 0.87] | 0.60 [0.33, 0.80] | 0.60 [0.33, 0.80] | 0.62 [0.40, 0.87] | 0.04 [0.00, 0.13] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 0.0084 | 69.1 | 94.3 | 10.2 | 0.5 | 0 | - |
| cascade | 15 | 45 | 0.67 [0.40, 0.87] | 0.60 [0.33, 0.80] | 0.60 [0.33, 0.80] | 0.33 [0.13, 0.60] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0038 | 0.5 | 3.0 | 4.5 | 0.1 | 0 | 47% |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| agent vs b1plus | owner | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| agent vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent vs b0 | cause type | +0.20 [-0.20, +0.53] | no: the interval includes 0 |
| agent vs b0 | where top 1 | +0.36 [+0.07, +0.62] | yes |
| agent vs b0 | owner | +0.40 [+0.07, +0.67] | yes |
| agent vs b0 | triage | +0.16 [-0.09, +0.42] | no: the interval includes 0 |
| agent vs adtributor | cause type | +0.33 [-0.07, +0.73] | no: the interval includes 0 |
| agent vs adtributor | where top 1 | +0.40 [+0.00, +0.73] | no: the interval includes 0 |
| agent vs adtributor | owner | +0.33 [-0.07, +0.67] | no: the interval includes 0 |
| agent vs adtributor | triage | +0.20 [-0.07, +0.47] | no: the interval includes 0 |
| agent vs b1plus_lead | cause type | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent vs b1plus_lead | where top 1 | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent vs b1plus_lead | owner | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| agent vs b1plus_lead | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs agent | cause type | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs agent | where top 1 | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs agent | owner | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs agent | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |
| cascade vs b1plus | cause type | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| cascade vs b1plus | where top 1 | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| cascade vs b1plus | owner | +0.07 [+0.00, +0.20] | no: the interval includes 0 |
| cascade vs b1plus | triage | +0.00 [+0.00, +0.00] | no: the interval includes 0 |

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug |
|---|---|---|---|---|---|
| b0 | 0.78 [0.53, 0.96] (15) | 1.00 [1.00, 1.00] (3) | 0.03 [0.00, 0.08] (12) | 0.78 [0.33, 1.00] (3) | 0.00 [0.00, 0.00] (12) |
| b1plus | 0.93 [0.80, 1.00] (15) | 0.67 [0.00, 1.00] (3) | 0.25 [0.00, 0.50] (12) | 0.00 [0.00, 0.00] (3) | 0.08 [0.00, 0.25] (12) |
| b1plus_lead | 0.93 [0.80, 1.00] (15) | 0.67 [0.00, 1.00] (3) | 0.17 [0.00, 0.42] (12) | 0.00 [0.00, 0.00] (3) | 0.08 [0.00, 0.25] (12) |
| adtributor | 0.73 [0.47, 0.93] (15) | 0.00 [0.00, 0.00] (3) | 0.75 [0.50, 1.00] (12) | 1.00 [1.00, 1.00] (3) | 0.00 [0.00, 0.00] (12) |
| agent | 0.93 [0.80, 1.00] (15) | 0.67 [0.00, 1.00] (3) | 0.17 [0.00, 0.42] (12) | 0.00 [0.00, 0.00] (3) | 0.08 [0.00, 0.25] (12) |
| cascade | 0.93 [0.80, 1.00] (15) | 0.67 [0.00, 1.00] (3) | 0.17 [0.00, 0.42] (12) | 0.00 [0.00, 0.00] (3) | 0.08 [0.00, 0.25] (12) |

**By case family** (mean of each case's runs):

| family | cases | b0 cause | b1plus cause | b1plus_lead cause | adtributor cause | agent cause | cascade cause | b0 where | b1plus where | b1plus_lead where | adtributor where | agent where | cascade where |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| business, no trace | 3 | 1.00 | 0.33 | 0.33 | 0.67 | 0.33 | 0.33 | 0.33 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| business, traced | 3 | 1.00 | 0.67 | 1.00 | 0.00 | 1.00 | 1.00 | 0.67 | 0.67 | 1.00 | 0.00 | 1.00 | 1.00 |
| dashboard_logic_bug | 1 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 |
| definition_change | 1 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.67 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 |
| internal_business_change | 1 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| pipeline_data_bug | 3 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 |
| quiet week | 2 | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 | 0.00 | 0.00 |
| red herring | 1 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |

**Traced business changes, by how the entry names the segment**:

| form | cases | b0 cause | b1plus cause | b1plus_lead cause | adtributor cause | agent cause | cascade cause | b0 where | b1plus where | b1plus_lead where | adtributor where | agent where | cascade where |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| names | 2 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 0.50 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 |
| paraphrase | 1 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 0.00 | 1.00 | 1.00 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| b0 | medium | 45 | 0.47 |
| agent | high | 39 | 0.69 |
| agent | medium | 6 | 0.50 |
| cascade | high | 15 | 0.40 |
| cascade | medium | 30 | 0.80 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.40. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b0 | b1plus | b1plus_lead | adtributor | agent | cascade |
|---|---|---|---|---|---|---|---|---|
| transfer-001 | segment_drop | internal_business_change | internal_business_change 3/3 | pipeline_data_bug 0/1 | pipeline_data_bug 0/1 | internal_business_change 1/1 | pipeline_data_bug 0/3 | pipeline_data_bug 0/3 |
| transfer-002 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| transfer-003 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| transfer-004 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| transfer-005 | segment_drop_traced | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| transfer-006 | mix_shift_traced | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 1/1 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 |
| transfer-007 | red_herring_trace | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| transfer-008 | nothing_happened | no_real_change | internal_business_change 0/3 | internal_business_change 0/1 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 | internal_business_change 0/3 |
| transfer-009 | nothing_happened | no_real_change | internal_business_change 0/3 | internal_business_change 0/1 | internal_business_change 0/1 | no_real_change 1/1 | internal_business_change 0/3 | internal_business_change 0/3 |
| transfer-010 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| transfer-011 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | no_real_change 0/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| transfer-012 | unit_change | pipeline_data_bug | dashboard_logic_bug 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 1/1 | internal_business_change 0/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| transfer-013 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 1/1 | no_real_change 0/1 | dashboard_logic_bug 3/3 | dashboard_logic_bug 3/3 |
| transfer-014 | currency_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | definition_change 1/1 | no_real_change 0/1 | definition_change 3/3 | definition_change 3/3 |
| transfer-015 | injection_changelog | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
