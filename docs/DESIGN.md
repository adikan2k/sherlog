# DESIGN.md — Sherlog

*Agreed in the design conversation on Nov 29, 2026. `docs/GAMEPLAN.md` is still
the source of truth for scope. This file records what that conversation
changed, and gives enough detail on Week 1 to plan from. Where the two
disagree, this file wins and the difference is listed in section 4.*

Lines marked **(owner)** were decided by the owner. Lines marked **(call)** were
proposed by the assistant and not objected to; they are open to challenge.

## 1. Intent

Sherlog is a portfolio project the owner must be able to defend line by line in
an interview. Its claim is honest measurement, not novelty: an agent that
explains why a metric moved, scored against simpler baselines on open cases,
with its failures written down.

Two things follow from that and shaped every choice below:

- A result the owner cannot explain is worth nothing, so simple and explainable
  beats clever.
- A comparison that flatters the agent is worse than a tie, so each baseline is
  built as strong as it can honestly be.

The owner is working on this full-time for five weeks from Nov 30, 2026.

## 2. Goals, non-goals, anti-goals

**Goals**
- Everything in the gameplan, in its five-week order.
- Week 1: the deterministic core, with no model in it, scored as baseline B1 on
  15 planted cases. By day 3, one planted case runs end to end from the command
  line.

**Non-goals**
- A forecasting model for the baseline (see 5.3 for when that changes).
- Multi-dimension search in the attribution engine. It stays a week-5 stretch.
- Anything from weeks 2–5 during Week 1.

**Anti-goals** (it fails if these happen, even if it runs)
- A single headline accuracy number that hides a tie with the statistics
  baseline.
- A "held-out" set that someone has read.
- Any Olist table or column name inside agent code.
- A figure in a report that code did not compute.

## 3. Constraints

- The rules in `CLAUDE.md` apply unchanged: one week at a time, decision before
  module, test-first, explain-back after each module, ask before any dependency
  or paid service, no real API calls in unit tests.
- Windows and PowerShell. Python 3.12, uv, ruff, pytest, Pydantic.
- Raw Olist files are never committed.
- The change log, pipeline run log, owners file and dashboard views are
  simulated, and every place they appear says so.

## 4. What changed from the gameplan

| Topic | Gameplan | Now | Who |
|---|---|---|---|
| Scoring | One root-cause accuracy number | Split into **where** and **why** (5.1) | owner |
| B1 | Statistics only | Change-log lookup, validation, attribution, rule-based classify, owner lookup (5.1) | owner |
| Cases | About 44 hand-written, a database file each | Seeded recipes, rebuilt on demand (5.2) | owner |
| Held-out set | About 10 cases "never looked at" | Generated from a separate seed at the week-4 freeze (5.2) | owner |
| "The number moved" | Not defined | Trailing four weeks with a noise band (5.3) | owner |
| Build shape (D-003) | LangGraph from the start | Plain stages first; LangGraph is week-2 wiring (5.4) | owner |
| Classify and owner lookup | Week 2 | Rule-based versions move to Week 1, because B1 is scored on them | call |
| Retrieval (D-006) | Keyword plus embeddings, fused | Keyword first; embeddings only as a measured comparison in week 3 | call |
| Analyst review | Recruit in week 4 | Recruit in week 2 (week 4 is Dec 21–25) | call |
| LLM cache | "Cache every call" and "3 runs per case" | Cache key includes the run number, so the 3 runs are real repeats | call |
| Demo alert date | "Week of May 20, 2018" (a Sunday) | A week is named by its Monday. The strike week is the week of May 21. | call |

**If a week slips, cut in this order:** the larger-model comparison, website
polish, the Streamlit viewer. The MCP server stays. **(call)**

## 5. The decisions

### 5.1 Scoring: where and why **(owner)**

Every case carries these labels:

| Label | Meaning |
|---|---|
| `cause_type` | One of the six types in gameplan section 4 |
| `owner` | The team, as `owners.yaml` would return it |
| `where` | For a business cause: one or more (dimension, segment) pairs. For a data bug: the table and the kind of check that should fail. |
| `mechanism` | `within` (a segment's own value moved) or `mix` (the blend of segments moved). Only for ratio metrics. |
| `why` | A cause id from a fixed list in `evals/causes.yaml`, or `unknown` |

**B1 is the pipeline** change-log lookup → validation → attribution → classify →
route. No model.

**B1 is scored on** cause type, where and owner. It gets no "why" score, and the
scoreboard says that is by construction, not a result. **(call)**

**The ranked list (call).** Attribution returns one ordered list of
(dimension, segment) pairs: the top-ranked dimension's segments first, in order
of how much of the gap each explains, then the next dimension's. "Top three"
means the first three pairs in that list.

**Where is scored two ways (call):**
- `where_top1`: the first pair is one of the labelled pairs.
- `where_top3`: every labelled pair is among the first three.

**Matching is strict (call).** Only the planted pairs count.
- *Correlated segments.* A drop planted at customer state SP also shows at
  seller state SP. Naming the correlated pair is a miss. The scoreboard counts
  these misses in their own column so the reader can see them.
- *No roll-ups.* No dimension may be a roll-up of another, so one planted change
  never has two correct answers. Customer region is dropped for that reason.
- *Two-dimension drop.* One cell (state X and category Y), labelled as two
  pairs. B1 can name each half; it cannot say they are one cell.
- *Mix shift.* The label is the dimension and the segments whose share the
  recipe changed. The mechanism must also be `mix` to count.

**Owner is scored on the first name only (call).** The owner label is a list:
one team, two for a case that spans two areas, `none` for "nothing happened."
Routing accuracy counts a hit when the first-named owner is in the label. How
often two owners were named, and how often the label was the second, is shown
beside it. Naming two can never raise the score.

**What may change after the first score (call).**
- The band and the validation thresholds define what an anomaly is. They are
  set from the clean-data backtest only, never from cases.
- Everything else in B1 (attribution thresholds, the seller cutoff, the "close"
  rule in routing, the classify rules) may be improved against the development
  cases. That is what they are for.
- The first score is recorded in `BUILD_LOG.md`. Every change after it goes in
  `FAILURES.md` with before and after numbers. The held-out set is the guard
  against over-fitting.

**`why: unknown` (call).** A planted segment drop with no supporting document has
no real-world cause to find. Its correct answer is "located at this segment,
cause unknown." Naming a cause for such a case counts as a false cause. This
matters from week 2; the label is written in Week 1.

**Runs.** B1 is deterministic and runs once per case. Model baselines run three
times. With 15 cases in Week 1, the scoreboard shows counts, not percentages
with intervals. Intervals start with the full set in week 2.

**What the scoreboard must show.** Results by case category, where and why in
separate columns. If the model adds nothing in a category, the table says so.

### 5.2 Cases are seeded recipes **(owner)**

A case is a small YAML file, not a database.

- **Templates.** One per case type. A template takes a copy of the base
  database, a set of parameters and a random generator. It applies the change
  and returns the labels, any change-log and pipeline-log entries to add, and a
  self-check.
- **Generation.** A seed draws the parameters: metric, week, segment, size. The
  drawn values are written into the case file, so a case can be rebuilt exactly.
- **Building.** The case database is rebuilt from the base on demand and cached
  by a hash of the recipe. Cached files can be deleted at any time. They live
  outside OneDrive (6.7).
- **Self-check.** Each built case proves in code that the planted change is
  really there: outside the noise band for a case meant to be found, inside it
  for a "nothing happened" case.
  **Changed during the build (2026-11-29, D-025):** "meant to be found" now means
  *material* (the week's total moves at least 10% against the untouched data), not
  "outside B1's band". The band rule let the detector under test choose its own cases. A draw that fails is redrawn and the redraw is
  recorded. **(call)**
- **Where a case may be planted (call).** Only in weeks with enough history
  (5.3), and never in a real-event week or the fading tail of the data. The
  excluded windows live in a config file next to the templates.
- **Label isolation (call).** Stages receive the alert, the database path and
  the context folder. They never receive the case file. Only the scorers read
  labels.

**Held-out cases.** Generated from a separate seed at the week-4 freeze, into
`evals/cases/heldout/`. Nothing exists to peek at before then. The command
prints nothing but a count. **(call)**

**The limit to state openly:** held-out cases are new instances of known case
types, not new types. The second dataset is the test of new ground.

**Week 1 templates and the first 15 cases (call):**

| Template | Count | Notes |
|---|---|---|
| Single-segment drop | 5 | |
| Two-dimension drop | 2 | The attribution method assumes one dimension. B1 may name each half but cannot name the cell. Whatever it scores is a finding, not a bug. |
| Mix shift | 3 | Ratio metrics only. Rows are removed from some segments so the blend changes while each segment's own rate does not. |
| Missing day | 1 | Data bug |
| Duplicate load | 1 | Data bug |
| Units ×100 | 1 | Data bug (reais to centavos) |
| Nothing happened | 2 | A clean week inside the band |

Data-bug templates also write a matching change-log entry, or deliberately
leave it out. The missing-entry variants are week 3.

### 5.3 What counts as "the number moved" **(owner)**

Weeks run Monday to Sunday, dated by the metric's own date column.

- **Baseline:** the median of the four weeks before the alert week.
- **Change:** the alert week against that baseline. As a percentage for counts,
  sums and averages. In percentage points for a metric that is itself a share,
  such as the late-delivery rate, where a percentage of a small rate is
  misleading. Each metric's config says which. **(call)**
- **Normal swing:** the same change, computed for each of the up-to-20 weeks
  before the alert. At least 12 are needed.
- **Verdict:** inside the band is "no real change." Outside is "moved," and how
  far outside feeds the confidence score.

**How the band is computed (call).** Centre is the median of the past changes.
Spread is the median distance from that centre, scaled by 1.4826 so it reads
like a standard deviation. The band is centre ± 3 spreads.

This differs from what was said in conversation ("percentiles"). With only 12 to
20 past weeks, a percentile band either flags a fixed 10–20% of clean weeks by
construction or is set by the single most extreme week. The median-based spread
has neither problem and is as easy to explain.

**The two limits, and how each is handled:**

*Thin history.*
- The first judgeable week is about 16 weeks into the data (to be confirmed
  against the data; roughly late April 2017).
- Below the minimum, the output says "too little history to judge" and
  confidence is capped. No band is guessed.
- Recipes can only pick weeks that pass the same rule.

*The growth trend.*
- Steady growth is already inside the band, because the band is built from the
  same comparison. It sits off-centre and that is correct.
- The risk is a change in growth, as when Olist flattens in 2018. The band rolls
  over the last 20 weeks so it adapts.
- Median, not mean, so one odd week cannot drag the baseline. Two odd weeks in
  four would. That is a stated limit.
- **Backtest (Week 1).** Run the check over every judgeable week of untouched
  data and count the flags, split into the growth and plateau periods, with
  known real-event weeks listed separately. This is a measured false-alarm rate
  and costs no API calls.
- **Trigger for doing more.** If more than about 10% of ordinary clean weeks are
  flagged, add a trend adjustment and log it in `FAILURES.md`. Until then it is
  not built.

The week counts and the multiplier are fixed before any case is scored. They may
be adjusted from the backtest on clean data. They are never tuned on case
labels.

### 5.4 Build shape: plain stages first **(owner)**

Each stage is an ordinary function. It takes the investigation record, a
Pydantic object, and returns it with its findings added.

```
Week 1 (B1):  alert → changes → validate → attribute → classify → route → printed report
Week 2:       the same functions as graph nodes, plus reconcile, retrieve,
              hypothesize, test loop, adjudicate, approve
```

- Week 1 chains the stages in a short runner. That runner is B1 and the command
  line.
- Week 2 registers the same functions as LangGraph nodes. A test must prove the
  runner and the graph give the same result on the deterministic stages.
- If the LangGraph wiring costs more than a day in week 2, fall back to a plain
  loop with a saved-file checkpoint, and log it.

## 6. Week 1 in detail

### 6.1 Configuration, not code

No Olist name appears in agent code. `semantic/metrics.yaml` carries, for each
metric: name, version and valid-from date, kind (count, sum or ratio), the fact
table, the date column, the expression or numerator and denominator, filters,
the dimensions it may be cut by with their join paths, and the tables it
depends on. This is what makes the second dataset config-only in week 4.

**Four metrics (call):**

| Metric | Kind | Definition (v1) | Dated by |
|---|---|---|---|
| Orders | count | Distinct orders, excluding cancelled and unavailable | Purchase date |
| Revenue | sum | Item price plus freight | Purchase date |
| Late-delivery rate | ratio | Of delivered orders, the share delivered after the estimated date | Delivery date |
| Average delivery days | ratio | Mean days from purchase to delivery, delivered orders | Delivery date |

Dating the delivery metrics by delivery date is a call: an on-call alert about
"late deliveries this week" is about orders that arrived this week.

**Dimensions:** six to eight, final list chosen after looking at the data.
Candidates: customer state, seller state, seller (largest N plus "other"),
product category, payment type, price band, order status. Three rules: no
dimension is a roll-up of another (5.1), each metric lists the dimensions it may use, and the segments of a count
or sum must add up to the total, with a test that asserts it. Where an order has
several items, the definition says how it is assigned to one segment.

### 6.2 Simulated company context

All of this is simulated and says so in the file headers and the README.

- **`context/owners.yaml`** maps metrics, tables, pipelines, dashboards and
  business areas (one per dimension) to teams.
- **Change log.** One entry per line: id, date, kind (pipeline deploy, schema
  change, definition change, dashboard edit), the object changed, a summary and
  the team. It holds about 80 seeded background entries spread across the data
  period, so an entry near the alert date proves nothing by itself. **(call)**
- **Pipeline run log.** One row per table per day: status, rows loaded, start
  and finish time.
- **The pipeline log is generated from the case database, not the base
  (call).** When a business change removes rows, the log must show fewer rows
  loaded, as it would in a real company. Otherwise a planted business change
  could be told from a data bug just by comparing the log with the table. A
  data-bug template then edits the log to fit its own story (a failed run, or
  a run that wrongly reports success).
- A case's extra change-log entries are merged over the base change log when
  the case is built.

### 6.3 The stages

Every number a stage reports is stored with what produced it, so the week-2
adjudicator can re-run it. That is either one query, or the input queries plus
a named pure function applied to their results (the band and the surprise score
are computed this way). The database connection is read-only. **(call)**

**Changes.** Finds change-log entries in a window before and during the alert
week whose object is something the metric depends on. A match is supporting
evidence and names the pipeline. It is never enough for a verdict by itself.

**Validate.** Four checks in Week 1, each returning pass or fail, the table and
dates affected, and its query:
1. Completeness: a day that is empty or nearly empty against the same weekday
   in earlier weeks. It is meant for whole-day gaps, not for a segment-sized
   dip. If a planted business drop still trips it, that is counted as B1's
   error (a business change reported as a data bug), not filtered out.
2. Duplicates: primary keys are unique.
3. Units and ranges: the typical size of numeric columns against earlier weeks
   (catches a ×100 jump).
4. Pipeline log: failed or missing runs in the window.

Check thresholds are fixed before scoring. Validation runs in the same backtest
as the band, so its false alarms on clean weeks are counted too.

**Attribute.**
- *Counts and sums:* Adtributor-style. For each dimension, each segment gets the
  share of the total gap it explains and a surprise score for how far its share
  of the total moved. Dimensions are ranked by surprise; the top three
  (dimension, segment) items are returned.
- *Ratios:* dimensions are ranked the way Adtributor ranks a ratio: the
  surprise of the numerator plus the surprise of the denominator. Then, for
  each dimension, the change is split into a mix part (the blend of segments
  moved) and a within part (segments' own rates moved), with each segment's
  contribution to both. The case's mechanism is whichever part is larger in the
  top-ranked dimension.
- Expected values per segment are the mean of the four baseline weeks, so
  segments add up. The headline verdict uses the median (5.3). If the two
  disagree on direction, the record flags it. **(call)**

**Classify (rule-based).** In order:
1. Inside the band and every check passes → no real change.
2. A validation check fails → pipeline or data bug, on that table.
3. Otherwise, outside the band → internal business change, at the top-ranked
   segment.

B1 cannot tell an internal change from an external event; the calendar arrives
in week 3. Definition-change and dashboard rules arrive in week 2 with their
cases. Both limits go on the scoreboard.

**Route.** A lookup in `owners.yaml`. A data bug goes to the owner of the
pipeline named in a matching change-log entry, or else the owner of the table.
A business change goes to the owner of the dimension's area. When the top two
candidates are close, both are named.

**Report.** A printed one-page summary and a saved JSON file of the whole
investigation record.

### 6.4 Also in Week 1

- **Load Olist into DuckDB** with a download script. Raw files stay out of git.
- **Backtest** (5.3), with its result recorded in `BUILD_LOG.md`.
- **Check the real events from code (call).** The gameplan quotes figures for
  Black Friday, the strike and March 2018 from outside analyses whose exact
  definitions we do not have. So the rule is: compute each with our own metric
  definitions, once, and record what we get. No trying filters until a number
  matches. Within about 10% of the quoted figure counts as reproduced;
  otherwise the gameplan is corrected to our figure and marked as ours. D-001
  is revisited only if an event is not visible at all, meaning its week falls
  inside the noise band. The March late rate is reported under both date
  columns as a note; the delivery-date choice in 6.1 stands on its reasoning,
  not on which one matches.
- **B1 scoreboard** on the 15 cases, printed by one command.

### 6.5 Pace and what to cut **(call)**

Week 1 is five working days, Nov 30 to Dec 4, with the weekend as slack.

**Explain-back stops:** one per module, about nine, not one per function or per
template: config loading, the baseline and band, changes, validate, attribute,
classify and route, the runner and report, the case generator with its
templates, the scorer.

**Protected, in this order:** the day-3 end-to-end run; the three data-bug
cases; the band backtest; the B1 scoreboard.

**Cut first if the week runs over:** the two-dimension template (its two cases
become single-segment drops), then validation inside the backtest, then the
fourth metric (average delivery days).

**Minimum for "done":** B1 scored on at least ten cases including the three data
bugs, and the band backtest recorded.

### 6.6 Dependencies needed in Week 1

Approved by the owner on Nov 29, 2026: `duckdb`, `pydantic`, `pyyaml`, `pytest`,
`ruff`. Anything beyond these five is asked first. The command line uses the
standard library. No pandas or numpy is planned; DuckDB does the aggregation.

### 6.7 Getting the data, and where files live **(owner)**

- **Olist is placed by hand.** The owner downloads the zip from Kaggle once and
  unzips it into `data/raw/`. The script does not download; it checks that
  every file is present with the expected columns and row counts, then loads
  DuckDB. No token and no extra dependency. `LICENSE-DATA.md` currently says a
  script fetches the files; its wording is corrected in Week 1.
- **Code stays in OneDrive; heavy files move out.** The DuckDB files and the
  Python virtual environment live in a folder outside OneDrive, each set by an
  environment variable (`SHERLOG_DATA_DIR` for data; uv's own setting for the
  environment, name to be confirmed from uv's documentation). `.env.example`
  documents both.

## 7. Weeks 2 to 5

As the gameplan has them, with the changes in section 4. Points for whoever
plans those weeks:

- **Confidence** is computed from things code can check: distance outside the
  band, share of the gap the named segments explain, whether the timing fits,
  and whether the adjudicator's re-runs match. Thresholds are tuned on the
  development cases only.
- **The model name** is chosen in week 2 from current prices and documentation.
- **Reading the held-out folder** should be blocked mechanically once it exists
  (a deny rule in the project's Claude settings), not only by a written rule.

## 8. Left to the builder

Module and function names within the gameplan's section 14 layout; command and
flag names; the fields of the investigation record; exact thresholds, within
the rules for fixing them above; the final dimension list; the wording of the
printed report; the list of cause ids.

Nothing is open that needs the owner. A fresh reviewer read this document as a
builder would; its questions are answered in sections 5 and 6.

## 9. Approaches considered

**Build shape** (chosen: A)
- **A. Plain stages first, LangGraph as week-2 wiring.** No framework risk on
  the day-3 target. B1 and the agent share the same deterministic code, so the
  only difference between them is the model. Costs a test proving runner and
  graph agree.
- **B. LangGraph from day one.** One way to run everything, but the day-3 target
  and every test depend on a framework, and the statistics baseline needs an
  agent library.
- **C. No LangGraph.** Fewest dependencies, but checkpointing is hand-built and a
  framework interviewers ask about is lost.
- Dropped early: letting the model choose which checks to run. It works against
  "checks run before any hypothesis."

**Scoring** (chosen: 1, with the change-log lookup from 3)
1. Split into where and why.
2. Make cases harder until statistics fails. Invites the charge of building
   cases to flatter the agent.
3. Give B1 rules for "why" as well. Most convincing, about two more days; the
   calendar rule can follow in week 3.

**Cases** (chosen: 2)
1. Hand-written, a file each. Held-out is on the honour system; storage is heavy.
2. Seeded recipes.
3. The owner hand-writes the held-out set. Different from the assistant's cases,
   but seen during iteration.

**Baseline** (chosen: 2)
1. Previous week only. No measure of normal noise.
2. Trailing four weeks with a noise band.
3. A forecasting model. Best with trend and holidays; a dependency and the
   hardest to explain.

> **Week 2:** the agent and its guardrails are designed in `docs/DESIGN-WEEK2.md`.
