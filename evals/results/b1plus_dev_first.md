# B1 scoreboard: olist, dev cases

| template | cases | cause type correct | where top 1 | where top 3 | correlated misses | owner correct | named two | label was second | why correct | false causes | abstained |
|---|---|---|---|---|---|---|---|---|---|---|---|
| segment_drop | 5 | 3 | 2 | 3 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| two_dim_drop | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mix_shift | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| two_causes | 3 | 2 | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| missing_day | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| duplicate_load | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| unit_change | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| partial_day | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| timezone_shift | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| truncation | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| double_count_join | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| wrong_date_column | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| freight_excluded | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| counting_rule_changed | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| currency_changed | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| nothing_happened | 4 | 4 | 4 | 4 | 0 | 4 | 0 | 0 | 0 | 0 | 0 |
| **total** | 30 | 19 | 18 | 17 | 0 | 18 | 0 | 0 | 0 | 0 | 0 |

Costly errors: data bug reported as a business change or no change: 1; business change reported as a data bug: 0.

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.

| case | template | label | B1 said | B1's top segment | B1's owner | cause | where | owner |
|---|---|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-002 | segment_drop | internal_business_change | internal_business_change | price_band = 50-100 | pricing | yes | no | no |
| dev-003 | segment_drop | internal_business_change | internal_business_change | payment_type = credit_card | payments | yes | yes | yes |
| dev-004 | segment_drop | internal_business_change | internal_business_change | price_band = 100-200 | pricing | yes | yes | yes |
| dev-005 | segment_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-006 | two_dim_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-007 | two_dim_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-008 | two_dim_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-009 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-010 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-011 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-012 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-013 | two_causes | internal_business_change | internal_business_change | payment_type = credit_card | payments | yes | yes | yes |
| dev-014 | two_causes | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-015 | two_causes | internal_business_change | internal_business_change | payment_type = credit_card | payments | yes | yes | yes |
| dev-016 | missing_day | pipeline_data_bug | pipeline_data_bug | orders | data-platform | yes | yes | yes |
| dev-017 | duplicate_load | pipeline_data_bug | pipeline_data_bug | orders | data-platform | yes | yes | yes |
| dev-018 | unit_change | pipeline_data_bug | pipeline_data_bug | order_items | catalog-data | yes | yes | yes |
| dev-019 | partial_day | pipeline_data_bug | pipeline_data_bug | orders | data-platform | yes | yes | yes |
| dev-020 | timezone_shift | pipeline_data_bug | no_real_change | - | nobody | no | no | no |
| dev-021 | truncation | pipeline_data_bug | pipeline_data_bug | order_items | catalog-data | yes | yes | yes |
| dev-022 | double_count_join | dashboard_logic_bug | dashboard_logic_bug | orders_weekly | bi-analytics | yes | yes | yes |
| dev-023 | wrong_date_column | dashboard_logic_bug | dashboard_logic_bug | orders_weekly | bi-analytics | yes | yes | yes |
| dev-024 | freight_excluded | definition_change | definition_change | revenue | commercial-analytics | yes | yes | yes |
| dev-025 | counting_rule_changed | definition_change | definition_change | orders | commercial-analytics | yes | yes | yes |
| dev-026 | currency_changed | definition_change | definition_change | revenue | commercial-analytics | yes | yes | yes |
| dev-027 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
| dev-028 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
| dev-029 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
| dev-030 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
