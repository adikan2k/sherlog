# FAILURES.md

Every real failure goes here. This file is the answer to "what went wrong?"

## Template

### F-000 Short name
- **Date:**
- **What broke:**
- **How it was found:** (which case, which metric, which trace)
- **Root cause:**
- **Fix:**
- **Before / after:** (numbers from the eval run)
- **What it taught me:**

### F-001 The noise band is calendar-blind
- **Date:** 2026-11-29 (Week 1, Tasks 4, 10 and 11)
- **What broke:** the band learns real events as normal swing, and compares the weeks after an event with a baseline that still contains it.
  - It misses the late-rate jump after the truckers' strike (12.8% against 5.7%, more than tripled) because the 20 weeks before hold the March 2018 crisis. The band there is ±24 points.
  - It flags the rebound after an event as a move: revenue after the World Cup (+38%, +45%), the late rate after Christmas (−6, −10 and −9 points). Those are 2 of 16 and 3 of 16 ordinary 2018 weeks, so 12.5% and 18.8% "false alarms", above the 10% trigger.
  - A planted São Paulo drop on 2018-08-06 was missed (−13.8% against a ±57% band) because the strike and the World Cup sit in its history.
- **How it was found:** the first real baseline runs (Task 4), the first day-3 attempt (Task 10), and the clean-data backtest and real-event check (Task 11). Tables in `evals/results/backtest_olist.md` and `evals/results/events_olist.md`.
- **Root cause:** the baseline (median of 4 weeks) and the history (20 weeks) treat every week alike. Medians resist one odd week, not an episode of several, and not a baseline window that holds a holiday.
- **Fix:** none in Week 1. The band's constants are frozen (D-013, D-023), and a trend adjustment would not help because trend is not the cause. Proposed for week 3, when the event calendar exists: leave known event weeks out of both the baseline and the history. That is a design change for the owner to approve.
- **Before / after:** before, 2018 false alarms are revenue 12.5% and late rate 18.8%; the strike late-rate week is missed. After: to be measured.
- **What it taught me:** a robust statistic is robust to outliers, not to episodes. And a backtest of false alarms says nothing about misses; the real-event check is what showed the miss.

### F-002 A believable mix shift is invisible on Olist's weekly late rate
- **Date:** 2026-11-29 (Week 1, Task 13)
- **What broke:** the mix-shift trap cannot be planted at a believable size and still be "meant to be found". To be findable, a case must move the rate outside its normal band. Removing **90%** of every below-average state's deliveries in a week, which is most of the business, moves the late rate by +1.0, +1.9, +3.7, +3.1 and +6.7 points in five calm weeks. The bands there are ±2.6–4.3, ±3.8, ±3.2, ±7.2–8.2 and ±17–20 points; only one week clears.
- **How it was found:** a feasibility check before writing the Olist mix-shift draw (Task 13).
- **Root cause:** the weekly late rate swings a few points on its own (F-001), and the states differ by only a few points from each other, so reweighting them cannot beat the swing.
- **Fix:** D-025 changed what makes a case valid. A mix shift now only needs to move the overall rate more than 0.5 points while each planted segment's own rate holds within 0.5 points. B1's band need not notice. Three mix-shift cases are in the development set, and B1 is expected to miss most of them, which is the honest result.
- **Before / after:** before, 0 of 3 mix-shift cases could be generated; after, 3 of 3 (11 redraws at most).
- **What it taught me:** check that a trap can actually be planted before building the case set around it.

**F-001 update (Task 15, first B1 score).** All eight B1 misses on the first 15
cases are this failure: three segment drops, two two-dimension drops and three
mix shifts, each material (at least a 10% move, or 0.5 points for a mix shift),
each called "no real change" by the band. Before: 7 of 15. After: to be measured
once a fix is approved.
