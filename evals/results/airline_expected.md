# The airline replay's expected labels

Written by `scripts/airline_expected.py` before any full replay (D-082). Each day is
judged with the calibrated band (thresholds from January to November 2022 only),
once with every airline and once with Southwest (WN) taken out of the day and its
history. A fixed rule; it sets no threshold.

| day | weekday | metric | value | status | value without WN | status without WN | label |
|---|---|---|---|---|---|---|---|
| 2022-12-01 | Thu | flights | 18,612 | no_real_change | 14,965 | no_real_change | quiet |
| 2022-12-01 | Thu | cancellation_rate | 1.26% | no_real_change | 1.50% | no_real_change | quiet |
| 2022-12-01 | Thu | late_arrival_rate | 18.87% | no_real_change | 19.18% | no_real_change | quiet |
| 2022-12-02 | Fri | flights | 18,600 | moved | 14,958 | no_real_change | Southwest alone |
| 2022-12-02 | Fri | cancellation_rate | 0.57% | no_real_change | 0.69% | no_real_change | quiet |
| 2022-12-02 | Fri | late_arrival_rate | 17.77% | no_real_change | 18.06% | no_real_change | quiet |
| 2022-12-03 | Sat | flights | 16,179 | no_real_change | 12,831 | no_real_change | quiet |
| 2022-12-03 | Sat | cancellation_rate | 0.69% | no_real_change | 0.83% | no_real_change | quiet |
| 2022-12-03 | Sat | late_arrival_rate | 16.81% | no_real_change | 16.92% | no_real_change | quiet |
| 2022-12-04 | Sun | flights | 18,603 | no_real_change | 14,695 | no_real_change | quiet |
| 2022-12-04 | Sun | cancellation_rate | 0.44% | no_real_change | 0.47% | no_real_change | quiet |
| 2022-12-04 | Sun | late_arrival_rate | 21.42% | no_real_change | 20.79% | no_real_change | quiet |
| 2022-12-05 | Mon | flights | 18,699 | no_real_change | 14,931 | no_real_change | quiet |
| 2022-12-05 | Mon | cancellation_rate | 0.31% | no_real_change | 0.33% | no_real_change | quiet |
| 2022-12-05 | Mon | late_arrival_rate | 18.64% | no_real_change | 18.15% | no_real_change | quiet |
| 2022-12-06 | Tue | flights | 17,721 | no_real_change | 13,959 | no_real_change | quiet |
| 2022-12-06 | Tue | cancellation_rate | 0.58% | no_real_change | 0.62% | no_real_change | quiet |
| 2022-12-06 | Tue | late_arrival_rate | 12.53% | no_real_change | 13.36% | no_real_change | quiet |
| 2022-12-07 | Wed | flights | 17,814 | no_real_change | 14,052 | no_real_change | quiet |
| 2022-12-07 | Wed | cancellation_rate | 0.30% | no_real_change | 0.33% | no_real_change | quiet |
| 2022-12-07 | Wed | late_arrival_rate | 16.05% | no_real_change | 17.41% | no_real_change | quiet |
| 2022-12-08 | Thu | flights | 18,688 | no_real_change | 14,922 | no_real_change | quiet |
| 2022-12-08 | Thu | cancellation_rate | 0.35% | no_real_change | 0.39% | no_real_change | quiet |
| 2022-12-08 | Thu | late_arrival_rate | 16.02% | no_real_change | 16.84% | no_real_change | quiet |
| 2022-12-09 | Fri | flights | 18,703 | no_real_change | 14,940 | no_real_change | quiet |
| 2022-12-09 | Fri | cancellation_rate | 0.22% | no_real_change | 0.23% | no_real_change | quiet |
| 2022-12-09 | Fri | late_arrival_rate | 17.20% | no_real_change | 17.70% | no_real_change | quiet |
| 2022-12-10 | Sat | flights | 16,228 | no_real_change | 12,842 | no_real_change | quiet |
| 2022-12-10 | Sat | cancellation_rate | 0.51% | no_real_change | 0.61% | no_real_change | quiet |
| 2022-12-10 | Sat | late_arrival_rate | 20.05% | no_real_change | 20.02% | no_real_change | quiet |
| 2022-12-11 | Sun | flights | 18,588 | no_real_change | 14,678 | no_real_change | quiet |
| 2022-12-11 | Sun | cancellation_rate | 1.06% | no_real_change | 1.19% | no_real_change | quiet |
| 2022-12-11 | Sun | late_arrival_rate | 23.78% | no_real_change | 23.57% | no_real_change | quiet |
| 2022-12-12 | Mon | flights | 18,639 | no_real_change | 14,877 | no_real_change | quiet |
| 2022-12-12 | Mon | cancellation_rate | 0.75% | no_real_change | 0.90% | no_real_change | quiet |
| 2022-12-12 | Mon | late_arrival_rate | 20.31% | no_real_change | 22.12% | no_real_change | quiet |
| 2022-12-13 | Tue | flights | 17,637 | no_real_change | 13,875 | no_real_change | quiet |
| 2022-12-13 | Tue | cancellation_rate | 2.40% | no_real_change | 2.21% | no_real_change | quiet |
| 2022-12-13 | Tue | late_arrival_rate | 28.48% | no_real_change | 26.46% | no_real_change | quiet |
| 2022-12-14 | Wed | flights | 17,732 | no_real_change | 13,970 | no_real_change | quiet |
| 2022-12-14 | Wed | cancellation_rate | 0.71% | no_real_change | 0.86% | no_real_change | quiet |
| 2022-12-14 | Wed | late_arrival_rate | 20.28% | no_real_change | 19.72% | no_real_change | quiet |
| 2022-12-15 | Thu | flights | 18,807 | no_real_change | 15,037 | no_real_change | quiet |
| 2022-12-15 | Thu | cancellation_rate | 0.94% | no_real_change | 1.06% | no_real_change | quiet |
| 2022-12-15 | Thu | late_arrival_rate | 32.10% | no_real_change | 31.97% | no_real_change | quiet |
| 2022-12-16 | Fri | flights | 19,226 | moved | 15,309 | no_real_change | Southwest alone |
| 2022-12-16 | Fri | cancellation_rate | 1.45% | no_real_change | 1.74% | no_real_change | quiet |
| 2022-12-16 | Fri | late_arrival_rate | 34.27% | no_real_change | 33.58% | no_real_change | quiet |
| 2022-12-17 | Sat | flights | 17,061 | no_real_change | 13,666 | no_real_change | quiet |
| 2022-12-17 | Sat | cancellation_rate | 0.57% | no_real_change | 0.69% | no_real_change | quiet |
| 2022-12-17 | Sat | late_arrival_rate | 29.74% | no_real_change | 29.38% | no_real_change | quiet |
| 2022-12-18 | Sun | flights | 18,648 | no_real_change | 14,731 | no_real_change | quiet |
| 2022-12-18 | Sun | cancellation_rate | 0.63% | no_real_change | 0.79% | no_real_change | quiet |
| 2022-12-18 | Sun | late_arrival_rate | 24.24% | no_real_change | 24.47% | no_real_change | quiet |
| 2022-12-19 | Mon | flights | 18,798 | no_real_change | 14,878 | no_real_change | quiet |
| 2022-12-19 | Mon | cancellation_rate | 0.95% | no_real_change | 1.01% | no_real_change | quiet |
| 2022-12-19 | Mon | late_arrival_rate | 26.09% | no_real_change | 26.15% | no_real_change | quiet |
| 2022-12-20 | Tue | flights | 18,470 | moved | 14,550 | moved | broad |
| 2022-12-20 | Tue | cancellation_rate | 1.79% | no_real_change | 2.20% | no_real_change | quiet |
| 2022-12-20 | Tue | late_arrival_rate | 24.13% | no_real_change | 22.95% | no_real_change | quiet |
| 2022-12-21 | Wed | flights | 18,882 | moved | 14,964 | no_real_change | Southwest alone |
| 2022-12-21 | Wed | cancellation_rate | 2.86% | no_real_change | 2.42% | no_real_change | quiet |
| 2022-12-21 | Wed | late_arrival_rate | 31.70% | moved | 29.97% | moved | broad |
| 2022-12-22 | Thu | flights | 19,182 | no_real_change | 15,264 | no_real_change | quiet |
| 2022-12-22 | Thu | cancellation_rate | 12.99% | moved | 9.60% | moved | broad |
| 2022-12-22 | Thu | late_arrival_rate | 49.49% | moved | 47.08% | moved | broad |
| 2022-12-23 | Fri | flights | 19,145 | moved | 15,227 | no_real_change | Southwest alone |
| 2022-12-23 | Fri | cancellation_rate | 27.58% | moved | 25.19% | moved | broad |
| 2022-12-23 | Fri | late_arrival_rate | 62.14% | moved | 58.56% | moved | broad |
| 2022-12-24 | Sat | flights | 14,772 | moved | 11,520 | no_real_change | Southwest alone |
| 2022-12-24 | Sat | cancellation_rate | 21.88% | moved | 15.73% | moved | broad |
| 2022-12-24 | Sat | late_arrival_rate | 55.53% | moved | 50.39% | moved | broad |
| 2022-12-25 | Sun | flights | 15,142 | moved | 11,552 | moved | broad |
| 2022-12-25 | Sun | cancellation_rate | 20.94% | moved | 11.40% | moved | broad |
| 2022-12-25 | Sun | late_arrival_rate | 43.19% | no_real_change | 36.58% | no_real_change | quiet |
| 2022-12-26 | Mon | flights | 18,525 | no_real_change | 14,607 | no_real_change | quiet |
| 2022-12-26 | Mon | cancellation_rate | 21.67% | moved | 6.69% | moved | broad |
| 2022-12-26 | Mon | late_arrival_rate | 47.28% | no_real_change | 44.94% | no_real_change | quiet |
| 2022-12-27 | Tue | flights | 18,284 | no_real_change | 14,366 | no_real_change | quiet |
| 2022-12-27 | Tue | cancellation_rate | 17.21% | moved | 2.90% | no_real_change | Southwest alone |
| 2022-12-27 | Tue | late_arrival_rate | 38.71% | no_real_change | 35.01% | no_real_change | quiet |
| 2022-12-28 | Wed | flights | 18,166 | no_real_change | 14,248 | no_real_change | quiet |
| 2022-12-28 | Wed | cancellation_rate | 15.82% | moved | 2.44% | no_real_change | Southwest alone |
| 2022-12-28 | Wed | late_arrival_rate | 28.29% | no_real_change | 28.31% | moved | quiet |
| 2022-12-29 | Thu | flights | 18,377 | no_real_change | 14,459 | no_real_change | quiet |
| 2022-12-29 | Thu | cancellation_rate | 13.65% | moved | 0.77% | no_real_change | Southwest alone |
| 2022-12-29 | Thu | late_arrival_rate | 24.37% | no_real_change | 25.46% | no_real_change | quiet |
| 2022-12-30 | Fri | flights | 18,339 | no_real_change | 14,421 | no_real_change | quiet |
| 2022-12-30 | Fri | cancellation_rate | 0.71% | no_real_change | 0.60% | no_real_change | quiet |
| 2022-12-30 | Fri | late_arrival_rate | 25.26% | no_real_change | 25.53% | no_real_change | quiet |
| 2022-12-31 | Sat | flights | 14,828 | no_real_change | 11,572 | no_real_change | quiet |
| 2022-12-31 | Sat | cancellation_rate | 1.29% | no_real_change | 1.36% | no_real_change | quiet |
| 2022-12-31 | Sat | late_arrival_rate | 26.00% | no_real_change | 25.86% | no_real_change | quiet |
| 2023-01-01 | Sun | flights | 15,856 | moved | 11,938 | moved | broad |
| 2023-01-01 | Sun | cancellation_rate | 1.72% | no_real_change | 2.06% | no_real_change | quiet |
| 2023-01-01 | Sun | late_arrival_rate | 25.97% | no_real_change | 25.13% | no_real_change | quiet |
| 2023-01-02 | Mon | flights | 18,075 | no_real_change | 14,157 | no_real_change | quiet |
| 2023-01-02 | Mon | cancellation_rate | 4.40% | no_real_change | 4.13% | no_real_change | quiet |
| 2023-01-02 | Mon | late_arrival_rate | 39.89% | no_real_change | 38.51% | no_real_change | quiet |
| 2023-01-03 | Tue | flights | 17,683 | no_real_change | 13,763 | no_real_change | quiet |
| 2023-01-03 | Tue | cancellation_rate | 3.89% | no_real_change | 3.95% | no_real_change | quiet |
| 2023-01-03 | Tue | late_arrival_rate | 38.90% | moved | 38.50% | no_real_change | Southwest alone |
| 2023-01-04 | Wed | flights | 16,989 | no_real_change | 13,203 | no_real_change | quiet |
| 2023-01-04 | Wed | cancellation_rate | 5.01% | moved | 5.26% | moved | broad |
| 2023-01-04 | Wed | late_arrival_rate | 35.21% | moved | 36.16% | moved | broad |
| 2023-01-05 | Thu | flights | 17,021 | moved | 13,280 | moved | broad |
| 2023-01-05 | Thu | cancellation_rate | 1.24% | no_real_change | 1.24% | no_real_change | quiet |
| 2023-01-05 | Thu | late_arrival_rate | 24.49% | no_real_change | 25.60% | no_real_change | quiet |
| 2023-01-06 | Fri | flights | 17,087 | moved | 13,331 | moved | broad |
| 2023-01-06 | Fri | cancellation_rate | 0.58% | no_real_change | 0.65% | no_real_change | quiet |
| 2023-01-06 | Fri | late_arrival_rate | 14.75% | no_real_change | 16.52% | no_real_change | quiet |
| 2023-01-07 | Sat | flights | 15,589 | no_real_change | 12,644 | no_real_change | quiet |
| 2023-01-07 | Sat | cancellation_rate | 0.28% | no_real_change | 0.34% | no_real_change | quiet |
| 2023-01-07 | Sat | late_arrival_rate | 15.33% | no_real_change | 16.59% | no_real_change | quiet |
| 2023-01-08 | Sun | flights | 17,773 | no_real_change | 14,177 | no_real_change | quiet |
| 2023-01-08 | Sun | cancellation_rate | 0.42% | no_real_change | 0.50% | no_real_change | quiet |
| 2023-01-08 | Sun | late_arrival_rate | 16.04% | no_real_change | 17.29% | no_real_change | quiet |
| 2023-01-09 | Mon | flights | 18,233 | no_real_change | 14,477 | no_real_change | quiet |
| 2023-01-09 | Mon | cancellation_rate | 0.69% | no_real_change | 0.72% | no_real_change | quiet |
| 2023-01-09 | Mon | late_arrival_rate | 13.29% | no_real_change | 14.41% | no_real_change | quiet |
| 2023-01-10 | Tue | flights | 17,068 | no_real_change | 13,391 | moved | quiet |
| 2023-01-10 | Tue | cancellation_rate | 1.01% | no_real_change | 0.66% | no_real_change | quiet |
| 2023-01-10 | Tue | late_arrival_rate | 14.75% | no_real_change | 14.47% | no_real_change | quiet |
