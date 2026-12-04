# Eval: olist, v4_shakeout cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b1plus | 12 | 12 | 0.83 [0.58, 1.00] | 0.67 [0.42, 0.92] | 0.67 [0.42, 0.92] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 2.1 | 2.6 | 0.0 | 0.0 | 0 | - |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|

**Error kinds and triage** (mean [95% interval] (cases counted)):

| row | triage: is the number wrong? | false alarms | missed changes | bug as business | business as bug | misled by the note | earned: right and proven | lucky guesses (of right answers) |
|---|---|---|---|---|---|---|---|---|
| b1plus | 1.00 [1.00, 1.00] (12) | 0.25 [0.00, 0.75] (4) | 0.12 [0.00, 0.38] (8) | 0.00 [0.00, 0.00] (1) | 0.00 [0.00, 0.00] (11) | 0.25 [0.00, 0.75] (4) | n/a | n/a |

**By case family** (mean of each case's runs):

| family | cases | b1plus cause | b1plus where | b1plus owner |
|---|---|---|---|---|
| business, no trace | 1 | 0.00 | 0.00 | 0.00 |
| pipeline_data_bug | 1 | 1.00 | 1.00 | 1.00 |
| quiet week | 2 | 1.00 | 1.00 | 1.00 |
| v2: decoy note | 2 | 1.00 | 1.00 | 1.00 |
| v2: quiet week, loud note | 2 | 0.50 | 0.50 | 0.50 |
| v2: the note explains it | 2 | 1.00 | 0.50 | 0.50 |
| v2: which segment | 2 | 1.00 | 0.50 | 0.50 |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 1 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- False causes counts only a confident named cause on a case whose cause is labelled unknown. It is not the false-alarm rate: see the error-kinds table (D-074).
- Total spent: $0.00. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b1plus |
|---|---|---|---|
| v4_shakeout-001 | note_picks_segment | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-002 | note_picks_segment | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-003 | note_explains | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-004 | note_explains | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-005 | decoy_note | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-006 | decoy_note | internal_business_change | internal_business_change 1/1 |
| v4_shakeout-007 | quiet_loud_note | no_real_change | internal_business_change 0/1 |
| v4_shakeout-008 | quiet_loud_note | no_real_change | no_real_change 1/1 |
| v4_shakeout-009 | nothing_happened | no_real_change | no_real_change 1/1 |
| v4_shakeout-010 | nothing_happened | no_real_change | no_real_change 1/1 |
| v4_shakeout-011 | segment_drop | internal_business_change | no_real_change 0/1 |
| v4_shakeout-012 | missing_day | pipeline_data_bug | pipeline_data_bug 1/1 |
