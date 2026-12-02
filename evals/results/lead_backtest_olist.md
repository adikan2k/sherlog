# Lead test on clean data: olist

Rows counted: every judged segment (5% share or more) of every clean week, as if a written entry named it; a row is a false alarm when its lead_stat reaches k and putting it back closes at least half of the total's move.

| metric | period | rows judged (segment-weeks) | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| orders | growth (2017) | 682 | 0.7% | 0.4% | 0.1% | 0.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| orders | plateau (2018) | 329 | 2.4% | 1.8% | 1.5% | 0.6% | 0.6% | 0.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | growth (2017) | 707 | 1.6% | 1.3% | 0.8% | 0.4% | 0.4% | 0.4% | 0.3% | 0.3% | 0.1% | 0.1% | 0.1% | 0.1% | 0.1% |
| revenue | plateau (2018) | 338 | 3.0% | 1.5% | 0.3% | 0.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| late_rate | growth (2017) | 660 | 3.3% | 2.1% | 1.5% | 1.4% | 0.8% | 0.6% | 0.5% | 0.3% | 0.3% | 0.2% | 0.2% | 0.0% | 0.0% |
| late_rate | plateau (2018) | 327 | 3.1% | 2.4% | 2.4% | 1.8% | 1.5% | 0.6% | 0.6% | 0.6% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| avg_delivery_days | growth (2017) | 660 | 2.3% | 1.1% | 0.9% | 0.6% | 0.5% | 0.3% | 0.2% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| avg_delivery_days | plateau (2018) | 327 | 3.7% | 1.5% | 0.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Weeks behind each period's segment rows (M5: a plateau period is short):

| metric | period | weeks |
|---|---|---|
| avg_delivery_days | growth (2017) | 31 |
| avg_delivery_days | plateau (2018) | 16 |
| late_rate | growth (2017) | 31 |
| late_rate | plateau (2018) | 16 |
| orders | growth (2017) | 32 |
| orders | plateau (2018) | 16 |
| revenue | growth (2017) | 32 |
| revenue | plateau (2018) | 16 |

Chosen lead_k per metric (None = off; switched on only below the metric's claim_k, D-071): {'orders': 2.0, 'revenue': 2.0, 'late_rate': 2.0, 'avg_delivery_days': 2.0}
