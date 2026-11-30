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
