# Real-event check: US airlines, December 2022 (Step 0 of the replay brief)

Data: BTS Reporting Carrier On-Time Performance, December 2022 and January 2023 (1,095,932 scheduled flights, 17 reporting carriers). Written by `scripts/airline_event_check.py`; every 'ours' figure is computed there. Cancellation reasons are the airlines' own stated codes.

| event | figure | ours | quoted | source | reproduced |
|---|---|---|---|---|---|
| Winter storm, every airline | peak day of cancellations, all airlines but WN | 23 Dec (25.2%) | storm 23-26 Dec | [NWS WPC](https://www.wpc.ncep.noaa.gov/storm_summaries/2022/finalarchive_2022.shtml) | yes |
| Winter storm, every airline | first day after the peak under 3% cancelled, all airlines but WN | 27 Dec (2.9%) | within days (the brief, unverified) | - | yes |
| Southwest meltdown | WN cancellations, 21 Dec to 02 Jan 2023 | 16,928 | 16,900 | [US DOT](https://www.transportation.gov/briefing-room/dot-penalizes-southwest-airlines-140-million-2022-holiday-meltdown) | yes (0.2% apart) |
| Southwest meltdown | WN's worst day | 26 Dec (77.5%) | - | - | - |
| Southwest meltdown | first day after its worst under 2% cancelled | 30 Dec (1.1%) | 30 Dec | https://www.cbsnews.com/news/southwest-airlines-flights-schedule-winter-storm/; https://www.dallasnews.com/business/airlines/2022/12/30/southwest-resumes-normal-friday-schedule-after-meltdown/ | yes |
| Southwest meltdown | WN's share of all cancellations, 21 to 31 Dec | 60.5% (16,691 of 27,579) | - | - | - |

**Stated reasons, 21 to 31 Dec** (the airlines' own codes): WN: carrier 14,419, weather 2,217, national air system 55. Every other airline: weather 7,877, carrier 2,820, national air system 191.

**WN's normal rate**, 1 to 14 December: 0.5% cancelled.

**Cancellation rate by day**

| day | all airlines | all but WN | WN |
|---|---|---|---|
| Thu 15 Dec | 0.9% | 1.1% | 0.4% |
| Fri 16 Dec | 1.5% | 1.7% | 0.3% |
| Sat 17 Dec | 0.6% | 0.7% | 0.1% |
| Sun 18 Dec | 0.6% | 0.8% | 0.1% |
| Mon 19 Dec | 1.0% | 1.0% | 0.7% |
| Tue 20 Dec | 1.8% | 2.2% | 0.3% |
| Wed 21 Dec | 2.9% | 2.4% | 4.5% |
| Thu 22 Dec | 13.0% | 9.6% | 26.2% |
| Fri 23 Dec | 27.6% | 25.2% | 36.9% |
| Sat 24 Dec | 21.9% | 15.7% | 43.7% |
| Sun 25 Dec | 20.9% | 11.4% | 51.6% |
| Mon 26 Dec | 21.7% | 6.7% | 77.5% |
| Tue 27 Dec | 17.2% | 2.9% | 69.7% |
| Wed 28 Dec | 15.8% | 2.4% | 64.4% |
| Thu 29 Dec | 13.6% | 0.8% | 61.2% |
| Fri 30 Dec | 0.7% | 0.6% | 1.1% |
| Sat 31 Dec | 1.3% | 1.4% | 1.0% |
| Sun 01 Jan | 1.7% | 2.1% | 0.7% |
| Mon 02 Jan | 4.4% | 4.1% | 5.4% |
| Tue 03 Jan | 3.9% | 3.9% | 3.7% |
| Wed 04 Jan | 5.0% | 5.3% | 4.1% |
| Thu 05 Jan | 1.2% | 1.2% | 1.2% |
| Fri 06 Jan | 0.6% | 0.6% | 0.3% |
| Sat 07 Jan | 0.3% | 0.3% | 0.0% |
| Sun 08 Jan | 0.4% | 0.5% | 0.1% |

**Reading.** Both effects the replay needs are visible at daily grain: a storm that raises cancellations at every airline for about four days, and one airline that does not recover when the others do. The stated reasons separate them as well: the other airlines mostly coded their cancellations weather, Southwest mostly carrier.
