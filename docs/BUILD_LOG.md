# BUILD_LOG.md

Dated notes, newest first. A few lines per session: what was built, what was
decided, what surprised me.

## 2026-11-29 (week 2)
- **First B1+ score** (Task 8), on 30 cases, before any model code exists (`evals/results/b1plus_dev_first.md`): **19 of 30 cause types right, 18 of 30 on where and on owner.**
  - Definition changes 3/3, dashboard bugs 2/2, quiet weeks 4/4 (chosen without B1's band), data bugs 5/6.
  - Business changes only 5 of 15: two-dimension drops 0/3, mix shifts 0/4.
  - One costly error: a timezone shift that started on a Friday shifted only three days, and the pooled week stayed under the time-of-day line.
  - "Dropped filter" could not be made material on Olist (F-005), so there are 30 cases, not 31.
- Task 6 done: every row now returns one structured answer, B1+ classifies by six rules, and the scorer reads only the answer. 274 tests pass. A finding on the way: when the scan flags both the planted segment and one that merely overlaps it, the steadier overlapping one sits more spreads out, so ranking by distance sent the toy drop to the wrong team. Flagged segments now rank by how much of the total they explain. A preview on the 15 Week-1 cases: B1+ gets 8 cause types right (B1: 7). The scan's wider band, needed to keep false alarms down, still misses most planted drops.
- Task 5 done: the segment scan. **Its own clean-data backtest came first, and it was too noisy:** at ±3 spreads it flagged 19–21% of clean weeks for orders, revenue and delivery days, and 53% for the late rate. The one allowed adjustment, from a grid run on clean weeks only: ±4 spreads, floors unchanged. That brings the three to 6–9%. The late rate stays at 34%, logged as F-004 rather than tuned separately. 262 tests pass.
- Week 2 started on branch `week-2-agent`. Tasks 1–4 done: metric versions, case worlds carrying their own config, simulated dashboard queries with reconcile, and two new data checks. 254 tests pass.
- Every real Olist dashboard query returns exactly the official numbers over the whole data range, checked by a test.
- **The new time-of-day check was far too sensitive at first.** At 0.12 per day it flagged 75% of clean 2017 weeks, because one day's spread over the four six-hour blocks is noisy (clean maximum 0.34). The one allowed adjustment, from clean data only: a day fails above 0.40, or the pooled week above 0.10 (clean maximum 0.083). The backtest is back to the Week-1 rates. Precision was fine as set.

## 2026-11-29
- **Final review of the whole branch** (one fresh reviewer on the most capable model): ready to merge with fixes. It found no critical problems, four important ones and eight minor ones. All five Review Focus items hold. Fixed in one pass, each with a test that failed first; 224 tests pass.
  1. **Stale case cache.** The cache key now covers the dataset and eval config, the context files and the template code. Every cache hit re-checks the labels.
  2. **Planted cases left clues.** Orphan customers and reviews are now removed with their orders, and planted change-log entries are renumbered into the same id series as the background.
  3. **Labels no detector could see.** Materiality now also requires the built week to be at least 10% off its own 4-week baseline. Quiet weeks are chosen without B1's band, so the controls no longer test B1 against itself.
  4. **Shares against a gap of the opposite sign.** When the segment gap and the headline change disagree, nothing is ranked and the alert goes to the metric's owner.
- **Cases regenerated and B1 re-scored:** still 7 of 15, with the same pattern (data bugs 3/3, quiet weeks 2/2, segment drops 2/5, two-dimension 0/2, mix 0/3, zero costly errors). It now means more: the controls were not picked by B1, and every planted change is visible against its baseline. The earlier scoreboard is kept as `evals/results/b1_dev_before_review.md`.
- Eight minor findings deferred, listed in the week-1 summary.
- **First B1 score** (Task 15), recorded before anything in B1 was changed. Full table in `evals/results/b1_dev_first.md`.

  | | cases | cause type right | where right | owner right |
  |---|---|---|---|---|
  | segment drop | 5 | 2 | 2 | 2 |
  | two-dimension drop | 2 | 0 | 0 | 0 |
  | mix shift | 3 | 0 | 0 | 0 |
  | data bugs (missing day, duplicate, ×100) | 3 | 3 | 3 | 3 |
  | nothing happened | 2 | 2 | 2 | 2 |
  | **total** | **15** | **7** | **7** | **7** |

  Zero costly errors: no data bug reported as a business change, and no business change reported as a data bug. **All eight misses are the same miss:** B1 said "no real change" because the planted change fell inside its noise band (F-001). Whenever B1 did say the number moved, it named the right segment and the right owner. The two it caught were the two credit-card drops, the only segment big enough to clear the band.
- What this means for week 2: the agent's first job is not a better story. It is noticing a material change that the band calls noise. And B1's data-bug detection (3 of 3, routed to the right team with the change-log entry quoted) is a strong baseline the agent must not lose.
- Task 11 done: the clean-data backtest and the real-event check (`evals/results/`). 169 tests pass.
- **Backtest** (18 seconds): the four data checks never fail on a clean week. False alarms from the band are 0% for orders, 0% for revenue in 2017 but 12.5% in 2018, 6.5% and 18.8% for the late rate, and 6.5% and 0% for delivery days. Every 2018 flag is a week just after a real event whose baseline still contains it: the revenue rebound after the World Cup, the late rate recovering after Christmas. **Ruling: no constant changed**, because a trend adjustment would not fix aftermath. Logged as F-001.
- **Real events, computed once:**
  - Black Friday reproduces exactly (1,166 orders; next-best day 499 against the quoted 498).
  - The strike: other states −57.6% (quoted −54%) reproduces; São Paulo −32.5% (quoted −38%) does not; the late rate more than tripled (quoted "doubled").
  - The quoted March 19.0% is by *purchase* date; by delivery date March is 13.1%.
  - The 2017 "normal" is 4.3%, not 5.6%.

  The gameplan's table now carries our figures.
- **D-001 tripwire:** the strike's late-rate week sits inside the band. **Ruling: keep Olist.** The event is plain in the raw data, so the miss is the band's (F-001), not the dataset's. Raised for the owner in the week summary.
- **Day-3 target reached** (Task 10): one planted case runs end to end from the command line with statistics only. `python -m evals.cli run --case evals/cases/dev/dev-000.yaml` builds the case (60% of São Paulo sellers' orders removed in the week of 2018-04-30) and B1 gets everything right: business change, seller state = SP, owner marketplace. It ignored three harmless change-log entries near the date. 158 tests pass.
- **First attempt missed, and why.** The same kind of case planted on 2018-08-06 (60% of São Paulo *customers'* orders) came back "no real change": −13.8% against a normal range of −54% to +62%. The 20 weeks of history behind that week hold the strike (−47%, −40%) and the World Cup swings (−31%, +29%, +44%), and its baseline holds the World Cup's 988-order week. Not a code bug; the band learns real events as normal swing.
- **How wide the band is, measured on clean weeks** (excluding event windows): false alarms with ±3 spreads are orders 0%, revenue 4.2%, late rate 10.6%, delivery days 4.3%; with ±2 spreads they would be 10%, 12%, 19%, 17%. The clean data does not support narrowing the band, so nothing changes before the Task 11 backtest. The consequence: a planted change only counts as "meant to be found" if it moves the total by more than normal weekly swing, about 30% for orders even in calm 2018 weeks. Small segments cannot produce findable cases.
- Added two calendar windows no case may be planted in: Christmas and New Year 2017, and the 2018 World Cup (weekly orders dip to 1,196 and 1,001 in early July).
- Tasks 8–9 done: rule-based classify and owner lookup; the runner, printed report and `run` command. 140 tests pass.
- First real end-to-end B1 run, orders for the strike week (2018-05-21): "internal business change", −47.3% against a band of −25.7% to +34.6%, all ten data checks pass, which is right. But "where" is the 100–200 price band and the owner is pricing, which is wrong. A broad real event has no concentrated segment, and B1 has no way to say so. This is the clearest picture yet of what the agent must improve on.
- Tasks 5–7 done: simulated context and the changes stage, the four data checks, Adtributor-style attribution for counts and sums. 105 tests pass.
- The four data checks pass on six real weeks (strike, Black Friday, Christmas, March 2018, February 2017, a June week), so real events are not mistaken for broken data.
- **Finding: on real broad events the ranking has nothing to say.** In the strike week and Black Friday every segment moves together; the largest surprise is about 0.001, and the top-ranked items are price bands, which is noise. Adtributor assumes one concentrated cause. A planted single-segment drop has a surprise of 0.1 or more. Week 2 idea, not built: report "no single segment stands out" when the largest surprise is tiny.
- Confirmed Adtributor's thresholds (10% and 67%) and surprise formula from the paper's own text.
- Task 4 done: the investigation record, the noise band and the baseline stage. First run on real weeks:
  - Orders, strike week (2018-05-21): 946 against a baseline of 1,796, −47.3%, band −25.7% to +34.6% → **moved**.
  - Orders, Black Friday week: 2,973 against 1,077, +176% → **moved**.
  - Orders, a quiet June week (2018-06-11): +20.3%, inside −27.4% to +26.7% → no real change.
  - Orders, March 2017: too little history (5 usable weeks of the 12 needed), as designed.
  - **Late rate, week after the strike (2018-05-28): 12.8% against 5.7%, +7.1 points, but the band is −24.4 to +23.0 points → not flagged.** The weekly late rate by delivery week runs in episodes several weeks long: 14–17% over Christmas 2017, 19–20% from late March to mid-April 2018, 12–13% after the strike. The 20-week band learns those episodes as normal swing. Not tuned now: the band constants change only from the Task 11 backtest, and Task 11's real-event check raises D-001 if an event week sits inside the band. Note the backtest measures false alarms, not misses; this is a miss.
  - The March 2018 delivery crisis is plain by delivery week (19.1–20.3% from 2018-03-26 to 2018-04-16), close to the gameplan's 19.0%.
- Week 1 started on branch `week-1-core`. Tasks 1–3 done: scaffold and toy dataset, config and loader, metric queries, and the first real Olist load. 42 tests pass; none need an API key.
- First Olist load: row counts match the dataset's published counts (orders 99,441; items 112,650; payments 103,886; reviews 99,224; customers 99,441; products 32,951; sellers 3,095; category names 71). Declared primary keys are unique. Review ids are not (789 repeat), so that table has no key.
- What the data showed, which set the config:
  - Weekly orders: stray 2016 rows, then a ramp from 46 orders (week of 2017-01-02) to about 500 by February 2017. Last normal week 2018-08-13 (1,875); daily orders fall away from 2018-08-22. So `data_start` 2017-01-02 and `data_end` 2018-08-13.
  - 775 orders have no items (mostly unavailable or cancelled, which the orders metric excludes anyway). 81 orders have no payment numbered 1, so the view takes each order's lowest-numbered payment.
  - The biggest seller has 1.8% of items. A single seller is too small to plant a visible change in, and seller state is a roll-up of seller, so the seller dimension was dropped.
- Five dimensions, not the six to eight the design hoped for: customer state, seller state, product category, payment type, price band. Order status was left out because it is the status when the data was cut, not in the week. To raise at Gate 1.
- First look through the new code (orders / revenue / late rate / delivery days): Black Friday week 2,973 / R$472,613 / 3.2% / 11.6; strike week (2018-05-21) 946 / R$153,490 / 5.2% / 11.2, against 1,830 orders the week before; the week after the strike, late rate 12.8%. March 2018 weekly late rate is about 8%; the gameplan's 19.0% is checked properly in Task 11.
- Surprise: DuckDB's CSV reader rejects a file that mixes LF and CRLF line endings. Found when a test appended a row in Windows text mode.
- Design conversation: gameplan challenged and `DESIGN.md` written. Four changes that matter: scoring split into where and why; cases are seeded recipes; "moved" means outside a noise band; plain stage functions before LangGraph. Surprise: the statistics baseline would have tied the agent on most planted cases under a single accuracy number.
- Planning finished: gameplan, prior-art review, first ten decisions, site design (direction D), name (Sherlog).

- Task 11: hypotheses, the test loop and the verdict rules (D-035). The model proposes up to five causes, then asks for tools step by step; every refusal is a message it reads, and code re-checks each "supported" label. 15 tests with a scripted model, no API calls. One test was wrong, not the code: on the toy north drop, `channel = app` really carries 40% of the change.

- Task 12: the adjudicator, classify overrides and the draft (D-036). The adjudicator re-runs every cited tool and compares numbers; confidence is computed; low confidence abstains with two candidate owners. Found while testing: the scan flags echo segments (channel web and app move because north did), so the coverage rule needs the model to name every flagged segment, even to rule it out. 12 tests, all on a scripted model.

- Task 13: the LangGraph graph, the approval pause and delivery (D-037; D-003 amended). LangGraph 1.2.24, in-memory checkpointer. The graph's first nine nodes give the same record as `run_b1` (tested). `python -m agent.cli investigate` asks approve, edit or reject at the terminal; it refuses to start without `SHERLOG_ALLOW_API=1`. Noticed in passing: `agent.cli run` (B1+) opens the context without the dashboards folder, so reconcile is skipped there; the eval path passes it. Deferred.

- Task 14: B0 and the typed-number validity check (D-038). B0 is one call over a weekly table; code routes from its answer. `typed_validity` finds each number a row typed and checks it against what the row was shown, at the precision the text shows. 6 tests, no API calls.

- Task 15: the first full week-2 eval, real API (gpt-6-luna), before the final review's fixes and before any tuning. $0.57 spent; every planned run completed. Copied unchanged below (also in evals/results/week2_eval_first.md). The agent is worse than every baseline; see F-006 to F-008.

<details><summary>First week-2 eval report, unchanged</summary>

#### Week-2 eval (first run): olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 30 | 90 | 0.50 [0.33, 0.68] | 0.46 [0.30, 0.61] | 0.39 [0.22, 0.54] | 0.50 [0.33, 0.68] | 0.01 [0.00, 0.03] | 0.00 [0.00, 0.00] | 0.83 [0.74, 0.91] | 0.0005 | 6.1 | 12.1 | 0.0 | 0.0 |
| b1plus | 30 | 30 | 0.63 [0.47, 0.80] | 0.60 [0.43, 0.77] | 0.60 [0.43, 0.77] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.2 | 1.8 | 0.0 | 0.0 |
| agent | 30 | 90 | 0.22 [0.10, 0.37] | 0.22 [0.10, 0.37] | 0.22 [0.10, 0.37] | 0.18 [0.07, 0.32] | 0.00 [0.00, 0.00] | 0.46 [0.32, 0.60] | 1.00 [0.99, 1.00] | 0.0047 | 47.2 | 67.9 | 9.8 | 0.5 |
| ablation | 30 | 90 | 0.60 [0.44, 0.74] | 0.51 [0.34, 0.68] | 0.54 [0.38, 0.70] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.87 [0.79, 0.94] | 0.0011 | 10.4 | 34.5 | 9.9 | 0.5 |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | -0.41 [-0.57, -0.26] | yes |
| agent vs b1plus | where top 1 | -0.38 [-0.53, -0.22] | yes |
| agent vs b1plus | owner | -0.38 [-0.53, -0.22] | yes |
| agent vs b0 | cause type | -0.28 [-0.53, -0.01] | yes |
| agent vs b0 | where top 1 | -0.23 [-0.46, +0.00] | no: the interval includes 0 |
| agent vs b0 | owner | -0.17 [-0.40, +0.08] | no: the interval includes 0 |
| agent vs ablation | cause type | -0.38 [-0.51, -0.24] | yes |
| agent vs ablation | where top 1 | -0.29 [-0.42, -0.16] | yes |
| agent vs ablation | owner | -0.32 [-0.46, -0.18] | yes |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $0.57.
- Every planned run completed.

| case | template | label | b0 | b1plus | agent | ablation |
|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 1/3 | internal_business_change 2/3 |
| dev-005 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-006 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-007 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-008 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-009 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-010 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-011 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | no_real_change 0/3 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | abstain 0/3 | no_real_change 1/3 |
| dev-013 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 1/3 | internal_business_change 3/3 |
| dev-014 | two_causes | internal_business_change | internal_business_change 2/3 | no_real_change 0/1 | abstain 0/3 | internal_business_change 2/3 |
| dev-015 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | abstain 0/3 | internal_business_change 3/3 |
| dev-016 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | abstain 0/3 | pipeline_data_bug 3/3 |
| dev-017 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | abstain 1/3 | pipeline_data_bug 3/3 |
| dev-018 | unit_change | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-019 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 2/3 | pipeline_data_bug 3/3 |
| dev-020 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-021 | truncation | pipeline_data_bug | no_real_change 0/3 | pipeline_data_bug 1/1 | abstain 0/3 | pipeline_data_bug 3/3 |
| dev-022 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 2/3 | dashboard_logic_bug 2/3 |
| dev-023 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | no_real_change 0/3 | internal_business_change 1/3 |
| dev-024 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/3 | no_real_change 1/3 |
| dev-025 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | no_real_change 0/3 | no_real_change 0/3 |
| dev-026 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | abstain 0/3 | internal_business_change 1/3 |
| dev-027 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | abstain 1/3 | no_real_change 3/3 |
| dev-028 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| dev-029 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |
| dev-030 | nothing_happened | no_real_change | internal_business_change 1/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 |

</details>

- Task 15: the second full week-2 eval, on the code with the final review's fixes (D-040). $0.16 spent, mostly cache hits (so latency shows "n/a (cached)"; the first run measured 47 s median per agent investigation). Total week-2 API spend: $0.73. Agent cause type 0.29 [0.14, 0.44], up from 0.22, still behind B1+ 0.63 and the ablation 0.61. By kind of case: on the 15 business changes the agent got 0 of 45 runs (26 abstained, 19 "no real change"; F-006, F-007); on the 15 others it got 0.58. B0 answered "business change" on 84 of 90 runs. Report in evals/results/week2_eval.md.

## 2026-11-30 (week 3)

- Task 1: the event calendar (`context/olist/events.yaml`, real events with sources) and the calendar-aware band (D-044). The clean backtest failed the design's gate with the calendar on segment bands too. The owner chose the total's band only: two metric-periods gain one clean false-alarm week, and delivery days now catches the strike. The backtest had been calling the band directly; it now passes the calendar.
- Task 2: the calibrated contribution test (D-045). Calibrated on clean Olist data by the rule fixed in advance: orders 5.0, late rate 5.0, delivery days 4.5, revenue off (no k keeps 2017 within 10%). The values were committed before any case ran with the test.
- Task 3: the put-it-back test and its tool (D-046). On the toy north drop, restoring north explains the drop; restoring the web channel alone explains only part of it (web holds 60% of north's removed rows), so an echo is told apart from the cause by degree, not by a yes/no.
- Task 4: code decides supported (D-047). The loop now proposes, tests and rules out; a verify node runs each open hypothesis's tests and decides. Found on the way: a hypothesis naming both channels (the whole shop) "explains" any drop trivially, so the answer now prefers the full explanation covering the least of the total. D-047 was written after the code, against the project's own order; logged in the ledger.
- Task 5: precedence, the shared internal-or-external rule, and B1+'s calendar and contribution rules (D-048). B1+ now answers "external event" for a broad move in an event week, and "business change" on a contribution flag.
- Task 6: the cascade row (D-049), in evals/ because it uses B0's table and reply. B1+'s hard rules answer first, B0 nominates segments, code checks them, and a failed check escalates to the agent. Its text is code-written, so B0's typed numbers never reach a report.
- Task 7: the prompts match the code-decided loop: hypothesize asks for a start day and for every band- or contribution-flagged segment, and says code decides; the summary shows each segment's contribution and flag.
- Task 8: the mid-week checkpoint eval (30 dev cases, 3 runs, $0.60; `evals/results/week3_checkpoint.md`). Agent cause type 0.42 [0.28, 0.57], up from week 2's 0.29, but behind B1+ 0.67: -0.24 [-0.36, -0.14]. The whole gap was abstentions on cases B1+ answered (F-010, F-011). The cascade row: 0.64, escalating 47% of runs. The report's title still says "Week-2 eval" (the runner's heading; minor, deferred).
- Task 8b: the one fix day. D-050: code adds a hypothesis for every cause its own stages point to, a passing test outranks the model's rule-out, and one data bug in several tables is one cause. Re-run ($0.19, the model's replies cached, so only code changed; `evals/results/week3_checkpoint2.md`): agent cause type 0.72 [0.58, 0.86], B1+ 0.67, difference +0.06 [-0.02, +0.16]. Abstentions 29 of 90 -> 0. No run that was right before went wrong, in any row. **The checkpoint rule is met (agent >= B1+), so there is no role change, and phase 2 is next.**
- Read honestly: the agent now matches B1+ on cause type, and the gain came from code, not the model. On where and owner it is level with B1+ (-0.02, -0.03), not ahead. Both miss the same 8 business cases, whose changes stay inside the bands (F-007), and on dev-002 code finds the right cause type but the scan's echo segment, not the planted one. Two quiet-week runs answer "business change" against their own adjudication (F-012, fix proposed).

<details><summary>Week-3 checkpoint re-run report, unchanged</summary>

#### Week-3 checkpoint re-run: olist, dev cases, model gpt-6-luna

| row | cases | runs | cause | where top 1 | owner | why | false causes | abstained | validity | $ / investigation | latency median s | latency p95 s | steps | SQL | errors | escalated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b0 | 30 | 90 | 0.48 [0.31, 0.66] | 0.49 [0.33, 0.64] | 0.39 [0.22, 0.56] | 0.48 [0.31, 0.66] | 0.02 [0.00, 0.07] | 0.00 [0.00, 0.00] | 0.84 [0.75, 0.92] | 0.0005 | n/a (cached) | n/a (cached) | 0.0 | 0.0 | 0 | - |
| b1plus | 30 | 30 | 0.67 [0.50, 0.83] | 0.60 [0.43, 0.77] | 0.63 [0.47, 0.80] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0000 | 1.1 | 1.6 | 0.0 | 0.0 | 0 | - |
| agent | 30 | 90 | 0.72 [0.58, 0.86] | 0.58 [0.40, 0.74] | 0.60 [0.43, 0.77] | 0.59 [0.44, 0.74] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 1.00 [1.00, 1.00] | 0.0053 | n/a (cached) | n/a (cached) | 9.5 | 0.5 | 0 | - |
| ablation | 30 | 90 | 0.67 [0.52, 0.81] | 0.49 [0.32, 0.66] | 0.51 [0.36, 0.67] | n/a | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.97 [0.93, 0.99] | 0.0056 | n/a (cached) | n/a (cached) | 9.6 | 0.5 | 0 | - |
| cascade | 30 | 90 | 0.71 [0.56, 0.86] | 0.60 [0.42, 0.76] | 0.63 [0.47, 0.79] | 0.38 [0.22, 0.54] | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | n/a | 0.0025 | 1.2 | 1.8 | 4.2 | 0.0 | 0 | 47% |

**Paired comparisons** (per-case difference, 95% interval):

| comparison | score | difference | claim |
|---|---|---|---|
| agent vs b1plus | cause type | +0.06 [-0.02, +0.16] | no: the interval includes 0 |
| agent vs b1plus | where top 1 | -0.02 [-0.06, +0.00] | no: the interval includes 0 |
| agent vs b1plus | owner | -0.03 [-0.13, +0.06] | no: the interval includes 0 |
| agent vs b0 | cause type | +0.24 [-0.03, +0.51] | no: the interval includes 0 |
| agent vs b0 | where top 1 | +0.09 [-0.16, +0.33] | no: the interval includes 0 |
| agent vs b0 | owner | +0.21 [-0.04, +0.47] | no: the interval includes 0 |
| agent vs ablation | cause type | +0.06 [-0.01, +0.13] | no: the interval includes 0 |
| agent vs ablation | where top 1 | +0.09 [+0.02, +0.18] | yes |
| agent vs ablation | owner | +0.09 [+0.01, +0.19] | yes |

- Why is scored only for rows that state a confidence (the model rows); B1+ cannot name a cause.
- No row can tell an internal change from an external event yet (event calendar: week 3).
- A planted business change moved its week at least 10% against its own 4-week baseline; quiet weeks were under 10%. Neither was chosen by any row's band.
- Owners are teams from the simulated owners file.
- Model rows ran 3 times per case; each case's runs are averaged before the bootstrap over cases (2,000 resamples, seed 20261130). B1+ ran once.
- Confidence thresholds (4 spreads, half the change, the 30% rule) were set on these development cases; the held-out cases will show whether they hold.
- Validity: for the agent, the share of cited evidence whose re-run matched; for B0 and the ablation, the share of typed numbers matching something the row was shown.
- Total spent: $0.19. Cost per investigation counts cached replies at what they cost when first made; latency counts only runs with no cached reply.
- Every planned run completed.

| case | template | label | b0 | b1plus | agent | ablation | cascade |
|---|---|---|---|---|---|---|---|
| dev-001 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 1/3 | no_real_change 1/3 | no_real_change 1/3 |
| dev-002 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-003 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-004 | segment_drop | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-005 | segment_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 | no_real_change 0/3 |
| dev-006 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 | no_real_change 0/3 |
| dev-007 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 1/3 | no_real_change 1/3 | no_real_change 1/3 |
| dev-008 | two_dim_drop | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 1/3 | no_real_change 0/3 |
| dev-009 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 | no_real_change 0/3 |
| dev-010 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 | no_real_change 0/3 |
| dev-011 | mix_shift | internal_business_change | internal_business_change 3/3 | no_real_change 0/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-012 | mix_shift | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-013 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-014 | two_causes | internal_business_change | pipeline_data_bug 1/3 | no_real_change 0/1 | internal_business_change 2/3 | no_real_change 1/3 | no_real_change 1/3 |
| dev-015 | two_causes | internal_business_change | internal_business_change 3/3 | internal_business_change 1/1 | internal_business_change 3/3 | internal_business_change 3/3 | internal_business_change 3/3 |
| dev-016 | missing_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-017 | duplicate_load | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-018 | unit_change | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-019 | partial_day | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 | pipeline_data_bug 3/3 |
| dev-020 | timezone_shift | pipeline_data_bug | internal_business_change 0/3 | no_real_change 0/1 | no_real_change 0/3 | no_real_change 0/3 | no_real_change 0/3 |
| dev-021 | truncation | pipeline_data_bug | internal_business_change 0/3 | pipeline_data_bug 1/1 | pipeline_data_bug 3/3 | pipeline_data_bug 2/3 | pipeline_data_bug 3/3 |
| dev-022 | double_count_join | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 3/3 | dashboard_logic_bug 3/3 | dashboard_logic_bug 3/3 |
| dev-023 | wrong_date_column | dashboard_logic_bug | internal_business_change 0/3 | dashboard_logic_bug 1/1 | dashboard_logic_bug 3/3 | dashboard_logic_bug 3/3 | dashboard_logic_bug 3/3 |
| dev-024 | freight_excluded | definition_change | internal_business_change 0/3 | definition_change 1/1 | definition_change 3/3 | definition_change 3/3 | definition_change 3/3 |
| dev-025 | counting_rule_changed | definition_change | internal_business_change 0/3 | definition_change 1/1 | definition_change 3/3 | no_real_change 0/3 | definition_change 3/3 |
| dev-026 | currency_changed | definition_change | pipeline_data_bug 0/3 | definition_change 1/1 | definition_change 3/3 | definition_change 2/3 | definition_change 3/3 |
| dev-027 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 2/3 | no_real_change 2/3 | no_real_change 2/3 |
| dev-028 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 | no_real_change 3/3 |
| dev-029 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 3/3 | no_real_change 3/3 | no_real_change 3/3 |
| dev-030 | nothing_happened | no_real_change | internal_business_change 0/3 | no_real_change 1/1 | no_real_change 2/3 | no_real_change 2/3 | no_real_change 2/3 |

</details>
- After Task 8b, F-012: D-051 (the cause type is the adjudicated winner's) built test-first and measured: agent cause type 65 -> 60 of 90. It fixed F-012's 2 runs and broke 6 within-band business runs, where the model's classify pick was right and code's in-band "no real change" was wrong. Undone; logged as D-051 (tried and undone). F-012 stays open, and belongs with F-007.
- F-013 found while measuring it: DuckDB's parallel float sums differ in the last digits from run to run, so prompts changed and the cache missed (179 fresh calls on a re-run that should have made none). D-052 rounds the floats shown to the model to 6 significant digits (tool results and the draft's values). Check: two gpt-6-luna passes of the agent row on the 30 dev cases, same code; the second spent $0.00, made no fresh call, and every score matched. The checkpoint re-run's "only code changed" is corrected in F-013 (most replies were reused, not all; its result stands).
- The model comparison (the owner asked whether the small model is the problem; `evals/results/week3_model_compare.md`). Same code (d5529a2), same 30 dev cases, one run each, only the model differs. gpt-6-luna -> gpt-6.2-sol: cause type 19 -> 19 of 30 (2 won, 2 lost); where top 1 16 -> 19 (3 won, 0 lost); owner 15 -> 19 (4 won, 0 lost); why 14 -> 16. Against B1+, the agent moves from behind on owner (-0.13 [-0.27, -0.03], luna) to level (0.00 [-0.10, +0.10], sol). Sol writes three times the SQL (1.6 against 0.6 queries a run), never hits the step limit (0 of 30 against 7), and on dev-002 names credit card, the planted cause the scan never flagged, which luna missed (Gate 29). It costs 15 times as much: $0.077 against $0.005 an investigation ($2.32 for the run). It lost dev-011 and dev-012 (mix shifts), where its classify call chose "no real change" over a supported business cause. Read honestly: one run, 30 cases; 4 wins and 0 losses on owner is a direction, not proof (a sign test gives p = 0.125). The bigger model helps where the model matters, finding the segment; it does nothing for the cause type, which code now decides.
- The model comparison, three runs each (the owner asked for two more sol runs; luna got the same two so the runs pair). Same code (d5529a2), 30 dev cases, run indexes 0 to 2, 90 paired runs. gpt-6-luna -> gpt-6.2-sol: cause type 65 -> 58 of 90; where top 1 51 -> 57; owner 54 -> 57; why 53 -> 51. Counted by case (three-run means), no score separates them: cause type luna better on 6 cases and sol on 2 (sign test p = 0.29); where sol better on 3, luna on none (p = 0.25); owner 3 against 4 (p = 1.0). Sol finds the segment more often (dev-002's credit card, all three runs) and does not raise luna's false business alarm on dev-027 (luna: 2 of 3 runs). Luna gets more cause types right on the within-band business cases (dev-011, 3 of 3 against 0 of 3), where its classify call names the business change code's in-band check misses (F-007, F-012). Sol: $0.079 an investigation against $0.005 (15 times), $4.91 for its two new runs, 1.8 SQL queries a run against 0.6, 1 step-limit stop in 90 against 19, median 53 s against 26 s. The one-run look's owner gain (4 wins, 0 losses) did not hold. Read: the model is not what holds the agent back; both miss dev-005 to dev-010 and dev-020, the in-band and timezone cases. `evals/results/week3_model_compare.md` has both three-run reports.
- D-053, the step-limit escalation (the owner asked for "the best of both worlds"). `investigate` takes a second client; a run that stops at the step limit is dropped at the approval pause, before anyone sees it, and redone from the start on the bigger model, which never escalates again. New eval row `escalating` (`--escalate-model`), and `--escalate-model` on the agent CLI, off by default. Tests first (7 new, plus one for validity found after the first run: the new row's validity showed n/a); suite 509 passed. Result, gpt-6-luna escalating to gpt-6.2-sol, 30 dev cases, 3 runs (`evals/results/week3_escalation.md`): cause type 65, where 53, owner 57, why 54 of 90, against the plain agent's 65, 51, 54, 53; validity 1.00; $0.023 an investigation (sol alone $0.084, luna alone $0.005); 18 of 90 runs escalated. It matches the replay exactly and ties or beats both single models on every score, but on 30 cases none of the gains is significant (escalating vs agent: where +0.02 [0.00, +0.06], owner +0.03 [0.00, +0.08]); the held-out cases decide. Spent $0.03 and $0.18 on the two passes, both from F-014.
- F-014 found while checking it: a `run_sql` with no ORDER BY returned the same rows in a different order, so luna's prompt changed and its path changed (18 escalations, not the predicted 19, and a different run each pass). Logged, not fixed: the fix makes many cached sol replies stale. It must land before the CI replay (Task 14).
- F-014 fixed, in three steps, each found by running the same eval twice and diffing every saved run. D-054: the guard gives a query with no ORDER BY `ORDER BY ALL` (two passes after it: $0.01 each, still differing). D-054 amended: the guard also appends the output column numbers to the model's own ORDER BY, so tied rows come back in one order (dev-004, dev-017; the next two passes: the second $0.00, but dev-001 still took a different path from cached replies). D-052 amended: a value on the 6-digit rounding edge (the true 2143.925, sometimes summed as 2143.9249999999997) is rounded to 12 digits first, in tool results and in the B1+ summary's formats. Final check, two passes of b1plus, agent and escalating (30 dev cases, 3 runs): the first spent $0.68 (the prompts that changed), the second $0.00, every score matched, and no saved run differed in any tool call or result. Tests: 518 passed (new: order and ties in the guard, guarding twice changes nothing, rounding edges). One gap left: a `SELECT *` with its own ORDER BY can still return ties in any order.
- The escalation result after the fixes (`evals/results/week3_escalation.md`): escalating cause 65, where 53, owner 57, why 55 of 90 (plain agent: 65, 51, 54, 53); 21 of 90 runs escalated; $0.025 an investigation. Escalating vs agent: where +0.02 [0.00, +0.06], owner +0.03 [0.00, +0.08]; vs B1+, nothing separates. Same reading as before: it ties or beats both single models on dev, not significantly; the held-out cases decide.
- Phase 2 started. Task 9, the corpus (D-055): `corpus/olist/` with 10 table notes, 6 calendar events (real, from events.yaml) and 9 simulated incidents, each saying so in its first line; `agent/corpus.py` loads them (refusing a missing field or broken YAML, by file name) and generates one definition per metric version from the dataset config, so a case world's planted version 2 gets its own document with the right dates. 29 documents with the 4 definitions. Tests: 10 new, suite 528 passed. Incidents were written without looking at the dev cases' weeks.
- Task 10, keyword retrieval (D-056): an SQLite FTS5 index per world (`docs.sqlite`, built with the context from the corpus and that world's own definitions), `search()` that hides documents from after the alert week and flags stale ones after current ones, quoted-word OR queries, and the `search_docs` tool, fenced in `<data>` like every tool result. `materialise` now copies a case's patched config before building its context, so a planted definition version is indexed; the setup digest covers the corpus. Tests: 13 new (search, stale ranking, hidden future documents, FTS syntax escaped, empty queries refused, an injected `</data>` stays fenced, the tool on the toy world), suite 546 passed. Next eval: every prompt's tool list changed, so cached replies are stale once.
- D-057, the share-shift test (the owner chose "share test, then claims" to fix detection). A segment's part of the total against its own past share moves; only the 3 biggest share moves are judged; k from the clean-week backtest (orders 4.5, revenue 8.0, late rate 3.5, delivery days 3.5). Tests: 10 new, suite 556 passed. Eval (30 dev cases, b1plus and agent, $0.54; `evals/results/week3_share_test.md`): B1+ cause type 20 -> 24 of 30, no quiet-week false alarm; agent 65 -> 66 of 90. The agent is now significantly behind B1+ on cause type (-0.07 [-0.12, -0.02]) and where (-0.06). Two reasons, found run by run: search_docs doubles the step-limit stops (21 -> 41, F-015), and the agent's in-band wins were the model's untested claims, which the share test now hands to B1+ too (F-007 after). Next: the claim test, and F-015.
- D-058 measured (R1 of the re-plan, D-059): a served search uses no step. Step-limit stops 41 -> 26 of 90; agent cause type 66 -> 71 of 90, level with B1+ (-0.01 [-0.09, +0.04]); owner 0.73, why 0.68; $0.42 (`evals/results/week3_step_budget.md`). The eval was restarted half-way with 6 workers (D-060): its first 21 runs came from the cache, the rest ran in parallel in 17 minutes.
- D-060: evals run investigations in parallel (`--workers`), with a lock on the shared budget and the score log rewritten in plan order; tested against a serial run of the same fake eval. D-061: 42 more dev cases (72), the old 30 unchanged. D-062: business entries reach the change-log stage; B1+ links an entry to the segments it names (codes, codes as words, state names). D-063: traced business templates, red-herring traces, 60 harmless business entries in the background log (the 80 technical entries kept as committed: regenerating them from the seed would have changed 17, because the config has grown since week 1), and the phrase bank in `evals/datasets/olist_phrases.yaml` (a hygiene test caught it in code). D-064: the claim test. Suite 655 passed.
- 2026-12-01, the week-3 final eval (115 dev cases; B0, B1+, Adtributor, agent; B2 dropped tonight, the owner's call). First run ($2.15): agent cause type 0.75 against B1+ 0.82, -0.07 [-0.12, -0.02]; traced 0.54 against 0.67; D-064's pass rule failed. Error analysis on the lost cases: the timing rule threw away correctly read traces (F-019). D-070, test-first (2 tests; suite 698 passed; smoke gate passed without re-recording). Re-run ($0.06, loop replies cached): agent 0.81, level with B1+ on cause type (-0.01 [-0.05, +0.03]) and where, ahead on owner (+0.06 [+0.01, +0.13]); +0.57 over Adtributor; traced 0.70 against 0.67; D-064 passes. D-059's +0.15 is not met on dev. `evals/results/week3_final_eval.md`.
- 2026-12-01, week 4 push, A (D-071, the lead test). Tasks 1-4 test-first: `restored_change` on every scanned segment, `closes_half`, `lead_k` from a per-segment-week backtest (2.0 for every metric, the grid's floor; `evals/results/lead_backtest_olist.md`), `flag_lead` in verify, the `b1plus_lead` row; suite 722 passed. First eval ($0.05; `evals/results/week4_push_a_first.md`): cause type 0.87, +0.06 over B1+, but the pass rule's false-alarm part failed by one run (dev-106, a red-herring lead passing on its share move). The one fix: `lead_stat` leaves out the share move (test-first, 2 tests). Re-run (`evals/results/week4_push_a.md`): agent cause type 0.88 against B1+ 0.82, +0.06 [+0.01, +0.12]; owner +0.13; traced 0.96; 8 cases gained, none lost; quiet and red-herring wrong runs 4.0, B1+'s 3 plus 1: D-071 passes (F-020). But `b1plus_lead` is also 0.88 (agent vs it -0.00 [-0.04, +0.04], owner +0.08 [+0.01, +0.15]): on dev the gain is mostly the bar, not the reading. D-071's revisit trigger fired; the owner decides whether B1+ gets the bar. Next: C (D-072).
- 2026-12-01, week 4 push, C (D-072, a flag must account for the move). Built test-first (5 tests; suite 727; smoke gate passed). Eval ($0.66; `evals/results/week4_push_c_tried.md`): B1+'s quiet false alarms 3 -> 0, but five business cases lost in both rows (mix shifts flagged by the share test; dev-004's put-back overshoots) and the agent's false alarms fell only 4.0 -> 2.67, because its answer did not follow code's supported "no real change" (F-021). The pass rule failed; no single fix could pass it, so C was reverted, as the stop rule says. **The push's final dev result is A alone (`evals/results/week4_push_a.md`):** agent cause type 0.88 against B1+ 0.82, +0.06 [+0.01, +0.12]; owner 0.85 against 0.72, +0.13 [+0.06, +0.21]; where +0.05 [-0.01, +0.11], not claimable; against `b1plus_lead` cause -0.00 [-0.04, +0.04], owner +0.08 [+0.01, +0.15]; against Adtributor +0.63. Found and tuned on dev, so optimistic; D-059's +0.15 is judged on held-out.
- 2026-12-01, week 4 push, the final review. No critical findings. Three important ones: I1, timing now comes from code and is checked against the entry's own date; I2, the lead leaves already-flagged segments and the model's rule-out notes alone; I3, the per-week calibration caveat, recorded in D-071 with no code change. I1 and I2 were fixed test-first (6 tests; suite 728; smoke gate passed). Re-run ($0.05; `evals/results/week4_push_final.md`): identical to `week4_push_a.md` on every score and every case. The dev result above stands.
- 2026-12-01, week 4, the freeze (D-073). The owner kept B1+ as it is. `week-4` was merged into main and tagged `freeze-week4` (730 tests, smoke gate passed). Before the tag: stale D-071/D-072 wording fixed (no behaviour change), and the held-out command built test-first. After the tag, eval harness only: a deny rule in `.claude/settings.json` seals `evals/cases/heldout/` (checked on a canary: Read, Grep and `ls` all refused). Generation stopped three times before any case was written (F-022): dev already uses nearly every eligible week, then all of mix shift's few working weeks, then a `mix_shift_traced` draw ran out of its 40 tries. The fixes: avoid only exact copies of dev cases (`case_key`: template, metric, week, planted change), and a redraw budget of 100. The fourth run wrote 40 held-out cases; the command printed only the count. Suite 732; smoke gate passed. Next: the one held-out run, after the owner confirms it.
- 2026-12-02, week 4, the one held-out run (D-073, D-074, F-023). The eval command gained `--split heldout` (test-first). The run: B0, B1+, `b1plus_lead`, Adtributor, agent; 40 cases, 3 runs; $0.90; every planned run completed (`evals/results/heldout_olist.md`). An outside review arrived while it ran (`REVIEW-2026-12-01.md`); on the owner's "decision first", D-074 fixed the error-kind and triage columns, and their code was committed before the report was opened. **Result: the target is missed.** Agent 0.86 on cause type, B1+ 0.85, `b1plus_lead` 0.88; agent against B1+ +0.01 [-0.05, +0.07], where -0.04, owner +0.07 [-0.02, +0.18]; against B0 +0.33 and +0.44 on owner; against Adtributor +0.63. Validity 1.00; $0.007 an investigation; first real latency: median 120 s, p95 176 s with 10 workers. The re-score for the new columns cost $0.00 and matched the first report on every shared number (`heldout_olist_columns.md`): triage 0.97 (B1+) and 0.96 (agent); both false-alarm on the same 2 of 6 quiet cases. `docs/EVAL_REPORT.md` written, dev and held-out side by side. Suite 744. From here every agent change is v2.
- 2026-12-02, week 4, the cascade on held-out (D-075; an add-on run, not blind). Written down before the run, with its comparisons fixed; the cascade row paired with the agent and B1+ in the report (test-first). $0.00: every reply replayed, and the B1+ and agent rows match the first report. Cascade: cause type 0.88, where 0.71, owner 0.82, $0.0031 an investigation, 38% escalated. Level with the agent on cause type, owner and triage at 44% of its cost, and ahead on where (+0.07 [+0.02, +0.15]): on untraced business changes it keeps code's ranking (0.60) where the agent's choice scores 0.37. Not claimably ahead of B1+. Worse on why (0.56 against 0.75), 0.03 false causes, and its stated confidence is inverted (high 0.64, medium 0.95). `docs/EVAL_REPORT.md` has the section.
- 2026-12-02, week 4, the transfer set, tasks 1-6 (D-076; design and plan under `docs/superpowers/`). The owner chose approach B, let the assistant download and convert the raw file, and allowed a crash-only shake-out.
  - **Data in:** `Online Retail.xlsx` (UCI dataset 352, 23.7 MB) downloaded into the git-ignored `data/raw/online_retail/`. `scripts/online_retail_to_csv.py` (5 tests) writes the CSV: 541,909 rows, the published count; Excel day numbers become timestamps; `line_id` (the row's position) is added because the file has no unique key. Line ids are unique and dates never go backwards. The unchanged loader read it.
  - **Looked at on 2026-12-02 (clean data only):** 25,900 invoices from 2010-12-01 to 2011-12-09; about 300 sale invoices a week, 500-690 from October; no rows from 24 December to 3 January and none on Saturdays; 3,836 cancellation invoices; the UK has 84.6% of sales value and 90.3% of invoices. Usable weeks: 2011-01-03 to 2011-11-28, 28 of which can hold a case.
  - **Config:** two views (one row per invoice, one per sale line), four dimensions (market, customer type, basket value, basket size), three metrics (invoices, revenue, cancellation rate), three dashboard queries that equal the official metrics on every week, an owners file, five UK public holidays, a phrase bank, 140 background change-log entries and 11 corpus notes. Everything simulated says so.
  - **One config slip, found before it mattered:** the views named the invoice key `invoice`; planted cases delete from the raw table by the key they read from the view, so both views now keep the table's own name, `InvoiceNo`.
  - **Harness (eval side only):** two new splits, `shakeout` (open) and `transfer` (sealed, with its own deny rule, checked on a canary); `eval --crash-only` prints run and error counts and no score.
  - **No agent code changed.** `git diff freeze-week4 -- agent` is empty; no code names the new dataset (the hygiene test now bans both).
  - **Calibration, copied as printed** (`evals/results/*_backtest_online_retail.md`): contribution 5.0 / off / 7.0, share 4.5 / 4.5 / 3.5, claim 4.0 / off / off, lead 2.0 / 3.0 / 2.0 (invoices / revenue / cancellation rate). The claim test is off for revenue and the cancellation rate by D-064's stop rule (4.5 is not under the share bar), as it is for Olist's late rate. Revenue's contribution test is off, as on Olist.
  - **A finding from clean weeks, before any case:** with the segment scan on, B1+ flags 20% to 31% of the 28 clean weeks (the band and checks alone: 7% to 20%). On Olist the same rule was held near 10%. The segment band's width (4 spreads) is a constant in agent code, set on Olist; it is not changed. Expect false alarms on quiet transfer weeks.
  - Bank-holiday weeks fail the completeness check on untouched data, as the design predicted; they are excluded from planting.
  - Suite 802; smoke gate passed.
- 2026-12-02, week 4, the transfer set, task 7: the crash-only shake-out (D-076). All 12 templates drew a throwaway case on the first try (seed 20261203), the two mix shifts at the original 0.5-point tolerance, so no template is dropped and no tolerance changed. Rule rows (B1+, `b1plus_lead`, Adtributor): 36 runs, 0 errors. Model rows (B0, agent, cascade), one run each: 36 runs, 0 errors; 182 fresh calls, $0.10. Only run and error counts were read; no answer or score. **The new data forced no agent code change:** `git diff freeze-week4 -- agent` is empty.
