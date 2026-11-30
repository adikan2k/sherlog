# GATES.md — explain-back log

One entry per module, written when the module is finished. Each says what the
module does in plain English, file by file, works one example by hand, and
lists the calls made that the owner should check. Read these to be able to
explain every line in an interview.

Since 2026-11-29 the build no longer stops at each gate (the owner's change to
`CLAUDE.md`). The entries are written as the work goes, and a visual summary
comes at the end of each week.

---

## Gate 1 — Config and loading (Tasks 1–3)

**What it is for.** Everything specific to one dataset lives in two YAML files.
The code reads those files and never names a table or a column itself. That is
what will let the second dataset run in week 4 with new config and no new code.

**File by file**
- `semantic/olist/dataset.yaml` lists:
  - the raw CSV files and the tables they load into;
  - two views, `order_facts` (one row per order) and `item_facts` (one row per item), each joining in every dimension as a column;
  - the three pipelines (simulated), each with a query that returns the table's rows plus the day they were loaded;
  - the first and last full weeks of data: Jan 2, 2017 to Aug 13, 2018.
- `semantic/olist/metrics.yaml` defines the four metrics. Each is a few lines: which view, which date column, what to count or sum (and divide by, for a ratio), what to filter out, which dimensions it may be cut by.
- `agent/config.py` reads both files into Pydantic objects and rejects a bad file before any SQL runs. Examples: a ratio with no denominator, a metric pointing at a view that does not exist, a start date that is not a Monday.
- `agent/load.py` builds the database:
  1. check every raw file exists;
  2. take a SHA-256 fingerprint of the files;
  3. build into a temporary file;
  4. check row counts and primary keys, create the views;
  5. only then swap the temporary file in.

  A failed load never damages a database that was already there.
- `agent/metrics.py` asks two questions of any metric: its value per week (`weekly_series`) and how one period splits across a dimension (`segment_totals`). Both return the SQL they ran, with the dates written in, as `Evidence`, so the number can be re-run later.
- `agent/context.py` opens the database with `read_only=True`. A test proves DuckDB itself refuses a `CREATE TABLE` on that connection.
- `tests/toy.py` is a made-up shop (one `sales` table, three regions, two channels) with a different schema. All unit tests run on it, so they need no Olist files.

**Worked example.** For the toy `sales` metric over three weeks, `weekly_series` generates:

```sql
SELECT CAST(date_trunc('week', sold_on) AS DATE) AS week_start, COUNT(*) AS num, NULL AS den
FROM sale_facts
WHERE sold_on >= DATE '2024-01-01' AND sold_on < DATE '2024-01-22'
GROUP BY 1 ORDER BY 1
```

It returns 143, 142, 142: twenty sales a day, plus one extra every third day.

**Why segments must add up.** Every metric reads a view with exactly one row per
fact. So splitting a week by any dimension gives segment totals that sum to the
week's total. Attribution depends on that, and `test_segments_add_up` checks it
on a real June 2018 week for every metric and dimension.

**Lines to be able to say in an interview**
- "Adding a metric is a YAML block, not code. A test fails if any Olist table name appears in a `.py` file."
- "Read-only is enforced by the database connection, not by a prompt."

**Calls made (check these)**
- Five dimensions, not six to eight: customer state, seller state, product category, payment type, price band.
  - Seller is out: seller state is a roll-up of it, and the biggest seller has under 2% of items.
  - Order status is out: it is the status when the data was cut, not in the week.
- Revenue leaves out cancelled and unavailable orders, like the orders metric.
- An order with several items takes its seller and category from its first item, and its payment type from its first payment.

---

## Gate 2 — The noise band and the baseline stage (Task 4)

**What it is for.** Deciding whether the number really moved, before anyone
looks for a cause. It is also what gives "nothing happened" and "too little
history" a computed basis.

**The idea in two sentences.** A week is compared with the median of the four
weeks before it. That same comparison, made for each of the 20 weeks before the
alert, shows how much the metric normally swings; a change outside that normal
swing means the number moved.

**File by file**
- `agent/stats.py` holds the pure arithmetic and the constants, with no database:
  - constants: 4 baseline weeks, 20 weeks of history at most, at least 12 needed, band of ±3 spreads, scale 1.4826;
  - `median`;
  - `change`: a fraction, or a difference in points for a rate;
  - `robust_band`.
- `agent/baseline.py`: `judge_week` applies the rule to a series of weekly values, and `baseline_stage` fetches 24 weeks of the metric and fills in the record.
- `agent/record.py` is the investigation record every stage adds to. `Alert` refuses a week that is not a Monday and names the right Monday in its error.

**Worked example: the `WOBBLE` test data** (weekly values around 100; the alert is week 20)

1. **Baseline:** weeks 16–19 are 103, 97, 100, 104. Sorted, the middle two are 100 and 103, so the baseline is **101.5**.
2. **Change:** if week 20 is 60, it is 60 ÷ 101.5 − 1 = **−40.9%**.
3. **History:** the same calculation for weeks 4–19 gives 16 past changes (−3.5%, +3.5%, −0.5%, +2.0%, …). Weeks 0–3 have no four earlier weeks, so they are not used.
4. **Centre:** the median of those 16 changes, **−0.25%**.
5. **Spread:** each change's distance from the centre; take the median distance and multiply by 1.4826, which gives **4.06%**.
6. **Band:** centre ± 3 spreads, **−12.4% to +11.9%**.
7. **Verdict:** −40.9% is outside the band, about 10 spreads from the centre, so the number **moved**. Had week 20 been 101, the change would be −0.5%: **no real change**.

**Why medians.** One odd week cannot drag the baseline or stretch the band. A
test adds a +500% week to the history and the band barely widens.

**On real data**

| Week | Change | Band | Verdict |
|---|---|---|---|
| Orders, strike week (2018-05-21) | −47.3% | −25.7% to +34.6% | moved |
| Orders, Black Friday week | +176% | −36.4% to +46.8% | moved |
| Orders, a quiet June week | +20.3% | −27.4% to +26.7% | no real change |
| Orders, March 2017 | — | — | too little history |
| Late rate, week after the strike | +7.1 pts | −24.4 to +23.0 pts | not flagged |

**Finding.** The late rate runs in episodes several weeks long:
- 14–17% over Christmas 2017;
- 19–20% from late March to mid-April 2018;
- 12–13% after the strike.

The 20-week band learns them as normal swing. Nothing is tuned now; the Task 11
backtest and real-event check decide.

**Lines to be able to say in an interview**
- "The baseline is a median of four weeks, so one odd week can't distort it."
- "Normal swing is learned from the metric's own history; the band is centre plus or minus three robust spreads."
- "Below 12 weeks of history it says so instead of guessing."
