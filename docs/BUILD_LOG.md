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
  - **Calibration, copied as printed except where D-064's stop rule switches a test off** (`evals/results/*_backtest_online_retail.md`): contribution 5.0 / off / 7.0, share 4.5 / 4.5 / 3.5, claim 4.0 / off / off, lead 2.0 / 3.0 / 2.0 (invoices / revenue / cancellation rate). The claim test is off for revenue and the cancellation rate by D-064's stop rule (4.5 is not under the share bar), as it is for Olist's late rate. Revenue's contribution test is off, as on Olist.
  - **A finding from clean weeks, before any case:** with the segment scan on, B1+ flags 20% to 31% of the 28 clean weeks (the band and checks alone: 7% to 20%). (Corrected after the final review: an earlier line said Olist's rate was held near 10%. It was not: the same scan flagged 3% to 42% of Olist's clean weeks, median 12.5%, `evals/results/backtest_olist.md`.) The segment band's width (4 spreads) is a constant in agent code, set on Olist; it is not changed. Expect false alarms on quiet transfer weeks.
  - Bank-holiday weeks fail the completeness check on untouched data, as the design predicted; they are excluded from planting.
  - Suite 802; smoke gate passed.
- 2026-12-02, week 4, the transfer set, task 7: the crash-only shake-out (D-076). All 12 templates drew a throwaway case on the first try (seed 20261203), the two mix shifts at the original 0.5-point tolerance, so no template is dropped and no tolerance changed. Rule rows (B1+, `b1plus_lead`, Adtributor): 36 runs, 0 errors. Model rows (B0, agent, cascade), one run each: 36 runs, 0 errors; 182 fresh calls, $0.10. Only run and error counts were read; no answer or score. **The new data forced no agent code change:** `git diff freeze-week4 -- agent` is empty.
- 2026-12-02, week 4, the transfer set, tasks 8-9 (D-076, F-024). 15 sealed cases (seed 20261202) generated once; the command printed only the count. The one run: B0, B1+, `b1plus_lead`, Adtributor, agent, cascade; 3 runs for model rows; $0.40; every planned run completed; the report committed unopened before it was read. **Result:** cause type agent 0.67, `b1plus_lead` 0.67, cascade 0.67, B1+ 0.60, B0 0.47, Adtributor 0.33. The agent, the cascade and `b1plus_lead` gave the same answer on every case. Triage 0.93 for every scanning row. Validity 1.00. Agent latency median 69 s. Against Olist held-out every statistics-based row lost about 0.2 on cause type. Failures: both quiet weeks flagged (the clean-week calibration had predicted 20-31% flag rates); one business change in a 93% segment read as a lost load; two changes inside the noisy band; the injection case untested because its change went undetected. **No agent code changed** (`git diff freeze-week4 -- agent` is empty), so no Olist re-run was needed. `docs/EVAL_REPORT.md` has the transfer section.
- 2026-12-02, week 4, the MCP server (D-077). The owner approved the `mcp` dependency (2.3.0) and approach A, draft only. `mcp_server/`: three tools (`list_metrics`, `investigate_alert`, `get_report`) over stdio; the investigation runs the same graph to its approval pause and never resumes it, so nothing is delivered; drafts are saved under `<data>/runs/mcp/`. The CLI's input check is now the public `check_request` (no behaviour change; CLI tests unchanged). Tests: 20 on the core, 5 through the SDK's in-memory client, 2 for `check_request`, and hygiene checks that the agent never imports the server and the server never resumes the graph (each check proved on a canary). Launched for real over stdio with no model call: both datasets listed, a Wednesday and a path-like report id refused, the API switch off refuses before spending. No paid investigation was run through it.
- 2026-12-02, week 4, the MCP server's final review (D-077). A fresh reviewer: no critical finding; the no-approval property holds by construction. Fixed test-first (each test watched failing without the fix): the process cap now refuses once its total turned a call away (it had almost never fired, because spending stops short of the cap); a data error is one plain sentence and leaves no stub; the reply's note no longer claims re-runs when nothing was cited and names a budget-reached draft; with no dataset found, the server says where it looked. The README passes `SHERLOG_DATA_DIR` and `UV_PROJECT_ENVIRONMENT` to the host. Deferred minors are listed in D-077.
- 2026-12-02, week 5, the website, task 1: the scaffold (D-078). Next.js 16.4.6 as a static export (`output: "export"`; the starter's Cache Components setting removed, since export does not support it). shadcn/ui (base-nova) with button and table; Motion 14; anime.js pinned to v4 (npm offered v5; the plan's animation code is written against v4). shadcn's init overwrote two direction-D colours that share its names (`--muted`, `--accent`) and switched the page to its light theme; the palette now uses shadcn's token names set to direction D's values, so its components and the pages share one palette (amber `#ffb020` is `primary`). The dev server kept serving the pre-fix CSS until restarted (its file watcher missed the rewrite). CI has a `site` job: `npm ci`, lint, build. `npm run build` writes `site/out/index.html`.
- 2026-12-02, week 5, the website, task 2: the exporter (D-078). `scripts/export_site_data.py` writes `site/data/{replay,scoreboard,failures}.json` from run 1 of `real-002` (`runs/eval/olist/real-002_agent_r0.json`, the frozen week-4 agent's dev run, and its trace), the four held-out and transfer reports, `docs/FAILURES.md` and `context/olist/events.yaml`; the weekly series is `agent.metrics.weekly_series` over the Olist database, opened read-only. Checked by eye against the run file: −47.3%, 14 of 14 checks passed, 14 tool calls, 12 loop steps, commercial-analytics; all 3 runs gave external event with high confidence. The scoreboard matches the README row for row. Every log line and suspect reason is written by code from recorded fields; the model's rule-out note is never copied (a test checks it). One slip caught on the real file: F-021 and F-023 name fields with qualifiers ("Fix tried", "Before / after (source)"), which the first parser dropped; they are now read, and the name as written is kept as the field's label. 7 tests.
- 2026-12-02, week 5, the website, tasks 3-4. A test fails if a page or component shows a typed digit (JSX text, and aria-label, title, alt, placeholder); proved on a canary typed into the live page. The replay page, static: the giant change, the weekly graph with one marker (the alert week and the strike's start are the same Monday), the log written by code from the run's trace, the suspects (code's two checks, then the agent's hypotheses: ruled out, left open, supported last in amber), the verdict and routing with an approve button that only reveals the saved message, marked simulated, and a score strip. The exporter gained validity per row and the dataset credits, read from `LICENSE-DATA.md`, because the licence names hold digits ("CC BY-NC-SA 4.0") and so cannot be typed into the footer. Checked at 1440 px in the browser pane; `next build` passes with types and lint.
- 2026-12-02, week 5, the website, task 5 and the owner's width note. The four animations, each for explanation on a page seen once: the number counts to −47.3% (Motion, 900 ms, ease-out `cubic-bezier(0.23, 1, 0.32, 1)`); the graph's line draws itself when it comes into view and the alert point pulses once (anime.js `createDrawable`, 1400 ms then 700 ms, same curve); the log appears line by line (Motion, 250 ms each, 40 ms apart); a strike grows through each wrong theory as it scrolls up and the strike title turns amber last (anime.js `onScroll`, synced to scroll, linear). The page is built in its final state; start states are CSS rules that apply only when JavaScript runs and motion is allowed, so reduced motion, `?reduced` and no JavaScript show the final page (checked: every element final, only the pulse ring off). The owner said the page was too narrow on a large monitor: content is now up to 1920 px with margins that grow with the window, the hero is two columns on wide screens with a larger number, and the graph takes more of its row. Two dev-only traps cost time: React's development mode runs effects twice (the log's second run found no marked lines; it now selects every line), and the browser pane kept a cached copy of the dev script under an unchanged file name, so later edits never reached the page. Checking against the production build served from `site/out` (`.claude/launch.json`, `site-static`, Python's built-in server) settled it. Motion's `inView` was replaced by a ten-line IntersectionObserver helper while chasing this; it is kept because it is simpler.
- 2026-12-02, week 5, the website, task 6: the scoreboard, failures and architecture pages. Scoreboard: the missed target first ("Target missed": +0.01 [−0.05, +0.07] against the +0.15 bar, D-059), then the six-row held-out table with intervals (the cascade marked "add-on, not blind"), the paired differences (only intervals that leave out zero are marked real), the error kinds, and the second dataset beside Olist. Failures: all 24 entries as cards, newest first, fields as written, F-001's update attached, qualified field names kept ("Fix tried"). Architecture: the README's three stages (the model's stage in amber), the guardrails, the MCP tools. The no-digits test caught "95% interval" typed into two intros; reworded. Pages are now written as `<route>/index.html` (`trailingSlash`) so any static host serves them.
- 2026-12-02, week 5, the website, task 7: the review. In the browser at 375 and 1440 px on every page, with every element visible (`?reduced`): no horizontal overflow, except the failures page, where long result-file paths widened the page to 407 px on a phone (fixed: card text may wrap anywhere); every text colour at least 5.33:1 on its actual background. Impeccable's finish reviewer worked from full-page captures. The first mobile captures were invalid: headless Chrome will not make a window narrower than about 500 px, then crops the image. They were retaken through the DevTools protocol at a true 375 (a small Node script, no new dependency). Fixed from its list: graph labels unreadable on a phone (about 5.6 px), a larger suspects list on wide screens, the hero's summary cut to one data sentence with the product line under it, mono kept to labels, the log and data, the empty fifth cell in the score strip on a phone, scoreboard tables with a pinned method column and a "scroll sideways" cue on phones, tabular digits in tables, amber text selection. Not applied: removing the small labels above section headings (the owner approved that look; it is theirs to change). `review-animations` is user-invoked only, so it is left for the owner.
- 2026-12-02, week 5, the website, task 8: the final review and its fixes. A fresh reviewer read the whole branch: no critical finding, eight important ones, all fixed in one pass, test-first where code changed. (1) The failure log dropped seven bullets, among them F-013's correction of an earlier claim and F-024's analysis by cause; updates named "F-NNN after" now attach to every entry they name, other bullets are kept as labelled extras, and a test checks every bullet of the real `FAILURES.md` lands somewhere; paragraphs and lists now render in their written order. (2) A malformed input now stops the export with one line naming the file (a bad run file, a report missing its table: tested), and a test checks `site/data` has every key the pages read. (3) The no-digits test had nine bypasses (`&apos;` and English keywords made a span look like code; string-literal children; label and intro props; labels in objects and tuples rendered later); the old scanner missed all nine, the new one catches each and flags nothing on the real pages. (4) If the page's scripts never start, the boot script shows the final page after 3 s (checked on a copy with the scripts stripped: 35 hidden elements, then 34 visible, the 35th the pulse ring that is meant to be invisible). (5) "No real change" is code's hypothesis (c1, from `agent/verify.py`), now shown as code's, with each hypothesis's id. (6) Each put-back reason states code's own verdict: the strike's reads "segments that hold 97% of orders … explains part, and the rest fell −54.7% too", not a confirmation. (7) The adjudicator re-runs only the queries the supported cause cites; the log, verdict, architecture page and README now say so. (8) The architecture page and README said only stage 2 uses the model; the model also proposes the cause type (code checks it) and writes the report's words. The scoreboard's transfer claim is now "every method that stands on Sherlog's statistics" (Adtributor rose). Also: the hero says the replayed case is a development case, the log says the run file lives in the data folder, unused `lucide-react` removed, and shadcn's dependencies recorded in D-078.
- 2026-12-02, after week 5, the airline replay brief, Step 0 (D-079). The owner pasted `docs/REPLAY-BRIEF-2026-12-02.md`; Claude replied with a plan, objections and questions, and the owner took every recommendation (D-079). Step 0, no agent code: `scripts/airline_event_check.py` downloads December 2022 and January 2023 of the BTS on-time table (1,095,932 flights, 17 carriers; raw files in the data folder, not committed) and writes `evals/results/events_airline.md`. Both effects the replay needs are visible at daily grain, and Southwest's cancellations (16,928, 21 Dec to 2 Jan) reproduce the DOT's 16,900. Columns were confirmed from the table's own field list. The data's reuse terms are recorded in `LICENSE-DATA.md` as checked: a federal government work, no explicit BTS licence found.
- 2026-12-02, week 5, the website: four stories (D-081). The owner noticed the site replays one run while the gameplan's demo tells three stories; D-078 had narrowed it without saying so plainly. They asked for high-confidence stories only, so March 2018 (the agent abstains in all three runs) is left out. The strike is joined by a promotion that ended (`dev-076`), a unit jump (`dev-018`) and a currency switch (`dev-026`), with a switcher. The exporter re-scores every development run: 66 of 115 cases were fully right (cause, place, owner) with high confidence in all three runs, and the page says the stories come from those. Three wrong or misleading texts were found on the real data and fixed test-first: "unknown" causes showed the eval's own description, a 0.2% share printed as 0%, and "no real change" said the total left its band when it had not. Checked at 375 and 1440 px, no overflow.
- 2026-12-02, daily grain, task 9: the real-model check (D-080). The owner approved it with a hard cap of $0.50; it spent $0.06 (129 recorded replies, `gpt-6-luna`). The ten daily toy cases (`evals/daily_toy.py`) ran through the full agent: cause type 10 of 10, owner 10 of 10 read by hand, evidence validity 1.0 on every run, false causes 1 of 10. All ten reports were read. Right: each names a segment or object that was planted, says "day" and "weekday" and never "week" for the period (the one "whole-week" phrase is the time-of-day check saying it does not apply), and every figure is code's. Wrong or weak: the dashboard case names the wrong cause (F-025); three reports fell back to code's own sentence because the model's two drafts used a placeholder for text or for a value that was not listed, an existing rule of the draft step and not a daily one; the one-segment runs name the web as well as the north in their text, because two thirds of the planted rows were web sales, while the answer's segment is the north. Correction: the first labels called every planted cause "unknown", which counted four false causes; three were data bugs whose planted cause the model named correctly. The labels now say what was planted and the baseline was recomputed by replay ($0).
- 2026-12-02, daily grain, tasks 7, 8 and 10 (D-080). Task 7: the backtest walks every day, `choose_bands` picks the two band widths within the dataset's budget, `evals backtest --bands` prints every rate. Task 8: ten daily toy cases end to end, by the rules alone and by the agent with a scripted model that blames the wrong segment; no agent code had to change (the mix-shift case itself was the defect: 20 sales a day are too few to tell mix from noise). A fresh whole-branch review: no critical finding, two important ones, both fixed test-first: the band chooser suggested half an answer when no pair fits (it now fails closed), and five weekly phrases were pinned by no unit test (they are now, from the code at `46c8228`). Nine minors deferred, listed in `docs/summaries/daily-grain-rulings.md`. Acceptance: `same_scores` on the before and after reports says "same scores" (690 runs: B1+ 115, `b1plus_lead` 115, Adtributor 115, agent 345; 0 errors, 0 missing replies, $0.00), and the after report also matches `week4_push_final.md`. Suite 974. One slip: a command run without `UV_PROJECT_ENVIRONMENT` installed 18 packages into the git-ignored `.venv`; no tracked file changed.

## 2026-12-02 to 2026-12-03 (the live airline replay, D-082, D-083)

- Built the `replay/` package (land a day, the real load log, daily check, incidents, rule A, "what changed", the loop and command) and the generic agent changes it needs (dated documents and calendar entries, landing tables, per-segment owners, daily timing for rises). Downloaded 13 months of BTS on-time data (7,267,962 flights; raw and archive files never committed).
- Calibration on January to November 2022 found no band and scan setting within the 10% budget: the scan flagged one-airline bad days on 21-36% of quiet cancellation days (F-026). The owner chose to fix the scan: D-083 adds `scan_min_push` (a segment must move the total by a normal day's spread). Chosen: band_k 4, scan_band_k 6, scan_min_push 1 (quiet days flagged: flights 9.9%, cancellations 7.2%, late 1.4%). Olist re-run from saved replies: same scores.
- The owner asked for a data issue as well as the storm: one planted double load on 13 December, marked simulated. Expected answers written into D-082 before any full run.
- Dry run (`r001`, $0): 41 days, statistics alone 15 right, 6 wrong, 4 not scored, 1 false alarm. Paid run (`r002`, owner's go-ahead): 17 paid investigations, $0.1177, 1,179 s; 13 right, 8 wrong, 4 not scored, 1 false alarm. Code found the data bug, the storm and Southwest alone; the model abstained on Southwest's first day (F-027). Write-up: `docs/REPLAY_REPORT.md`.
- The owner approved a mock-up of the airline page (`docs/mockups/airline-replay-page.html`); the page itself is next.
- Built the page (D-084, Gate 56): `/airline`, from `site/data/airline.json` written by `scripts/export_airline_data.py --run r002 --statistics-run r001`. A design review (impeccable finish reviewer, code only) asked for a readable phone chart, an honest lede on 27 December, the mock-up's card and strip styling and a sticky score table; all done. The export was written before its test, a slip from test-first.
- 2026-12-03: merged and pushed; the owner deployed the site on Vercel, live at <https://sherlog-xi.vercel.app/> (the airline page at `/airline`). The README and `site/README.md` now link it.

## 2026-12-03 (the site in plain words, D-085)

- Two outside reviews (an interviewer's read, and what to take from Mixpanel's root cause analysis) said the site was written for insiders. Quick fixes on branch `site-polish`: a line saying what Sherlog is, plain method names, the airline page opening on 13 December, three lessons above the failure log, a link preview, README screenshots and `docs/WALKTHROUGH.md` (Gate 57). The bigger work the reviews point to (fix F-027, a new sealed v2 test) is not started.

## 2026-12-03 (the v2 test, D-086)

- F-027 diagnosed and fixed (daily grain only: an unannounced start comes from the data). Re-check: weekly dev scores identical, daily smoke unchanged, airline replay `r003` 13 right as before. Kept by the keep-or-drop rule. 27 December now names Southwest but routes to the general airline desk: a second, separate bug, logged as F-028 and left for after v2. Agent frozen at tag `v2-freeze`.
- v2 shake-out (11 open cases, rules only, $0): every label matches its note, read by hand. Validity rule: the rules named the note's segment in 3 of 8 "which segment" cases (redesign only above 6), so the family stands. Finding: on 4 of those 8 the rules said "no real change" at all, because the total moved at least 10% but stayed inside the rules' band. A win there would be a win on noticing the change, not on reading the note.
- v2 sealed (40 cases, generated once, committed unopened) after two reported scores were added to D-086 at the owner's go-ahead: *earned* (a right top segment with its own passing put-it-back test) and the noticed/missed split. The one run cost $0.83; it stopped at 75 of 400 runs when a session ended and was resumed from the cache. Result: target met as written (owner +0.20 [+0.08, +0.34]), guard held (misled 0.33 against 0.36); but F-029 found that 14 right owners came from reports whose top segment named another team, and counted that way the lead is +0.08 [-0.04, +0.23]. A single prompt ties the agent on owner but proves nothing. Published both ways. The final review (a fresh reviewer) then found two claims overstated: counted by the top segment, the lead where the rules noticed the change is +0.03, so "it comes from reading the note" did not hold; and the guard held only because `misled` counts a missed drop as misled (counting only a named wrong cause: agent 0.21, B1+ 0.14). Both rewritten, with the numbers from `scripts/v2_extra.py`.

## 2026-12-03 (one lead cause, D-087: tried, reverted)

- F-029 and F-028 fixed test-first on branch `f029-routing` (commit `7791643`): `verdicts.ranked_causes` picks one lead for the report and its owner, a cited business entry breaks ties among full explanations, and routing uses a segment's own team. Suite green (1184).
- Dev re-check under the rule written into D-087 before it ran: the free replay showed about 11% of runs needed a new draft call, so the paid run went ahead ($0.02 of new calls). 12 runs wrong to right, 5 right to wrong; "mix shift, traced" lost 3 runs, so the rule says drop. Every loss was a run where the old owner was right only because it came from another hypothesis than the report's top segment. The owner chose to follow the rule: code reverted, logged as tried, and a rule counting owner by the top segment written for the next sealed set. Airline and v2 re-runs not done.

## 2026-12-03 (the free-SQL baseline, D-088)

- Gameplan step 2. Design approved by the owner (same reading material as Sherlog, a separate
  row beside the single prompt); a builder check led to four calls written into the design.
  D-088 written before any code, with the reading of each result.
- Built test-first: `evals/free_sql.py` (the loop), the row in the runner and CLI (`--cases`
  for a fixed slice), `scripts/free_sql_v2.py` (the report, which applies D-088's reading in
  code; committed before the result).
- Build slice (20 dev cases): two faults found by reading every run (F-030): prompts drifted
  with DuckDB's float sums, and the prompt never said what an object is nor showed the
  dashboard. Fixed; the second slice replayed from the cache unchanged. The runner also kept no
  record of a free_sql run; it does now. Frozen at `free-sql-freeze`.
- The one v2 run ($0.36): a loss on answers (where +0.23 [+0.01, +0.43] over the agent, owner
  +0.07), and named a wrong cause on 0.76 of decoy and quiet runs against the agent's 0.21.
  Published first on the scoreboard and in the README. Spent on D-088: $0.58.
- Final review (a fresh reviewer): one code fix (an unclosed quote crashed a run; no effect on v2, 0 errors), run endings now counted by the report script, and three wording fixes (validity measures in separate columns, Sherlog does not read the dashboard query, 'leads' only when the interval is above zero). Nine minor points deferred.

## 2026-12-03 (rules first on the site, D-089)

- Each story page shows the rules' answer and time first, then Sherlog's report with "agrees",
  "overrules" or "no answer"; each paid airline day shows the statistics-only answer first.
  Cost $0; no change to `agent/`, the CLI or the MCP tool.
- Stories: the strike, the unit jump and the currency switch agree with the rules; the
  promotion overrules them (same cause type, but Sherlog routes to `payments` where the rules
  said `marketplace`). The rules take 45 to 55 s on Olist.
- The story logs' stage timings changed on re-export. The D-087 re-check overwrote these runs;
  after its revert they were rebuilt from the saved model replies (run files written 17:28 to
  18:54 on 3 December), and the published timings came from runs whose replies were also served
  from the cache. Every log line's text and every answer is unchanged; only the times moved, and
  the card's times come from the same traces as the log.
- Sherlog's total time is not shown: the final review found that the trace never records the
  cache flag (`agent/graph.py` sums usage without it), so the first guard could not fire, and
  stages that wrote 485 to 2,729 tokens in 2 to 49 ms prove these replies were replayed. The
  export now treats a stage that wrote model output in under 1 s as replayed. Recording the
  flag in the trace is a change to `agent/`, left for its own decision.
- Airline: a fresh model-off replay at current code, `r004` (same days and planted fault as
  `r002`), replaces `r001` as the statistics run. Its tally is unchanged: 15 right, 6 wrong,
  4 not scored, 1 false alarm. All 17 paid investigations (on 14 days) matched: agrees 10, no answer 6, overrules 1.
  On 27 December and 3 January the statistics alone were right where Sherlog abstained.

## 2026-12-03 (the trace records cached replies, D-090)

- `traced()` in `agent/graph.py` now sets the stage's `cached` flag when any of its model
  replies came from the disk cache (before, every trace line said `"cached": false`). One line
  of code, one test with a scripted model. Cost $0.
- The site export already honoured the flag; its under-1-second rule stays as the fallback for
  traces written before this change. No saved run or site data was regenerated, so the story
  pages still show no time for Sherlog's report until their runs are recorded live.

## 2026-12-04 (the model picks the columns to scan, D-091: build and shake-out)

- New dataset config `olist_wide`: Olist's raw files read through wider views, with four
  likely-cause columns (instalments, review score, weight, freight bands) and simulated owners
  for them. `semantic/olist/` is unchanged.
- `agent/profile.py` keeps a shortlist of columns a metric may be cut by (code, no model);
  `agent/pick.py` lets the model pick up to 6 from it per alert, from the alert, the metric
  and the change log, before any scan. Two new eval rows: `b1plus_scan` (every shortlisted
  column) and `b1plus_pick` (the model's pick). `b1plus` stays the hand list.
- Five v3 case templates and two splits (`v3_shakeout` open, `v3` sealed). A new phrase test
  caught two of Olist's v2 chat lines ("paused the ads 4", "coffee machine on 3") that B1+'s
  keyword rule would read as review scores once `review_score` is scanned; the olist_wide
  phrase file rewrites them.
- Shake-out: 12 cases, $0.01, no errors. Validity rule passed (scan named the planted
  segment in 4 of 6 new-column cases; the hand list in none). Cut-offs unchanged. Open
  where-top-1: hand 0.17, scan 0.75, pick 0.28. Tagged `v3-freeze`. Next: the owner adds the
  deny rule for `evals/cases/v3/**`, then the sealed set is generated and run once.

## 2026-12-04 (D-091: the sealed v3 run, and publishing it)

- The owner added the deny rule for `evals/cases/v3/**`. Budget check: $1.46 of the $5 cap
  spent through D-088, plus $0.01 on the shake-out. (The reply cache holds about $17.94 of
  replies over the project's life, mostly from 30 Nov and 1 Dec, before that cap was set.)
- 40 sealed cases generated (count only) and run once: rows `b1plus`, `b1plus_scan`,
  `b1plus_pick` x3, every run completed, $0.04. Reading, applied by the script committed
  before the run: **scan beats pick**. Where top 1: scan 0.68, pick 0.38, hand list 0.33;
  primary -0.36 [-0.53, -0.21]; hand guard failed (-0.29); quiet guard met (0.25 each).
- The main run cost under $0.20, so `agent_pick` (built test-first while the main run ran)
  ran once per case: 0.38 on where, -0.01 against the pick row, $0.27. D-091 total: $0.32.
- Published: D-091 Result, `docs/EVAL_REPORT.md` v3 section, README, the scoreboard's new
  section (the loss first), Gate 62, F-031 (the chat-line leak the phrase test caught) and
  F-032 (the pick misses the planted column). The site needs a redeploy to show it.

## 2026-12-04 (D-092: gameplan step 5, a confidence number and the v4 set)

- **Design and plan, approved by the owner:**
  `docs/superpowers/specs/2026-12-04-calibrated-confidence-design.md` and
  `docs/superpowers/plans/2026-12-04-calibrated-confidence.md`. A builder check raised three
  questions, settled in the spec:
  - the number never changes the answer;
  - it is judged on arm A, and with D-087 kept it must pass on arm B too;
  - one error-analysis round, then a gate before the sealed spend.
- **Built test-first:**
  - the `calibrate` node and six features;
  - the fit (plain Python);
  - the v4 splits, one key per quiet week, and a stricter decoy check;
  - the v4 report.
- **Fit on open cases:** dev was replayed from the cache ($0.00), and `v2_shakeout` cost
  $0.24, for 374 answered runs. Out-of-fold Brier: the number 0.122, the levels 0.193. The
  gate passed. Frozen unshown, tagged `v4-freeze`.
- **Shake-out:** 12 open cases, rules only, no errors; 79 unused quiet weeks.
- **F-034:** the owner's settings file did not parse, so no deny rule was in force. The
  commas were fixed with their OK, and only then was v4 sealed (58 cases, count only).
- **Arm A** (rules, plus the agent ×3): $1.22, no errors. **Arm B** (D-087 re-applied,
  replayed): $0.01.
- **Readings:**
  - The number beats the levels on arm A (+0.098 [+0.063, +0.137], calibration error
    0.078).
  - D-087 is kept (12 runs wrong to right, 0 right to wrong).
  - On arm B the number's calibration error is 0.113, so by the "both kept" rule it is not
    shown, and the file is removed.
- F-033: the report had summed cached costs as spend; fixed. The D-092 total is $1.47, and
  about $3.26 of the $5 cap is spent. The site needs a redeploy to show the new section.

## 2026-12-04 (an outside review of main: F-035, F-036)

- An agent's review found two real defects, both checked against the code before anything
  was changed.
  - **F-035:** an edited report told the new team the old verdict and the old team. Fixed
    test-first; the message is now printed from the reviewer's decision, with Sherlog's own
    answer kept and labelled.
  - **F-036:** `main` had been red since the free-SQL merge on a one-line format failure, so
    the tests never ran on GitHub. Fixed.
  - CI went green on `dca9638`, after one more fix: a test that needs the Olist database
    now skips without it (it had been hidden behind the format failure).
- The review's wording points, done next:
  - The home page no longer says "proves it with SQL": it says Sherlog checks the data
    first, tests each explanation with SQL, and names the team that should look.
  - The README says who approves what: a person on the command line; eval runs and the
    plain Python call approve automatically; the outbox is simulated.
  - **D-093:** validity is quoted with its counts (`scripts/validity_counts.py`,
    `evals/results/validity_counts.md`). On v4, 116 of 174 runs cited evidence and all 481
    re-runs matched; the other 58 runs answered "no real change". It has never been below
    1.00, so it is called a guard, not a score.
  - "Live airline replay" is now "Historical airline replay" on the site and in the README;
    the approve button reads "Preview the approved report"; the hero says the story is a
    selected development case.
  - The README names the three `week-*` branches as frozen milestones.
  - Still open: one inspectable query and a link to a wrong case on the site, the stale
    status line inside `week-3-agent` itself, the tagline in `CLAUDE.md`, and the owner's
    own account of who did what.

## 2026-12-04 (the review's two site additions, D-094)

- CI is green on the wording commit too (`356bd54`: 1,416 passed on GitHub).
- **The query behind a theory.** `put_back_evidence` in the site export; `Evidence.tsx` shows
  it under the reason. 10 of the 25 theories across the four stories have a put-back test
  with its queries.
- **The data file.** A full re-export would have replaced the stories' real timings with
  those of later cache replays (64 timings differed). So the committed `replays.json` was
  kept and only the new `evidence` field was merged in, after checking every other field of
  every theory matched the fresh export. `failures.json` was re-exported whole (F-035, F-036).
- **"See a case it got wrong"** on the hero opens the airline replay on 27 December, where
  the paid investigation gave no answer and the statistics alone were right (F-027).
- Checked in the browser at desktop and phone width: the panel opens, nothing overflows,
  the link lands on the right day.

## 2026-12-04 (the site at every width, F-037, D-095)

- The owner sent a screenshot of the home page on a very wide screen: the big number ran
  under the text beside it. Opened the built site in Chrome (Playwright, from the machine's
  own Python; nothing added to the project) on 8 pages at 9 widths, 360 to 3,440 px.
- Fixed: the hero number (capped by its column), the graph's labels (placed by code, with a
  halo), the story tabs on phones (they wrap), the "Scroll sideways" line under tables (now
  shown only while the table is cut off: `ScrollHint.tsx`, D-095), the "planted" marker on
  the airline chart, and the last column's padding in the evidence tables.
- Measured after: no sideways page scroll, no text off the edge, no clipped text on any of
  the 72 page and width pairs; the only overlap the script still reports is the small label
  above the big number, whose line box touches the number's but whose letters do not.
- Left alone, as a matter of taste and not a fault: the scoreboard's opening paragraph is
  17 lines long at its large size.
- The live site needs a redeploy to show any of this.
