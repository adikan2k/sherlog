# BUILD_LOG.md

Dated notes, newest first. A few lines per session: what was built, what was
decided, what surprised me.

## 2026-11-29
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
