# The airline live replay: design (project 2 of D-079; to be recorded as D-082)

**Status:** approved by the owner, 2026-12-02.
**Builds on:** daily grain (D-080, merged 0a228d6). **Brief:** `docs/REPLAY-BRIEF-2026-12-02.md`
(steps A, C, D, F, I; parts of E). **Owner's answers:** D-079 and the two below.

## 1. What this is for

Sherlog has only ever been shown on planted cases in a still database. The owner has no
company data, so public data has to stand in for a company, and Sherlog has to be seen
working the way it would in production: data arrives a day at a time, a number moves, an
alert fires, Sherlog investigates what is in the database *that day*, and a draft report
waits for a person.

The demo: US airline data, December 2022. A winter storm raises cancellations at every
airline; days later the others recover and Southwest does not. Sherlog should say "storm"
for the first part and name Southwest for the second, and each later report should say
what changed since the one before. Every run is saved, because the website's airline page
(after this project) is built only from those files, and only high-confidence stories go
on it.

This is v2 work (agent code changes). Every result says so.

## 2. Goals, non-goals, anti-goals

**Goals**
- One command replays 2022-12-01 to 2023-01-10 a day at a time on a simulated clock.
- A free daily check raises alerts; alerts become incidents; incidents are re-investigated
  by rule A (section 6).
- No hindsight: Sherlog sees only data loaded so far, and only documents and calendar
  entries already public on the clock's day. Tested.
- Expected answers written down before the one official run; that run is saved and
  written up, right or wrong, in `docs/REPLAY_REPORT.md`.

**Non-goals (later projects in D-079)**
- The approval page, the SQLite checkpointer, the statistics-only fallback when the model is
  unreachable (project 3). Postgres in Docker (project 4). Slack. The website page.
- Separate processes for replayer, checker and worker (approach 2, declined).

**Anti-goals (a failure even if it runs)**
- A report or a website figure that used data, documents or events from after its day.
- A number in a report that code did not compute.
- Tuning on December 2022 or January 2023. Calibration uses January to November 2022 only.
- Southwest named because the config or calendar says so, rather than because the data
  shows it.
- Any dataset or airline name in agent code (the hygiene test stays green).

## 3. Constraints (from CLAUDE.md and the owner)

- DuckDB opened read-only by Sherlog; every generated query passes the sqlglot guard.
- Unit tests never call the API. Real calls only in the official run, with the owner's
  go-ahead and `SHERLOG_ALLOW_API=1` on that command only. Every call cached.
- Raw airline files are never committed; a download script fetches them.
- No new dependency in this project (`langgraph-checkpoint-sqlite` is approved but belongs
  to project 3). Parquet writing uses DuckDB, already a dependency.
- Simulated things say so: the owners file, the change log, any planted load fault.
  Flights, dates and public events are real; real causes are "consistent with".
- The weekly path is unchanged: every Olist score the same after this work
  (`scripts.same_scores` against `evals/results/daily_grain_after.md`), as in D-080.
- Owner routing stays a lookup.

## 4. Approaches (the owner picked 1)

1. **One loop, one command (picked).** `replay` steps through the days in order: write the
   day's flights to the landing folder and a load-log line, run the daily check, update
   incidents, investigate when rule A says so, save, wait for the next tick. The clock
   pauses during an investigation because nothing else runs. Ctrl+C stops it; running it
   again resumes after the last loaded day. Each part is its own module so project 4 can
   split them into processes. Easiest to test; the same input gives the same run.
2. **Separate processes now** (replayer, checker, worker sharing the folder and a queue).
   Closer to production inside, but needs file locking on Windows, a shared pause, and
   harder tests, for a structure project 4 rebuilds anyway. Declined.
3. **No live loading** (all data in the database, a date filter hides the future). Cheapest,
   but drops "data arrives", and the future would sit where a query could reach it.
   Declined.

## 5. The parts

### 5.1 The archive (brief step A)

- `scripts/airline_download.py` fetches the BTS "Reporting Carrier On-Time Performance"
  monthly files for January 2022 to January 2023 (13 months) into
  `data/raw/airline/`, reusing Step 0's URL pattern, skipping months already there.
- It writes one archive Parquet file per month under `data/archive/airline/`, keeping only
  the columns the dataset config uses. The archive is outside anything Sherlog reads.
- `LICENSE-DATA.md` already records the reuse terms (D-079).

### 5.2 The dataset config (`semantic/airline/`, `context/airline/`, `corpus/airline/`)

Grain `day`. One fact view over the landed flights. Proposed, to be confirmed against the
table's own field list:

- **Metrics:** `flights` (scheduled flights, count, cancelled ones included);
  `cancellation_rate` (ratio: cancelled over scheduled); `late_arrival_rate` (ratio:
  `ArrDel15` over flights that operated and were not diverted).
- **Dimensions** (none may roll up another): `airline` (`Reporting_Airline`);
  `origin_region` (US Census region of `OriginState`, territories as their own value);
  `departure_time` (four bands from `CRSDepTime`); `distance` (three bands from
  `DistanceGroup`).
- **Left out on purpose, for now:** the cancellation reason. It splits only cancelled
  flights, so it does not fit a rate's dimensions. Revisit if the scan cannot tell
  Southwest's tail from the storm without it (it is the airlines' own stated reason, and a
  report would have to say so).
- `band_k`, `scan_band_k` and `false_alarm_budget` set from `evals backtest --bands` on
  January to November 2022 only, per D-080.
- The per-metric thresholds `contrib_k`, `share_k`, `claim_k` and `lead_k` have no constant:
  left unset, their tests are off. Each is set by its own existing backtest on January to
  November 2022, as Online Retail's were. Where a backtest cannot yet run at daily grain,
  the builder makes it daily-capable (weekly results unchanged) before using it. Where no
  value fits the budget, the test stays off and the metrics file says why, as Online
  Retail's does. *(Builder check; my call.)*
- **A row key.** The BTS table has no key column. The archive adds `flight_id` (month and
  row position in the month's file), as Online Retail's `line_id` does, so the existing
  duplicates check can see a day loaded twice. *(Builder check; my call.)*
- **Owners (simulated):** an operations desk that watches all airlines and owns all three
  metrics (an external event, or a move with no segment named, goes to the metric's owner);
  one desk per airline; a data-pipeline team. See 5.7 for how a segment reaches its own
  desk. Business-change routing follows the scan's first flagged finding, which may be in a
  dimension other than `airline`; the expected answers say what counts as right then.
- **Change log (simulated):** a short background log of ordinary entries, like the other
  datasets'. No entry explains the storm or Southwest.
- **Calendar (real):** US federal holidays in the window and in the calibration months, and
  the December 2022 winter storm, each with a source link and a public date (5.6).
- **Documents (real, dated):** a handful of short notes built from public statements about
  the storm and Southwest's recovery, each with a source link and the date it became
  public. Some are dated after the window (for example the DOT's December 2023 penalty);
  they exist to prove the leak test, and the replay must never show them.

### 5.3 The landing folder and the live database (brief steps B and E, folder form)

- `data/replay/<run_id>/landing/flights/<YYYY-MM-DD>.parquet`: one file per loaded day,
  written to a temporary name and renamed, so a reader never sees half a file. Loading a
  day again replaces its file, so rows are never doubled.
- At reset the loader writes January to November 2022 the same way (a backfill), so the
  band has its history from the first replayed day.
- A DuckDB file for the run holds **views** over the landing folder's files (absolute path,
  glob), built once at reset. Sherlog opens it read-only as today; DuckDB re-reads the
  folder on every query, so a newly landed day is visible with no writer touching the
  database file. The guard sees only the view names. (Check with Context7 during planning
  that a read-only connection can read Parquet through a view, and what an empty glob does.)
- This needs one generic addition to dataset loading: a table whose source is a landing
  folder becomes a view rather than a copied table. No dataset name in it.
- **Each run has its own context folder** (`data/replay/<run_id>/context/`): owners,
  change log, calendar and the document index are copied there at reset, because
  `agent/validate.py` reads the load log from the context folder.
- **The load log** is the real one: the replayer appends a line per day to that folder's
  `pipeline_runs.jsonl`, with the fields the simulated log already uses (`pipeline`,
  `table`, `run_date`, `status`, `rows_loaded`, `started_at`, `finished_at`, `simulated`;
  `simulated` is false except for a planted fault). Times are the simulated clock's, not
  the computer's. The pipeline check keeps one status per day, so a day loaded twice is
  caught by the duplicates check (5.2's row key), not by the log.

### 5.4 The replayer and the clock (brief step C)

- `replay` command: `--start 2022-12-01 --end 2023-01-10 --speed <seconds per day>`
  (default 60; 0 means no wait), `--reset` (new run id, empty landing folder, backfill),
  `--model off|on` (off = statistics only, $0; on needs `SHERLOG_ALLOW_API=1`),
  `--max-usd` for the whole run (default $1.00) on top of the per-investigation cap.
- **The clock** is a small object holding the current simulated day. It is the only source
  of "today" for the replay, the daily check and the agent. A test fails if code under
  `agent/`, `evals/` or `replay/` reads the system date or time of day (`date.today`,
  `datetime.now`, `time.time` and the like). Durations for the report use a monotonic timer,
  which is not a date.
- **State** in `data/replay/<run_id>/state.json`: last loaded day, open incidents, money
  spent. Ctrl+C stops after the current step; re-running resumes. A run id is never reused,
  so saved runs are never overwritten.
- **Planted load faults** (off by default, marked simulated in the load log and the saved
  day record): `--skip-day D` (no file; the log line says failed) and `--double-day D` (a
  second file with the same rows; two log lines). They exercise the "the number is wrong"
  path against a real load log.

### 5.5 The daily check (brief step D)

After each load, for each metric: judge the day against the same weekday in earlier weeks
with the existing daily band (D-080; event days left out of the history). Outside the band
is an alert. Free; no model. Each day's values, band and verdict are saved (5.8).

### 5.6 No hindsight (ground rule)

- **Documents** gain a `published` date (front matter; defaults to `valid_from`, so the
  weekly corpus is unchanged). Retrieval shows a document only when `published` is on or
  before the alert period's end. The retrieval leak test is extended to the airline corpus
  and to the replay.
- **Calendar entries** gain a `public_from` date (defaults to `start`). The replay opens
  each day's context with only the entries public by that day. Evals and backtests keep
  seeing every entry, as D-080 already accepted (the measured false-alarm rate is a little
  optimistic; said in the report).
- **The change log**: a test that no entry dated after the clock's day reaches an
  investigation.
- **The storm entry** carries the dates public warnings gave at the time, not the weather
  service's later summary (23 to 26 Dec), with `public_from` the date of the first warning
  found. If no dated warning is found, the entry uses the summary's dates, `public_from` is
  their first day, and the report says so.

### 5.7 Two agent changes the airline story needs

- **Routing to a segment's own desk.** Today a business change goes to the owner of the
  segment's *dimension* (`airline` would go to one team). `owners.yaml` gains an optional
  per-segment map (`segments: {dimension: {segment: team}}`), looked up first, the
  dimension's owner as the fallback. Still a lookup; no file without the map changes.
- **Timing that sees rises and stays inside the current run.** The timing tool today looks
  only for drops (`value < 0.8 × usual`) and, at daily grain, takes the first low day
  anywhere in the seven (the deferred minor). The airline story is all rises. Change: find
  the first day that moved in the alert's direction by the same margin (below 0.8× for a
  fall, above 1.25× for a rise), counting back only through the unbroken run of such days
  that ends on the alert day. Weekly scores must not change; if `same_scores` shows any
  change, the rule applies at daily grain only and that is logged.
- The builder checks every other stage (scan, put-it-back, attribution, claims) on a rising
  ratio with a daily toy case, and fixes only what fails, test-first.

### 5.8 Incidents and rule A (owner's answer, 2026-12-02)

- **One open incident per metric.** An alert on a day after an alert day joins the open
  incident; two quiet days in a row close it. A new alert after that opens a new one.
- **Rule A.** Every day an incident is open, the free statistics path (`run_b1`) runs and
  gives the day's *picture*: the cause type and the top named segment (or none). The paid
  investigation runs on the incident's first day, and again only when the picture differs
  from the one at the last paid investigation. At most five paid investigations per
  incident; after that, statistics only, and the day record says the cap was reached.
  With `--model off`, every day is statistics only.
- **"What changed since the last report"** is written by code, from the two saved records:
  the cause type then and now; the named segment then and now; the metric's value then and
  now; and, for the dimension last named, how many of its segments were outside their
  normal range then and now ("12 of 17 airlines were outside their usual range on 23 Dec;
  1 of 17 is now"). Numbers only from code; the model does not write this block.
- **Approval in this project.** `investigate()` with no reviewer approves on its own and
  writes the outbox, so the replay must not call it that way. The replay runs the graph to
  its approval pause itself, saves the record and the draft as **waiting for approval**,
  and moves on without resuming. Nothing is sent anywhere, and no report is marked
  approved. Project 3 adds the page and the checkpointer. *(Builder check.)*
- **What is a report.** Only a paid investigation produces a model draft waiting for
  approval. A statistics-only day (rule A not triggered, the cap reached, or `--model off`)
  saves the `run_b1` record, labelled statistics only, and its "what changed" block against
  the last saved record of either kind. *(Builder check; my call.)*

### 5.9 What is saved (the website's source)

Under `runs/replay/<run_id>/`, never overwritten:
- `days.jsonl`: one line per day: rows loaded, each metric's value and band, alert or not,
  incident id and state, what was done (nothing, statistics, investigation) and why
  (rule A's picture, the cap, the money limit, model off).
- `incidents/<id>.json`: the incident's days, its investigations in order, and each
  "what changed" block.
- Each investigation's record and trace, including the draft and its
  waiting-for-approval state (saved at the pause, not after an automatic approval).
- `run.json`: settings, the data's fingerprint, the commit, totals (time, money, model
  calls), and whether any planted fault was on.

### 5.10 The official run (brief step I)

1. Calibrate on January to November 2022; record the bands and the false-alarm rate per
   metric.
2. Write the expected answers in `DECISIONS.md` (D-082) before any full run: for each alert
   expected (the storm across every airline, around 21 to 26 Dec; Southwest alone, around
   27 to 29 Dec; the smaller rise on 2 to 4 Jan; holidays), what a right answer is (cause
   type, where, owner) and what counts as a false alarm.
   **The data decides (owner, 2026-12-02):** on any day the data shows Southwest alone
   explains the rise (putting `airline = WN` back returns the metric to normal), naming
   Southwest, as a business change routed to Southwest's desk, is right, even inside the
   storm's dates. On days the rise is spread across airlines, "storm" (an external event,
   routed to the operations desk for information) is right. Southwest was far worse than
   the others from the first bad day (26% against 9.6% on 22 Dec; 77.5% against 6.7% on
   26 Dec), so it may be named during the storm, not only after it. The expected answers
   say, day by day, which case the data shows, worked out by code before the paid run.
3. Dry runs with `--model off` only ($0), as often as needed.
4. One paid run, unattended, after the owner's go-ahead with a stated budget (estimate:
   under 20 paid investigations at about $0.01 each, so under $0.25; hard cap $1.00).
5. `docs/REPLAY_REPORT.md`: each alert, what Sherlog said, right or wrong against the
   expected answers, time and cost per investigation, false alarms on quiet days, what went
   wrong. Real failures go to `FAILURES.md`. The README gains a short replay section saying
   what is real and what is simulated.

## 6. Decided in the conversation

- What counts as right on a storm day: the data decides (owner, 2026-12-02; 5.10).
- Re-investigation: rule A (on a change in the statistics' picture), cap five (owner,
  2026-12-02).
- Build: one loop, one command (owner, 2026-12-02).
- Earlier, in D-079: third dataset; landing folder before Postgres; window and speed;
  calibrate on January to November 2022; one open incident per metric, closes after two
  quiet days.

## 7. Calls I made (the owner can overturn any)

- Drafts wait for approval and the replay carries on; nothing is delivered in this project.
- Southwest's tail is a business change in one airline, routed to its own desk, via a new
  optional per-segment owner map.
- The cancellation reason is left out of the dimensions for now.
- Timing is fixed here (rises, and the current run only), not left as a deferred minor.
- The official run happens at the end of this project, so the website page can follow it;
  approval stays pending in those records.
- The website page's look is set by the mock-up the owner approved on 2026-12-03,
  `docs/mockups/airline-replay-page.html` ("make sure it looks this way at the end, probably
  even better"): the paused simulated clock and day strip, the day's number, the chart with
  its normal band and the storm and Southwest spans, today's log, one card per paid
  investigation with its "what changed" block, and the honesty footer. Its numbers are
  placeholders; the real page draws every number from the saved run (5.9).
- The official run plants one load fault (owner, 2026-12-03: "show a replay that was due to
  a data issue or pipeline issue, not just the storm"): on Tue 13 Dec 2022 the day is loaded
  twice (`--double-day 2022-12-13`). Both load-log lines say success, so only the data shows
  it (the same flight ids twice). A right answer is a data bug in `ontime`, routed to
  `data-pipeline`. It is marked simulated in the load log, the day's saved line, `run.json`
  and on the page. If the expected-answers table shows 13 Dec is not a quiet day, the
  nearest quiet weekday before the storm is used instead, and the change is logged.
- 13 months of data, January 2022 to January 2023.

## 8. Left to the builder

File and module names under `replay/`; the exact Census-region and time-band edges; the
state file's shape; how the toy daily fixture is reused as a small archive for tests; the
wording of day records; how the leak test reads the corpus.

## 9. Revisit if

- The calibration backtest gives a false-alarm rate above the budget for any metric.
- The scan cannot separate Southwest from the storm on the real data (then: the
  cancellation reason as a dimension, or a stated miss in the report).
- A DuckDB view cannot read the landing folder through a read-only connection.
- Any Olist score changes.
