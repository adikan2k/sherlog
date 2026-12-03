# Claim test on clean data: airline

Weeks counted: clean weeks with at least one harmless business entry in the window.

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 203 | 49.3% | 40.9% | 32.0% | 27.6% | 25.1% | 19.2% | 16.3% | 14.8% | 11.3% | 10.3% | 9.4% | 6.4% | 5.4% |
| cancellation_rate | calibration (January to November 2022) | 203 | 54.2% | 41.9% | 35.5% | 28.6% | 24.1% | 21.2% | 19.2% | 16.3% | 14.3% | 13.3% | 12.8% | 11.3% | 10.3% |
| late_arrival_rate | calibration (January to November 2022) | 203 | 44.3% | 31.5% | 20.7% | 16.7% | 13.8% | 10.3% | 6.4% | 4.9% | 3.4% | 2.5% | 2.0% | 1.5% | 1.0% |

Chosen claim_k per metric (the entry read right; None = off): {'flights': 7.0, 'cancellation_rate': None, 'late_arrival_rate': 5.0}

Worst case, for comparison (any segment of the named dimension):

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 203 | 71.9% | 64.0% | 51.2% | 43.3% | 37.9% | 31.5% | 28.1% | 23.2% | 19.7% | 17.7% | 16.7% | 12.8% | 11.3% |
| cancellation_rate | calibration (January to November 2022) | 203 | 74.9% | 64.5% | 51.7% | 45.8% | 38.9% | 33.0% | 30.5% | 27.1% | 24.1% | 22.2% | 21.2% | 18.7% | 17.2% |
| late_arrival_rate | calibration (January to November 2022) | 203 | 64.0% | 51.2% | 37.9% | 30.5% | 25.1% | 20.7% | 17.2% | 13.8% | 9.4% | 7.4% | 5.9% | 5.4% | 3.9% |

Worst-case k: {'flights': None, 'cancellation_rate': None, 'late_arrival_rate': 6.0}
