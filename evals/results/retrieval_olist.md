# Retrieval eval: olist, keyword search (FTS5, BM25), top 5 (D-068)

| query | as of | recall@5 | stale pick | leak | top hits |
|---|---|---|---|---|---|
| how is revenue calculated, does it include freight | 2018-03-05 | 1.00 | no | no | incident-2017-06-dashboard-join, definition-revenue-v1, event-delivery_crisis_2018 |
| what counts as an order in the orders metric | 2017-10-02 | 0.00 | no | no | table-order_facts, table-products, table-item_facts |
| late rate definition: when is a delivery late | 2018-04-02 | 1.00 | no | no | table-order_facts, definition-late_rate-v1, incident-2018-03-postal-strike-note |
| average delivery days formula | 2017-11-06 | 1.00 | no | no | definition-avg_delivery_days-v1, table-order_facts, table-orders |
| are canceled orders excluded from the order count | 2018-01-08 | 1.00 | no | no | table-orders, definition-orders-v1, definition-revenue-v1 |
| where does the payment type come from for an order with several payments | 2017-09-04 | 1.00 | no | no | table-order_payments, table-order_facts, table-order_items |
| price band column, goods value without freight | 2018-02-05 | 1.00 | no | no | table-item_facts, table-order_facts, table-order_items |
| estimated delivery date column | 2017-12-04 | 1.00 | no | no | table-orders, table-order_facts, table-order_items |
| product category english names translation | 2017-07-03 | 1.00 | no | no | table-category_names, table-products, table-order_items |
| seller location state | 2018-06-04 | 1.00 | no | no | table-sellers, definition-orders-v1, definition-revenue-v1 |
| customer state and zip code | 2018-05-07 | 1.00 | no | no | table-customers, table-sellers, definition-orders-v1 |
| review scores table | 2017-08-07 | 1.00 | no | no | table-order_reviews, table-products, table-order_items |
| orders counted twice after a loader re-run | 2018-05-14 | 1.00 | no | no | incident-2017-04-duplicate-order-load, incident-2018-01-partial-day, incident-2017-06-dashboard-join |
| dashboard revenue too high, orders with two payments counted twice | 2017-11-13 | 1.00 | no | no | incident-2017-06-dashboard-join, incident-2017-09-currency-switch, table-customers |
| late orders shifted by a day after a timezone change | 2018-01-15 | 1.00 | no | no | incident-2017-08-payments-timezone, incident-2018-01-partial-day, definition-late_rate-v1 |
| revenue suddenly five times smaller, currency | 2017-12-04 | 1.00 | no | no | incident-2017-08-payments-timezone, incident-2017-09-currency-switch, incident-2017-06-dashboard-join |
| item rows missing, load hit a row limit | 2018-03-12 | 1.00 | no | no | incident-2017-10-truncated-items, incident-2018-01-partial-day, table-order_items |
| orders report shows more orders than placed, counting items | 2018-02-19 | 1.00 | no | no | table-order_facts, incident-2017-09-currency-switch, table-order_reviews |
| half a day of orders missing, load ran early | 2018-04-16 | 1.00 | no | no | incident-2018-01-partial-day, incident-2017-10-truncated-items, incident-2017-04-duplicate-order-load |
| boleto payments down for two days | 2018-06-11 | 1.00 | no | no | incident-2018-02-boleto-outage, table-order_payments, incident-2017-06-dashboard-join |
| was the late delivery spike caused by a postal strike | 2018-04-09 | 0.50 | no | no | incident-2018-03-postal-strike-note, incident-2018-02-boleto-outage, table-order_facts |
| black friday sales week | 2017-11-20 | 1.00 | no | no | event-black_friday_2017, definition-orders-v1, definition-revenue-v1 |
| christmas holiday orders | 2017-12-25 | 1.00 | no | no | event-christmas_2017, table-orders, definition-orders-v1 |
| truck drivers strike deliveries stopped | 2018-05-28 | 1.00 | no | no | event-truckers_strike_2018, incident-2018-03-postal-strike-note, incident-2017-10-truncated-items |
| world cup football matches | 2018-06-18 | 1.00 | no | no | event-world_cup_2018 |
| data ends, last weeks incomplete | 2018-08-20 | 1.00 | no | no | event-dataset_tail_2018, incident-2017-08-payments-timezone, table-orders |
| march deliveries late across the country | 2018-03-19 | 1.00 | no | no | event-delivery_crisis_2018, incident-2018-03-postal-strike-note, table-order_facts |
| boleto payments down for two days | 2017-11-06 | - | no | no | table-order_payments, incident-2017-06-dashboard-join, table-customers |
| truck drivers strike deliveries stopped | 2018-02-05 | - | yes | no | incident-2017-10-truncated-items, table-order_facts, definition-avg_delivery_days-v1 |
| orders report shows more orders than placed, counting items | 2017-10-02 | - | no | no | table-order_facts, incident-2017-09-currency-switch, table-order_reviews |

Recall@5: 0.94 over 27 queries with an answer; stale picks: 0 of 27; leaks: 0 of 30.
