# Share-shift test on clean data: airline

| metric | period | rows judged | k=2 | k=2.5 | k=3 | k=3.5 | k=4 | k=4.5 | k=5 | k=5.5 | k=6 | k=6.5 | k=7 | k=7.5 | k=8 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 222 | 64.0% | 55.4% | 48.2% | 42.3% | 35.1% | 32.0% | 28.4% | 22.1% | 18.5% | 15.3% | 14.4% | 11.3% | 9.9% |
| cancellation_rate | calibration (January to November 2022) | 222 | 64.0% | 55.4% | 48.2% | 42.3% | 35.1% | 32.0% | 28.4% | 22.1% | 18.5% | 15.3% | 14.4% | 11.3% | 9.9% |
| late_arrival_rate | calibration (January to November 2022) | 222 | 70.7% | 58.6% | 45.5% | 36.0% | 26.6% | 21.6% | 17.1% | 12.2% | 9.9% | 7.2% | 5.9% | 4.5% | 3.2% |

Chosen share_k per metric (smallest k within 10% in every period; None = off); write them into semantic/<dataset>/metrics.yaml: {'flights': 8.0, 'cancellation_rate': 8.0, 'late_arrival_rate': 6.0}
