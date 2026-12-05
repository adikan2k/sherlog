# The airline replay of December 2022, run once (D-082, D-083)

**Version 2, 3 December 2026.** One paid run, `r002`, with the model on. Every number below
comes from `scripts/replay_report.py`, which reads only the saved run
(`<data folder>/runs/replay/r002/`). The expected answers were written into D-082 before any
full run.

## What was run

Real US flights (Bureau of Transportation Statistics, on-time table) were fed to Sherlog one
day at a time, 1 December 2022 to 10 January 2023, on a simulated clock. Each day: land the
day's flights, log the load, check three metrics (flights, cancellation rate, late-arrival
rate) against their normal range, group alerts into incidents, run the free statistics on every
open incident day, and pay for an investigation only on an incident's first day or when the
statistics' picture changes (rule A, at most five per incident). Every investigation stopped at
the approval step: 17 drafts are waiting for approval, and nothing was sent.

```
SHERLOG_ALLOW_API=1 uv run python -m replay --dataset airline --reset --speed 0 --model on --max-usd 1.00 --double-day 2022-12-13
```

**Real:** the flights, the dates, the holidays, the storm and its public warnings, and the
news notes, each visible only from the day it was published. **Simulated, and marked so:** the
owners file (one desk per airline), the change log, and one planted data bug: 13 December was
loaded twice while the load log said success both times.

Thresholds were set on January to November 2022 only (D-082, D-083). The calibration knew
every calendar entry in advance; the replay saw each only once it was public, so the measured
false-alarm rate is a little optimistic.

## Headline

The site's airline page now pairs each paid investigation with `r004`, a fresh statistics-only
run of the same days at current code (D-089); its tally is the same as `r001`'s below.

| | Statistics only (free dry run, r001) | With the model (paid run, r002) |
|---|---|---|
| Alert days answered right | 15 | 13 |
| Wrong | 6 | 8 |
| Not scored (broad, no calendar entry) | 4 | 4 |
| False alarms on quiet days | 1 | 1 |
| Expected alerts that never fired | none | none |
| Cost | $0 | $0.1177 (17 paid investigations, 245 model calls) |

Per paid investigation: $0.0069 and 67.1 s on average. The whole paid run took 1,179 s.

**What went right.** The three stories the replay was built for were each found by code:
- **13 Dec, the planted data bug.** Flights +97.1%; the data check found duplicate flight ids
  although the load log said success. Data bug in `ontime`, sent to `data-pipeline`.
- **22 to 26 Dec, the storm.** Cancellations rose to 13.0% (from about 0.6%) and stayed high on
  every airline. External event, for the operations desk's information.
- **27 to 29 Dec, Southwest alone.** Putting Southwest back returns the national rate to normal.
  The statistics named Southwest and sent it to Southwest's desk on 28 and 29 December.

**What went wrong.**
1. **The model talked itself out of Southwest on 27 Dec (F-027).** It read the dated note on
   Southwest's reduced schedule, decided the documented disruption "explained" the rise, and
   ruled out the Southwest hypothesis instead of supporting it. No cause survived, so it
   abstained. Code had the right answer that day; the model overruled it.
2. **The model did worse than the statistics alone:** 13 right against 15. Besides 27 Dec, two
   wrong answers are not about the weak flights label: late arrivals on 21 Dec (the storm's
   first day) were put down to afternoon departures, and on 3 Jan the model abstained where
   the expected answer names Southwest.
3. **Five of the eight wrong answers are the flights "Southwest alone" days**, a label D-082
   called weak before the run: the holiday schedule was busier, and Southwest is the largest
   airline, so taking it out shrinks any rise.
4. **The one false alarm is a knock-on of the planted bug.** The doubled 13 December stayed in
   the history, raised the normal level for later Tuesdays, and set off a flights alert on
   10 January. A data bug left uncleaned causes false alarms later.

## Every alert day


| day | metric | run | why | answer → first owner | verdict | cost | time |
|---|---|---|---|---|---|---|---|
| 2022-12-02 | flights | paid | first day | internal business change (airline OO, airline WN) → operations-desk | wrong | $0.0084 | 79.9 s |
| 2022-12-13 | flights | paid | first day | pipeline data bug → data-pipeline | right | $0.0074 | 71.0 s |
| 2022-12-16 | flights | paid | first day | internal business change (departure_time evening) → schedule-planning | wrong | $0.0072 | 70.6 s |
| 2022-12-21 | flights | paid | first day | abstain → schedule-planning | wrong | $0.0072 | 69.2 s |
| 2022-12-21 | late_arrival_rate | paid | first day | internal business change (departure_time afternoon, distance medium) → schedule-planning | wrong | $0.0065 | 69.1 s |
| 2022-12-22 | cancellation_rate | paid | first day | external event → operations-desk | right | $0.0076 | 70.0 s |
| 2022-12-22 | late_arrival_rate | paid | the picture changed: internal business change (departure_time afternoon) → external event | external event → operations-desk | right | $0.0075 | 70.5 s |
| 2022-12-23 | flights | paid | the picture changed: internal business change (departure_time evening) → internal business change (distance long) | internal business change (distance long, departure_time evening) → network-planning | wrong | $0.0073 | 69.6 s |
| 2022-12-23 | cancellation_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 1.5 s |
| 2022-12-23 | late_arrival_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 1.6 s |
| 2022-12-24 | flights | paid | the picture changed: internal business change (distance long) → internal business change (distance short) | internal business change (distance short, airline DL) → network-planning | wrong | $0.0081 | 74.6 s |
| 2022-12-24 | cancellation_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 1.5 s |
| 2022-12-24 | late_arrival_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 1.6 s |
| 2022-12-25 | flights | paid | the picture changed: internal business change (distance short) → external event | external event → operations-desk | right | $0.0084 | 87.5 s |
| 2022-12-25 | cancellation_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 2.0 s |
| 2022-12-26 | cancellation_rate | statistics | same picture as the last investigation | external event → operations-desk | right | $0.0000 | 1.6 s |
| 2022-12-27 | cancellation_rate | paid | the picture changed: external event → internal business change (airline WN) | abstain → network-planning | wrong | $0.0037 | 34.3 s |
| 2022-12-28 | cancellation_rate | statistics | same picture as the last investigation | internal business change (airline WN, distance short) → wn-desk | right | $0.0000 | 1.3 s |
| 2022-12-29 | cancellation_rate | statistics | same picture as the last investigation | internal business change (airline WN, distance short) → wn-desk | right | $0.0000 | 1.4 s |
| 2023-01-01 | flights | paid | first day | external event → operations-desk | right | $0.0074 | 72.0 s |
| 2023-01-03 | late_arrival_rate | paid | first day | abstain → regional-operations | wrong | $0.0070 | 67.8 s |
| 2023-01-04 | cancellation_rate | paid | first day | abstain → regional-operations | not scored | $0.0026 | 30.4 s |
| 2023-01-04 | late_arrival_rate | paid | the picture changed: internal business change (origin_region west) → internal business change (origin_region south) | abstain → regional-operations | not scored | $0.0078 | 69.5 s |
| 2023-01-05 | flights | paid | first day | internal business change (distance short, origin_region south) → network-planning | not scored | $0.0081 | 76.9 s |
| 2023-01-06 | flights | statistics | same picture as the last investigation | internal business change (distance short, departure_time afternoon) → network-planning | not scored | $0.0000 | 1.3 s |
| 2023-01-10 | flights | paid | first day | abstain → schedule-planning | false alarm | $0.0055 | 58.2 s |

"Paid" is a model investigation, saved as waiting for approval; "statistics" is the free
path. "Not scored" days are broad moves outside any calendar entry (D-082).

## What this does and does not show

- Sherlog ran a month of real data unattended, day by day, with no hindsight, for $0.12.
- It separated a data bug, a nationwide storm and one airline's own failure, by code.
- The model's part did not help on this data, which matches the transfer finding (F-024): the
  rules carry most of the right answers.
- One run, not repeated; one planted fault; no approvals given.
- Run `r002` was saved before a final-review fix: its paid reports' "what changed" blocks compare
  with the previous day's record, not with the last paid report. Runs from now on compare
  with the last report (spec 5.8).
