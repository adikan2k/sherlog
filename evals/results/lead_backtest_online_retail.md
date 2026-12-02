# Lead test on clean data: online_retail

Rows counted: every judged segment (5% share or more) of every clean week, as if a written entry named it; a row is a false alarm when its lead_stat reaches k and putting it back closes at least half of the total's move.

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| invoices | steady (January to August 2011) | 180 | 3.3% | 1.1% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| invoices | autumn rise (September to November 2011) | 150 | 6.7% | 4.7% | 3.3% | 1.3% | 0.7% | 0.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| revenue | steady (January to August 2011) | 165 | 9.1% | 6.7% | 4.2% | 3.0% | 2.4% | 1.2% | 1.2% | 0.6% | 0.6% | 0.6% | 0.0% | 0.0% | 0.0% |
| revenue | autumn rise (September to November 2011) | 145 | 13.1% | 11.0% | 8.3% | 5.5% | 5.5% | 5.5% | 4.8% | 3.4% | 3.4% | 3.4% | 3.4% | 3.4% | 3.4% |
| cancellation_rate | steady (January to August 2011) | 179 | 6.7% | 5.6% | 3.9% | 2.8% | 2.8% | 1.7% | 1.1% | 1.1% | 1.1% | 1.1% | 0.6% | 0.6% | 0.0% |
| cancellation_rate | autumn rise (September to November 2011) | 150 | 4.0% | 2.7% | 1.3% | 0.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Weeks behind each period's segment rows (M5: a plateau period is short):

| metric | period | weeks |
|---|---|---|
| cancellation_rate | autumn rise (September to November 2011) | 13 |
| cancellation_rate | steady (January to August 2011) | 15 |
| invoices | autumn rise (September to November 2011) | 13 |
| invoices | steady (January to August 2011) | 15 |
| revenue | autumn rise (September to November 2011) | 13 |
| revenue | steady (January to August 2011) | 15 |

Chosen lead_k per metric (None = off; switched on only below the metric's claim_k, D-071): {'invoices': 2.0, 'revenue': 3.0, 'cancellation_rate': 2.0}
