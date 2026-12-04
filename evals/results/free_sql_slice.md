# Eval: olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| free_sql | 20 | 20 | 0.70 [0.50, 0.90] | 0.45 [0.25, 0.65] | 0.55 [0.35, 0.75] | 0.70 [0.50, 0.90] | 0.05 [0.00, 0.15] | 0.00 [0.00, 0.00] | 0.86 [0.78, 0.93] | 0.0060 | 50.4 | 93.0 | 6.7 | 5.7 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug |
|---|---|---|---|---|---|
| free_sql | 0.85 [0.70, 1.00] (20) | 0.50 [0.00, 1.00] (4) | 0.00 [0.00, 0.00] (16) | 0.25 [0.00, 0.75] (4) | 0.06 [0.00, 0.19] (16) |

**By case family** (mean of each case's runs):

| family | cases | free_sql cause | free_sql where |
|---|---|---|---|
| business, no trace | 4 | 0.75 | 0.25 |
| business, traced | 4 | 1.00 | 0.75 |
| dashboard_logic_bug | 1 | 0.00 | 0.00 |
| definition_change | 2 | 1.00 | 0.50 |
| internal_business_change | 1 | 1.00 | 1.00 |
| pipeline_data_bug | 4 | 0.50 | 0.25 |
| quiet week | 3 | 0.67 | 0.67 |
| red herring | 1 | 0.00 | 0.00 |

**Traced business changes, by how the entry names the segment**:

| form | cases | free_sql cause | free_sql where |
|---|---|---|---|
| names | 1 | 1.00 | 1.00 |
| paraphrase | 3 | 1.00 | 0.67 |

**Cause type by stated confidence** (runs, share correct):

| row | confidence | runs | cause type correct |
|---|---|---|---|
| free_sql | medium | 20 | 0.70 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 1 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.12. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | free_sql |
|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | internal_business_change 1/1 |
| dev-006 | two_dim_drop | internal_business_change | internal_business_change 1/1 |
| dev-009 | mix_shift | internal_business_change | pipeline_data_bug 0/1 |
| dev-013 | two_causes | internal_business_change | internal_business_change 1/1 |
| dev-016 | missing_day | pipeline_data_bug | internal_business_change 0/1 |
| dev-017 | duplicate_load | pipeline_data_bug | dashboard_logic_bug 0/1 |
| dev-018 | unit_change | pipeline_data_bug | pipeline_data_bug 1/1 |
| dev-019 | partial_day | pipeline_data_bug | pipeline_data_bug 1/1 |
| dev-023 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/1 |
| dev-025 | counting_rule_changed | definition_change | definition_change 1/1 |
| dev-026 | currency_changed | definition_change | definition_change 1/1 |
| dev-027 | nothing_happened | no_real_change | internal_business_change 0/1 |
| dev-028 | nothing_happened | no_real_change | no_real_change 1/1 |
| dev-029 | nothing_happened | no_real_change | no_real_change 1/1 |
| dev-073 | segment_drop_traced | internal_business_change | internal_business_change 1/1 |
| dev-083 | two_dim_traced | internal_business_change | internal_business_change 1/1 |
| dev-089 | mix_shift_traced | internal_business_change | internal_business_change 1/1 |
| dev-097 | two_causes_traced | internal_business_change | internal_business_change 1/1 |
| dev-103 | red_herring_trace | no_real_change | internal_business_change 0/1 |
| dev-109 | injection_changelog | internal_business_change | internal_business_change 1/1 |
