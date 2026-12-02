# REPLAY-BRIEF-2026-12-02: run Sherlog on real data as if it were live

**For:** the coding agent working on Sherlog. **From:** the owner, with an outside reviewer.
**Goes with:** `docs/REVIEW-2026-12-01.md`. This brief turns that review's P2-1 (second
dataset) and parts of P4 (path to product) into one concrete build.

## How to use this file

1. Read it and `REVIEW-2026-12-01.md` fully before changing anything.
2. Reply to the owner with a plan, what you disagree with, and the answers you need from
   "Questions for the owner". Push back where this is wrong; it was written without
   running the code.
3. Follow `CLAUDE.md`: decision first, test-first, failures logged, budget stated before
   any paid run, and ask before adding a dependency.

## The goal

The owner has no company data. Public data has to stand in for a company, and Sherlog has
to be shown working the way it would in production: data arrives, a number moves, an alert
fires, Sherlog investigates the live database, a person approves, the right team is told.

The way to do that is a **replay**: real historical data is fed into a real database one
day at a time, on a simulated clock, and Sherlog watches it.

**The demo this must produce:** US airline data, December 2022. A winter storm raises
cancellations at every airline. Days later most airlines recover and one does not.
Sherlog should say "storm" for the first alert and name the one airline for the second.

(The reviewer described this event from memory and did not verify it. Step 0 checks it.)

## Order of work, and what must come first

1. **REVIEW P0 first:** freeze, held-out run on Olist, `EVAL_REPORT.md`. Nothing below
   starts before that.
2. **Step 0** below (an hour, no code changes to the agent).
3. **The config-only transfer test, on this same airline data, at weekly grain, with the
   frozen agent.** `CLAUDE.md` says the second dataset is config-only and any forced code
   change is logged as a failure. Keep that test clean by running it before the replay
   work changes the agent. Use months that do not include December 2022.
4. **The replay build** (steps A to I). This changes agent code, so it is v2 work. Say so
   wherever its results appear.

## Ground rules

- **No hindsight.** Anything Sherlog can read during the replay (event calendar entries,
  notes, documents) carries the date it became public, and is visible only when the
  replay clock has reached that date. The retrieval eval already checks for leaks; extend
  that check to the replay.
- **Calibrate on quiet months only.** Thresholds and normal ranges are set by backtest on
  data before the replay window. December 2022 is never used for tuning.
- **Write the expected answers down first.** Before the first full replay, record in
  `DECISIONS.md` what a correct result looks like for each expected alert. Then run the
  full replay once and publish what happened, right or wrong.
- **Real and simulated are labelled.** Flights, dates and public events are real. Owners
  and any planted load fault are simulated and marked as such.
- **No dataset names in agent code.** The hygiene test stays green. Everything specific to
  this dataset lives in its config folder.

---

## Step 0: is the event visible? (do this before anything else)

- Download two months of the US Department of Transportation's "Reporting Carrier On-Time
  Performance" data (December 2022 and January 2023) from
  https://www.transtats.bts.gov/Tables.asp?QO_VQ=EFD . Confirm the column names from the
  table's own field list; do not trust this brief for them.
- Compute, per day and per airline: flights scheduled, cancellations, cancellation rate.
- Write `evals/results/events_airline.md` in the same shape as `events_olist.md`: the
  figure, ours, what public reports say, reproduced or not.
- Confirm the data's terms of reuse and add them to `LICENSE-DATA.md`.
- **Stop and report to the owner if** the all-airline spike and the one-airline tail are
  not both clearly visible at daily grain. Propose another event if so (the review's
  thread mentioned a July 2024 outage at another airline, also unverified).

## Step A: the data

- A download script (raw files are never committed) for about 13 months, January 2022 to
  January 2023, so there is enough quiet history to learn what is normal. Propose a
  different range if the backtests need it.
- The archive is kept as Parquet files outside the live database.

## Step B: the live database

- Postgres, started with `docker compose`. One fact table of flights, plus a `load_log`
  table (day loaded, rows, started, finished, status).
- Two database roles: a loader that can write, and a **read-only role that Sherlog uses**.
  Sherlog must be unable to write even if a query slipped past the guard.

## Step C: the replayer

- A small process with its own clock: start date, speed (default one day per minute),
  pause, and reset.
- On each tick it loads the next day's flights from the archive into Postgres and writes
  a `load_log` row. Loading a day twice must not duplicate rows.
- **The replay clock is the only source of "now".** No agent or eval code may read the
  system date. Add a test that fails if it does.
- **Optional planted load faults**, off by default and marked simulated: skip a day, load
  a day twice. They exercise the "the number is wrong" path against a real load log.

## Step D: the daily check that raises alerts

- After each load, compute the day's metrics: flights, cancellation rate, and one delay
  metric. Define them in this dataset's metrics file.
- "Normal" is judged against the same weekday over earlier weeks, with public holidays
  handled, using the same robust approach as the existing weekly band (D-013).
- Thresholds come from a backtest on the quiet months. Report the false-alarm rate per
  metric, as the existing backtests do.
- **Incidents, not daily noise.** A problem lasting eight days must not produce eight
  unrelated reports. Propose a simple rule: alerts on consecutive days join one open
  incident; Sherlog re-investigates while it is open, and each report says what changed
  since the last one ("most airlines are back to normal; one is not").

## Step E: Sherlog on live, daily data

- **Reading Postgres.** Sherlog runs on DuckDB. DuckDB may be able to attach a Postgres
  database read-only, which would keep the change small. Check the current documentation
  and propose the smallest safe option. The SQL guard must still pass every query.
- **Daily grain.** The scan, the put-it-back test and the timing rule compare a week with
  the four weeks before it. Generalise them to "this day against the same weekday in
  earlier weeks" without breaking the weekly path. Every Olist score must be unchanged
  afterwards; that is the acceptance test.
- **Per-dataset thresholds** (`contrib_k`, `claim_k`, `lead_k` and the rest) are set for
  this dataset by its own backtests, in its own config.

## Step F: the context a real team would have

- **Event calendar:** real public events (storm dates, holidays), each with its date and
  a source link.
- **Documents:** short dated notes built from public statements about the events, each
  with a source link and the date it became public (see "No hindsight").
- **Owners file:** simulated. Frame the "company" as an operations desk that watches all
  airlines, with one owning desk per airline and one for the data pipeline.
- **Self-reported reasons.** If the data carries a cancellation-reason field, Sherlog may
  use it as a dimension, and the report must say it is the airline's own stated reason.

## Step G: Slack, and the approval

- The draft report is posted to a Slack channel through an incoming webhook (plain HTTP,
  no new library). The webhook address lives in `.env`.
- First version: approve, edit or reject from the command line or a small local page,
  using the approval pause that already exists in `agent/graph.py`. Slack buttons need a
  public address; propose them as a follow-up.
- After approval the report goes to the owning desk's channel. Edits and rejections are
  saved as cases, as they are today.

## Step H: it survives real use

- One command starts everything: database, replayer, daily check, Sherlog worker. Give
  the owner a PowerShell version.
- An investigation waiting for approval survives a restart. Check what the graph uses to
  save its state today and propose what is needed.
- If the model provider is unreachable, Sherlog still answers with the statistics-only
  path and says so in the report.
- Limits: at most N investigations per replay run, the usual per-run cost cap, and every
  query, approval and cost written to the trace.

## Step I: run it once and write it up

- Record the expected answers (ground rules), then run the replay from 1 December 2022 to
  early January 2023 once, unattended.
- Save every investigation record and trace. The website's replay is built from these
  files and uses these figures.
- Write `docs/REPLAY_REPORT.md`: each alert, what Sherlog said, whether it matched the
  expected answer, time and cost per investigation, false alarms on the quiet days, and
  what went wrong. Add real failures to `FAILURES.md`.

## Done when

- One command runs the whole replay on a clean machine with Docker.
- The Olist scores are unchanged by the daily-grain work.
- No document or calendar entry is visible before its public date (tested).
- `REPLAY_REPORT.md` exists with the single run's results, including any misses.
- The README's replay section says plainly what is real and what is simulated.

## Likely new dependencies (ask before adding)

- Postgres in Docker.
- Whatever is needed to read Postgres from DuckDB, or a Postgres driver.
- Nothing for Slack beyond an HTTP call.

## Questions for the owner

1. **Second dataset:** confirm that the airline data replaces UCI Online Retail as the
   second dataset (the reviewer recommends it; the gameplan still says Online Retail).
2. **Dependencies:** approve the ones listed above?
3. **Slack:** is there a workspace to post to, or should the first version write reports
   to a local page only?
4. **Replay speed and window:** one day per minute, December 2022 to early January 2023?
5. **Incidents:** is "one open incident, re-investigated daily" the behaviour you want?
