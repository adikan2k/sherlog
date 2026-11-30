> **Superseded.** This scoreboard was run on the first case set, before the final
> code review. The review showed that set's materiality rule measured against the
> untouched data (which no detector can see), and that its quiet-week controls were
> chosen by B1's own band. See docs/FAILURES.md F-003. The current scoreboard is
> b1_dev_first.md.

# B1 scoreboard: olist, dev cases

| template | cases | cause type correct | where top 1 | where top 3 | correlated misses | owner correct | named two | label was second |
|---|---|---|---|---|---|---|---|---|
| segment_drop | 5 | 2 | 2 | 2 | 0 | 2 | 0 | 0 |
| two_dim_drop | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| mix_shift | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| missing_day | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 |
| duplicate_load | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 |
| unit_change | 1 | 1 | 1 | 1 | 0 | 1 | 0 | 0 |
| nothing_happened | 2 | 2 | 2 | 2 | 0 | 2 | 0 | 0 |
| **total** | 15 | 7 | 7 | 7 | 0 | 7 | 0 | 0 |

Costly errors: data bug reported as a business change or no change: 0; business change reported as a data bug: 0.

- Why is not scored for B1, by construction: it has no way to name a cause.
- B1 cannot tell an internal change from an external event (no event calendar until week 3).
- B1 has no definition-change or dashboard rules until week 2.

| case | template | label | B1 said | B1's top segment | B1's owner | cause | where | owner |
|---|---|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-002 | segment_drop | internal_business_change | internal_business_change | payment_type = credit_card | payments | yes | yes | yes |
| dev-003 | segment_drop | internal_business_change | internal_business_change | payment_type = credit_card | payments | yes | yes | yes |
| dev-004 | segment_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-005 | segment_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-006 | two_dim_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-007 | two_dim_drop | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-008 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-009 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-010 | mix_shift | internal_business_change | no_real_change | - | nobody | no | no | no |
| dev-011 | missing_day | pipeline_data_bug | pipeline_data_bug | - | data-platform | yes | yes | yes |
| dev-012 | duplicate_load | pipeline_data_bug | pipeline_data_bug | - | data-platform | yes | yes | yes |
| dev-013 | unit_change | pipeline_data_bug | pipeline_data_bug | price_band = 200+ | catalog-data | yes | yes | yes |
| dev-014 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
| dev-015 | nothing_happened | no_real_change | no_real_change | - | nobody | yes | yes | yes |
