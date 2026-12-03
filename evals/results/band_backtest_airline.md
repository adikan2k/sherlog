# Noise bands on clean data: airline

| metric | period | judged | band 2.5 | band 3 | band 3.5 | band 4 | band 5 | band 2.5, scan 3.5 | band 2.5, scan 4 | band 2.5, scan 5 | band 2.5, scan 6 | band 3, scan 3.5 | band 3, scan 4 | band 3, scan 5 | band 3, scan 6 | band 3.5, scan 3.5 | band 3.5, scan 4 | band 3.5, scan 5 | band 3.5, scan 6 | band 4, scan 3.5 | band 4, scan 4 | band 4, scan 5 | band 4, scan 6 | band 5, scan 3.5 | band 5, scan 4 | band 5, scan 5 | band 5, scan 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 222 | 17.1% | 12.6% | 9.9% | 6.8% | 5.0% | 24.8% | 24.8% | 20.3% | 18.5% | 20.7% | 20.7% | 16.2% | 14.4% | 18.0% | 18.0% | 13.5% | 11.7% | 16.7% | 16.7% | 11.7% | 9.9% | 15.8% | 15.8% | 10.8% | 9.0% |
| cancellation_rate | calibration (January to November 2022) | 222 | 10.4% | 7.2% | 6.3% | 4.5% | 4.1% | 35.6% | 31.5% | 26.1% | 23.9% | 35.6% | 31.1% | 25.2% | 21.6% | 35.6% | 31.1% | 25.2% | 21.6% | 35.1% | 30.6% | 24.8% | 21.2% | 35.1% | 30.6% | 24.8% | 21.2% |
| late_arrival_rate | calibration (January to November 2022) | 222 | 5.4% | 3.2% | 2.3% | 0.9% | 0.5% | 18.0% | 14.9% | 9.0% | 7.2% | 17.1% | 14.0% | 8.1% | 5.4% | 17.1% | 14.0% | 7.2% | 4.5% | 16.7% | 13.1% | 6.3% | 3.2% | 16.7% | 12.6% | 5.9% | 2.7% |

No pair on the lists keeps every metric and period within 10%. Set nothing from this table: a setting left out means the weekly constant, which is noisier than the budget here.
