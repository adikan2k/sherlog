# Lead test on clean data: airline

Rows counted: every judged segment (5% share or more) of every clean week, as if a written entry named it; a row is a false alarm when its lead_stat reaches k and putting it back closes at least half of the total's move.

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 3396 | 6.2% | 4.8% | 3.9% | 3.1% | 2.8% | 2.4% | 2.1% | 1.6% | 1.2% | 1.0% | 0.7% | 0.6% | 0.5% |
| cancellation_rate | calibration (January to November 2022) | 3396 | 4.2% | 3.4% | 2.8% | 2.4% | 2.0% | 1.7% | 1.6% | 1.4% | 1.3% | 1.1% | 1.1% | 1.0% | 1.0% |
| late_arrival_rate | calibration (January to November 2022) | 3377 | 1.5% | 1.0% | 0.7% | 0.6% | 0.5% | 0.4% | 0.3% | 0.2% | 0.1% | 0.1% | 0.1% | 0.1% | 0.0% |

Weeks behind each period's segment rows (M5: a plateau period is short):

| metric | period | weeks |
|---|---|---|
| cancellation_rate | calibration (January to November 2022) | 222 |
| flights | calibration (January to November 2022) | 222 |
| late_arrival_rate | calibration (January to November 2022) | 222 |

Chosen lead_k per metric (None = off; switched on only below the metric's claim_k, D-071): {'flights': 2.0, 'cancellation_rate': 2.0, 'late_arrival_rate': 2.0}
