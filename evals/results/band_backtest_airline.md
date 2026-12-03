# Noise bands on clean data: airline

| metric | period | judged | band 2.5 | band 3 | band 3.5 | band 4 | band 5 | band 2.5, scan 3.5 | band 2.5, scan 4 | band 2.5, scan 5 | band 2.5, scan 6 | band 3, scan 3.5 | band 3, scan 4 | band 3, scan 5 | band 3, scan 6 | band 3.5, scan 3.5 | band 3.5, scan 4 | band 3.5, scan 5 | band 3.5, scan 6 | band 4, scan 3.5 | band 4, scan 4 | band 4, scan 5 | band 4, scan 6 | band 5, scan 3.5 | band 5, scan 4 | band 5, scan 5 | band 5, scan 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | 222 | 17.1% | 12.6% | 9.9% | 6.8% | 5.0% | 24.8% | 24.8% | 20.3% | 18.5% | 20.7% | 20.7% | 16.2% | 14.4% | 18.0% | 18.0% | 13.5% | 11.7% | 16.7% | 16.7% | 11.7% | 9.9% | 15.8% | 15.8% | 10.8% | 9.0% |
| cancellation_rate | calibration (January to November 2022) | 222 | 10.4% | 7.2% | 6.3% | 4.5% | 4.1% | 35.6% | 31.5% | 26.1% | 23.9% | 35.6% | 31.1% | 25.2% | 21.6% | 35.6% | 31.1% | 25.2% | 21.6% | 35.1% | 30.6% | 24.8% | 21.2% | 35.1% | 30.6% | 24.8% | 21.2% |
| late_arrival_rate | calibration (January to November 2022) | 222 | 5.4% | 3.2% | 2.3% | 0.9% | 0.5% | 18.0% | 14.9% | 9.0% | 7.2% | 17.1% | 14.0% | 8.1% | 5.4% | 17.1% | 14.0% | 7.2% | 4.5% | 16.7% | 13.1% | 6.3% | 3.2% | 16.7% | 12.6% | 5.9% | 2.7% |

With the size rule (D-083): a segment counts only if its own move shifts the total by at least this many of the total's spreads.

| metric | period | push | band 2.5, scan 3.5 | band 2.5, scan 4 | band 2.5, scan 5 | band 2.5, scan 6 | band 3, scan 3.5 | band 3, scan 4 | band 3, scan 5 | band 3, scan 6 | band 3.5, scan 3.5 | band 3.5, scan 4 | band 3.5, scan 5 | band 3.5, scan 6 | band 4, scan 3.5 | band 4, scan 4 | band 4, scan 5 | band 4, scan 6 | band 5, scan 3.5 | band 5, scan 4 | band 5, scan 5 | band 5, scan 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| flights | calibration (January to November 2022) | push 0.5 | 24.8% | 24.8% | 20.3% | 18.5% | 20.7% | 20.7% | 16.2% | 14.4% | 18.0% | 18.0% | 13.5% | 11.7% | 16.7% | 16.7% | 11.7% | 9.9% | 15.8% | 15.8% | 10.8% | 9.0% |
| flights | calibration (January to November 2022) | push 1 | 24.8% | 24.8% | 20.3% | 18.5% | 20.7% | 20.7% | 16.2% | 14.4% | 18.0% | 18.0% | 13.5% | 11.7% | 16.7% | 16.7% | 11.7% | 9.9% | 15.8% | 15.8% | 10.8% | 9.0% |
| flights | calibration (January to November 2022) | push 1.5 | 21.2% | 21.2% | 18.9% | 18.0% | 17.1% | 17.1% | 14.9% | 14.0% | 14.4% | 14.4% | 12.2% | 11.3% | 13.1% | 13.1% | 10.4% | 9.5% | 12.2% | 12.2% | 9.5% | 8.6% |
| flights | calibration (January to November 2022) | push 2 | 19.8% | 19.8% | 18.9% | 18.0% | 15.3% | 15.3% | 14.4% | 13.5% | 12.6% | 12.6% | 11.7% | 10.8% | 10.8% | 10.8% | 9.5% | 8.6% | 9.9% | 9.9% | 8.6% | 7.7% |
| cancellation_rate | calibration (January to November 2022) | push 0.5 | 22.1% | 20.3% | 18.5% | 16.2% | 22.1% | 19.8% | 16.7% | 13.1% | 22.1% | 19.8% | 16.7% | 12.6% | 21.6% | 19.4% | 16.2% | 11.7% | 21.6% | 19.4% | 16.2% | 11.7% |
| cancellation_rate | calibration (January to November 2022) | push 1 | 13.5% | 13.1% | 13.1% | 12.2% | 12.6% | 11.7% | 10.8% | 9.0% | 12.6% | 11.7% | 10.4% | 8.1% | 12.2% | 11.3% | 9.9% | 7.2% | 12.2% | 11.3% | 9.9% | 7.2% |
| cancellation_rate | calibration (January to November 2022) | push 1.5 | 11.3% | 11.3% | 11.3% | 10.8% | 8.1% | 8.1% | 8.1% | 7.7% | 7.7% | 7.2% | 7.2% | 6.8% | 7.2% | 6.8% | 6.3% | 5.9% | 7.2% | 6.8% | 6.3% | 5.9% |
| cancellation_rate | calibration (January to November 2022) | push 2 | 10.4% | 10.4% | 10.4% | 10.4% | 7.2% | 7.2% | 7.2% | 7.2% | 6.3% | 6.3% | 6.3% | 6.3% | 5.4% | 5.4% | 5.4% | 5.4% | 5.4% | 5.4% | 5.4% | 5.4% |
| late_arrival_rate | calibration (January to November 2022) | push 0.5 | 12.2% | 11.3% | 7.7% | 7.2% | 11.3% | 10.4% | 6.3% | 5.4% | 11.3% | 10.4% | 5.4% | 4.5% | 10.8% | 9.5% | 4.5% | 3.2% | 10.8% | 9.0% | 4.1% | 2.7% |
| late_arrival_rate | calibration (January to November 2022) | push 1 | 6.8% | 6.8% | 5.9% | 5.9% | 4.5% | 4.5% | 3.6% | 3.6% | 4.1% | 4.1% | 2.7% | 2.7% | 3.2% | 3.2% | 1.8% | 1.4% | 3.2% | 2.7% | 1.4% | 0.9% |
| late_arrival_rate | calibration (January to November 2022) | push 1.5 | 5.4% | 5.4% | 5.4% | 5.4% | 3.2% | 3.2% | 3.2% | 3.2% | 2.3% | 2.3% | 2.3% | 2.3% | 1.4% | 1.4% | 1.4% | 0.9% | 0.9% | 0.9% | 0.9% | 0.5% |
| late_arrival_rate | calibration (January to November 2022) | push 2 | 5.4% | 5.4% | 5.4% | 5.4% | 3.2% | 3.2% | 3.2% | 3.2% | 2.3% | 2.3% | 2.3% | 2.3% | 0.9% | 0.9% | 0.9% | 0.9% | 0.5% | 0.5% | 0.5% | 0.5% |

Smallest pair within 10% in every metric and period: band_k 4, scan_band_k 6, scan_min_push 1; write them into semantic/<dataset>/dataset.yaml
