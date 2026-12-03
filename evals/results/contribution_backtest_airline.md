# Contribution test on clean data: airline

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 222 | 73.0% | 64.0% | 53.2% | 45.0% | 38.3% | 30.6% | 27.5% | 23.0% | 18.5% | 15.8% | 13.1% | 12.6% | 11.3% |
| cancellation_rate | calibration (January to November 2022) | 222 | 64.4% | 52.3% | 44.1% | 40.5% | 34.7% | 29.7% | 26.6% | 24.8% | 23.0% | 22.1% | 22.1% | 20.7% | 18.9% |
| late_arrival_rate | calibration (January to November 2022) | 222 | 45.0% | 32.0% | 24.3% | 17.1% | 14.4% | 9.5% | 7.2% | 6.3% | 4.5% | 4.1% | 3.2% | 3.2% | 3.2% |

Chosen contrib_k per metric (smallest k within 10% in every period; None = off); write them into semantic/<dataset>/metrics.yaml: {'flights': None, 'cancellation_rate': None, 'late_arrival_rate': 4.5}
