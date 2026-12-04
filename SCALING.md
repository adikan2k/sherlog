# What breaks first at 10x

Sherlog today watches one dataset at a time and was built and tested on a laptop. This page
starts from what was measured, then says what would break first if load grew tenfold, and
what we would change. Each figure is marked **measured** (from a saved run or file) or
**estimate** (reasoned from a measurement, never run). Nothing here has been load-tested.

## Today, measured

Source: the 174 agent runs of the sealed v4 eval (D-092; traces in the run folder,
summarised below), on weekly Olist.

| | Value |
|---|---|
| Data | one DuckDB file, 28 MB, about 100,000 orders over two years, opened read-only |
| Metrics watched | 4 (Olist), each cut by 5 hand-picked columns |
| Time per investigation | median 67 s |
| Cost per investigation | $0.007 (`evals/results/v4_olist_armA.md`) |
| The model's share of the time | 85%: the test loop 44 s median, hypothesising 12 s |
| The code's share of the time | the scan, attribution, data checks and the adjudicator's re-runs: each under 1 s at the median and about 2 s at most at the 95th percentile |
| Rules alone (no model) | 9 s median in the same eval, run four at a time |
| Hard limits per run | 12 tool steps (`agent/test_loop.py`), 5 s per SQL query and at most 1,000 rows (`agent/guard.py`), `MAX_USD_PER_RUN` $0.15 |

So today the model is the slow, costly part, and the data work is cheap.

## Four kinds of 10x

### 1. Ten times the alerts: the approver breaks first

Every report waits for a person. Today that is a handful a week. At 40 a week the approver
is the bottleneck long before the machine is.

**The pending approvals live in one process's memory.** The graph pauses at `approve` with
LangGraph's `InMemorySaver` (`agent/graph.py`). A restart loses every paused report, and a
second process cannot see the first one's. The MCP server never resumes its paused graph:
it saves the draft, and a person approves it on the command line (`mcp_server/core.py`).

**Machine time and money stay small** (estimate). 40 investigations at 67 s, run four at a
time, take about 11 minutes and cost about $0.28. The model provider's rate limit would bind
before our own code does.

**What we would change:**
- A persistent checkpointer keyed by report: LangGraph's SQLite or Postgres saver, a
  separate package and so a new dependency.
- An approval queue that sorts by triage: "the number is wrong" first, since those go to the
  data team and block the dashboard.
- The rules' answer shown first (D-089), so most reports can be approved at a glance.

### 2. Ten times the rows: the 5-second query limit breaks first

Every SQL query the model writes runs under a 5 s timeout (`agent/guard.py`).

**Estimate:** a scan over 1,000,000 orders is roughly ten times today's work. The slowest
queries, today about 1 to 2 s inside a stage, would pass 5 s. A query that times out returns
an error to the model: it uses a step, and more runs end with too little evidence and
abstain. Nothing wrong gets reported, but more answers say "I don't know".

The code's own stages are not under that limit, and they took under 1 s each on 28 MB, so at
10x they should still take seconds, not minutes (estimate).

**What we would change:**
- Pre-aggregated weekly or daily tables per metric and column, since the scan and the bands
  only need those.
- A timeout that scales with the table size.

### 3. Ten times the columns or segments: false alarms break first

More segments means more chances for one to move by luck.

**Measured today:** on the 20 sealed quiet weeks of v4, the agent raised a false alarm 0.13
of the time and the rules 0.10. D-091 found that scanning every usable column beats a hand
list, so the number of columns scanned will grow.

**Estimate:** with ten times the segments, each tested against its own band, the chance that
one crosses by luck in a quiet week grows. The bar that keeps a segment from being flagged
unless it moves the total (D-083, `scan_min_push`) helps, but it is tuned per dataset.

**What we would change:**
- Hold the whole scan, not each segment, to the false-alarm budget the band backtest
  already uses (`false_alarm_budget`, 0.10 of quiet periods; D-013): a quiet week counts as
  a false alarm if any segment is flagged.
- Re-run that backtest whenever columns are added.

### 4. Ten times the datasets or metrics: setup and the eval harness break first

**A new dataset needs a person.** The transfer set (UCI Online Retail) ran on configuration
only, with no agent code change. But someone wrote its config, its metric definitions and its
owners file, and the statistics transferred less well (cause type down about 0.2). D-091 makes
column choice automatic; the metric definitions and the owners stay hand-written.

**The eval harness copies the whole database once per case** (measured).
- Each built case holds a 28 MB `case.duckdb`, and this machine holds 2,094 of them for Olist
  alone, about 58 GB.
- At ten times the data, or ten datasets, that does not fit on a laptop.
- The reply cache is one file per model reply, which is fine at this size.

**What we would change:**
- Store each case as the change it plants (SQL, applied to a shared read-only base inside a
  transaction or a view) instead of a copy.
- Draft metric definitions and owner lookups from the warehouse's own catalogue, for a person
  to approve.

## What does not break at 10x

- **Correctness of the numbers.** Every cited number is re-run by the adjudicator, and
  routing is a lookup, not a guess, at any volume.
- **Safety.**
  - The database is opened read-only.
  - Every model query passes the SQL guard: one SELECT, allowed tables only, a row limit and
    a timeout.
  - Nothing goes out without a person's approval.
- **Cost per answer.** About $0.007, set by the model's step limit, not by the data's size.

## In one line

At 10x, Sherlog first runs out of **people to approve reports**, then out of **query time on
big tables**, then out of **quiet weeks without false alarms**. The machine cost stays small
throughout.
