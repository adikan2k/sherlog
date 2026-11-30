# BUILD_LOG.md

Dated notes, newest first. A few lines per session: what was built, what was
decided, what surprised me.

## 2026-11-29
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
