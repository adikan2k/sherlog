# Sherlog

[![ci](https://github.com/adikan2k/sherlog/actions/workflows/ci.yml/badge.svg)](https://github.com/adikan2k/sherlog/actions/workflows/ci.yml)

**An on-call business analyst agent.** When a business number moves, Sherlog answers the
two questions an on-call analyst asks first: **is the number wrong, and whose problem is
it?** *Sherlock + log: a detective that works through an investigation log.*

It checks the data pipeline, the dashboard's query and the metric's definition before it
looks for a business cause. Then it finds where the change happened, tests the cause with
read-only SQL, and names **the team that owns it**. Every number in its report was computed
by code and re-run before the report was written. On the command line a person approves,
edits or rejects each report before it is delivered. Eval runs and the plain Python call
approve automatically, and delivery is to a simulated outbox, not a real channel.

## Results at a glance

Every test below was decided by a rule written before its cases existed. Each sealed set was
generated once, never opened while building, and run once. Losses are listed as plainly as
wins. "Rules" means Sherlog's own statistics and rules with no model (B1+).

| Test | The question | Result | Verdict |
|---|---|---|---|
| Held-out, 40 cases | Does the agent beat the rules on the kind of cause by +0.15? | 0.86 against 0.85: +0.01 [−0.05, +0.07] | **missed** |
| Second dataset, 15 cases | Does it run on a new company with configuration only? | yes, no agent code changed; cause type 0.67 against the rules' 0.60 | ran; statistics carried over less well |
| v2, 40 cases | When only a messy note settles it, does the agent beat the rules on owner by +0.10? | +0.20 [+0.08, +0.34]; counted by the report's top segment, +0.08 [−0.04, +0.23] | met as written, not on a closer count |
| v2, plain SQL agent | Is Sherlog's structure worth it against a model with free SQL? | the plain agent found where 0.72 against 0.49, but named a wrong cause 0.76 of the time on decoy and quiet cases, against 0.21 | **lost on answers**; won on not being fooled |
| v3, 40 cases | Should the model pick which columns to scan? | code scanning every usable column 0.68, the model's pick 0.38, the hand list 0.33 | **lost**: code picks better |
| v4, 58 cases | Is a confidence number from code's own checks better than high / medium / low? | yes: +0.098 [+0.063, +0.137] on Brier score; every answer under 0.5 was wrong | **beat the levels**, but kept off by its own rule |
| v4, same cases | Does one choice for the top segment and its owner (D-087) help? | 12 runs better, none worse | **kept** |
| Historical airline replay, 41 days | Real flights, one day at a time, no hindsight | told a planted data bug, a storm and one airline's failure apart; 13 scored alerts right with the model, 15 with it off | the model did not beat statistics alone |

**What it adds up to.**
- Rules and statistics do most of the work, for free. On the held-out set the agent tied
  them on the kind of cause.
- The model's gain is in routing, where a note decides the answer: owner +0.20 on v2 as
  written (less on a closer count), and 0.84 against the rules' 0.67 on v4 (reported, not a
  target).
- What Sherlog's structure buys is this: every cited number re-runs to the same value; an
  answer can be proven by a test; and it is fooled far less often than a free-running SQL
  agent. The re-run is a guard, not a score for being right. On v4 it covered 481 cited
  results in 116 of 174 runs, all matching; the other 58 runs answered "no real change" and
  cited nothing (`evals/results/validity_counts.md`).
- Its own confidence is measurable, but not yet trusted enough to show.

Details follow in [Results](#results), and in full in `docs/EVAL_REPORT.md`. What breaks
first at ten times the load: [`SCALING.md`](SCALING.md).

**See it: <https://sherlog-xi.vercel.app/>.** The website replays four saved investigations
step by step, plays back the historical airline replay one day at a time
([/airline](https://sherlog-xi.vercel.app/airline)), and shows the scoreboard and the failure
log. Each story, and each paid airline day, shows what the rules alone said first, then
Sherlog's report and whether it agrees with them (D-089).

[![The home page: an investigation of a 47.3% drop in orders](docs/images/home.png)](https://sherlog-xi.vercel.app/)

[![The airline replay on 13 December 2022, the day a planted double load was caught](docs/images/airline.png)](https://sherlog-xi.vercel.app/airline)

How it works, file by file, in one page: [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md).

To run the website locally:

```powershell
npm --prefix site install
```

```powershell
npm --prefix site run dev
```

Then open http://localhost:3000. Every number on it is read from `site/data/`, written by
`uv run python -m scripts.export_site_data` and, for the airline page,
`uv run python -m scripts.export_airline_data --run r002 --statistics-run r004`.

## Results

Measured on 40 **sealed held-out cases**, generated after the agent was frozen, never
opened while building it, and run once (`docs/EVAL_REPORT.md`). Each model row ran three
times per case; numbers are the share of cases right, with 95% intervals in the report.

| Row | What it is | Cause type | Where | Owner | Triage | $ / investigation |
|---|---|---|---|---|---|---|
| **Sherlog agent** | the model plans and explains; code decides | 0.86 | 0.63 | 0.82 | 0.96 | 0.007 |
| Cascade | rules first, the agent only when they cannot name a cause | 0.88 | 0.71 | 0.82 | 0.97 | 0.003 |
| B1+ | Sherlog's statistics and rules, no model | 0.85 | 0.68 | 0.75 | 0.97 | 0 |
| B1+ with the lead bar | B1+ plus the agent's lower bar for a named segment | 0.88 | 0.70 | 0.78 | 0.97 | 0 |
| B0 | one model call over a weekly table | 0.53 | 0.53 | 0.38 | 0.72 | 0.0005 |
| Adtributor | a classical root-cause attribution method | 0.23 | 0.20 | 0.20 | 0.75 | 0 |

*Triage* is "is the number wrong?": a data or dashboard bug, against everything else.
The cascade ran after the other rows had been seen, so it is reported as an add-on, not a
blind result.

**What this shows, plainly:**

- **The target set in advance was missed.** The goal was to beat B1+ by +0.15 on cause
  type. The agent ties it: +0.01, with an interval from −0.05 to +0.07. The target was not
  moved after the result.
- **Rules and statistics do most of the work, for nothing.** B1+ gets the cause type right
  on 85% of cases and triage right on 97%.
- **A single prompt is not enough.** One model call over the data called nearly every data
  bug a business change; the agent beats it by +0.33 on cause type and +0.44 on owner.
- **What the model adds over the rules** is the written report, whose every cited number
  re-ran to the same value (validity 1.00, counted on the runs that cited evidence), and its
  reading of change-log entries.
  Running the rules first and the model only when needed kept the accuracy at under half
  the cost.
- **On a second dataset** (a UK online retailer), the frozen agent ran with configuration
  only, no agent code change. Every statistics-based row lost about 0.2 on cause type
  there (agent 0.67, B1+ 0.60, on 15 cases). The code carried over; the statistics, set on
  the first dataset, carried over less well.

The development cases, where the thresholds were tuned, gave the agent +0.06 over B1+;
the gap between that and the sealed result is itself part of the finding.

### v2: the fair test for the model

**First, a loss.** A plain SQL agent (the same model, the same notes and documents, read-only
SQL, none of Sherlog's structure) found where the change happened on 0.72 of these cases
against Sherlog's 0.49 (+0.23 [+0.01, +0.43]), and tied it on owner. By the rule written before
its one run (D-088), that is a loss. It wins by following the note: on the decoy and quiet
cases it named a wrong cause 0.76 of the time, against Sherlog's 0.21, and none of its answers
is proven by a test (`evals/results/v2_free_sql.md`).

The held-out set barely let the model compete: only 4 of its cases had a reworded note. So a
second sealed Olist set of 40 cases asks the one question where a model should win: when the
numbers point two ways and only a **messily written note** settles it (Portuguese names,
typos, chat around it, decoy notes about segments that did not move), does reading it beat
the rules? Target written in advance: beat the rules on **owner** by at least +0.10.

| Row | Cause type | Where | Owner | Wrong on decoy and quiet cases | Named a wrong cause there | Proven right | $ / investigation |
|---|---|---|---|---|---|---|---|
| **Sherlog agent** | 0.75 | 0.49 | **0.65** | 0.33 | 0.21 | 0.39 | 0.007 |
| Rules first, then Sherlog | 0.75 | 0.56 | 0.57 | 0.33 | 0.21 | 0.45 | 0.004 |
| Rules only (B1+) | 0.65 | 0.53 | 0.45 | 0.36 | 0.14 | n/a | 0 |
| Single prompt (B0) | 0.87 | 0.68 | 0.64 | 0.31 | 0.31 | 0.00 | 0.0004 |

*Proven right* is the share of planted cases where the top segment was right **and** the
row's own put-it-back test of it passed; the rules run no such test.

- **Target met as written: +0.20 on owner [+0.08, +0.34].** So was the guard as written
  (wrong on decoy and quiet cases 0.33 against 0.36).
- **Neither survives a closer count.** The run exposed a flaw (F-029): in 14 runs the
  report's top segment pointed to one team while the case went to another, the right one.
  Counted by the top segment, the lead is +0.08 [-0.04, +0.23], short of the target; and
  where the rules did notice the change, it is +0.03, so the rest comes from drops the rules
  missed. The guard counts the rules missing a drop as "wrong"; counting only a named wrong
  cause, the agent was wrong more often (0.21 against 0.14).
- **The model's reading of the note is real but lands in routing,** not in the segment the
  report names first. A fix for F-029 (D-087) was tried, failed the rule written before it,
  and was reverted. On the next sealed set (v4) it passed, with 12 runs better and none
  worse, so it now ships.
- **A single prompt matches the agent on owner** without proving any answer, and raised a
  false alarm on half the quiet weeks.

### v3: who picks the columns to scan

**A loss for the model, published first.** Someone has to say which columns a number may be
broken down by; some products let a model choose them per alert. On a third sealed set of 40
cases (Olist through wider views, most changes planted in a column nobody wrote down), code
that profiles the table and scans every usable column found where the change happened 0.68
of the time. Letting the model pick up to six columns first: 0.38 (-0.36 [-0.53, -0.21] on
the planted cases, against a target of +0.10). The hand-written list: 0.33. The model kept
the right column in 37 of 96 runs: before it sees any number, it reaches for the familiar
ones unless a note names another. This is a loss for one prompt, written before any case and
not tuned afterwards, on one dataset whose new columns we chose; not proof that no model could
do it. Code scanning the whole list found every change the hand list found (the same 7 of 8
hand-column cases) and the changes in columns nobody wrote down, so code alone could replace
the hand list. It is not wired in yet: the agent, the MCP server and the replay still use
the hand list (D-091, `docs/EVAL_REPORT.md`).

### v4: how sure is it?

**A better confidence number, kept off by its own rule.** Code already decides Sherlog's
confidence as high, medium or low; the model never states it. On a fourth sealed set of 58
cases, a probability that code works out from six of its own checks predicted right answers
better than those three levels (+0.098 [+0.063, +0.137] on Brier score, calibration error
0.078). Every answer it put below 0.5 was wrong. On the same set D-087's change (one choice
for the report's top segment and its owner) passed its blind test, 12 runs better and none
worse, so it ships. The rule written before the run said the number must also pass on the
code that ships. There it was too cautious (calibration error 0.113 against a bar of 0.10),
so it stays off until it is refitted and tested again. On 20 quiet weeks Sherlog raised a false
alarm 0.13 of the time and the rules 0.10 (D-092, `docs/EVAL_REPORT.md`).

## What makes it different

Most analytics agents ask a model to read the data and write an answer. Sherlog lets the
model plan and explain, and lets code decide everything else.

- **Numbers come from code.** The model never produces a figure that reaches the report.
  It writes words around placeholders; code fills in every number.
- **Every supporting claim is re-run.** Before a report is written, an adjudicator executes
  again each query the surviving cause cites, and checks the result matches.
- **Code decides what is proven.** The model can propose causes and rule them out, but only
  a passing test can mark a cause as supported. The main test is "put it back": restore the
  segment the cause names, and the metric should return to normal. The cause must also
  start when the data says the change did.
- **Owners are looked up, never guessed.** A catalog file says who owns each metric, table,
  pipeline and dashboard.
- **Read-only, fenced SQL.** The database is opened read-only, and every generated query
  must parse as a single SELECT on allowed tables, with a row limit and a timeout.
- **Untrusted text stays data.** Alert text, change-log entries and retrieved documents are
  never treated as instructions.

## Cause types and who gets the report

| Cause type | Is the number wrong? | Example | Routed to |
|---|---|---|---|
| Pipeline / data bug | Yes | A missing day, rows loaded twice, a 100x unit jump | The table's or pipeline's owner |
| Dashboard logic bug | Yes | A dropped filter, a join that double-counts | The dashboard's owner |
| Definition change | No, it means something new | Revenue now excludes freight | The metric's owner |
| Internal business change | No | A promotion ends, a large seller leaves | The team that owns that area |
| External event | No | A strike, a holiday | Operations, for information |
| No real change | No | Normal week-to-week noise | Nobody; the alert is closed |

## How an investigation runs

```mermaid
flowchart TB
  A(["Alert: a metric moved in a week"]) --> S1
  subgraph S1["1 · Code: is it real, and is the number right?"]
    direction LR
    B["Did it move?<br/>a noise band from earlier<br/>weeks, known events left out"] --> C["Is the number right?<br/>change log, data checks,<br/>dashboard vs. definition"] --> D["Where did it move?<br/>a segment scan with<br/>calibrated tests"]
  end
  S1 --> S2
  subgraph S2["2 · Model, with code's tools: what could it be?"]
    direction LR
    E["Propose causes<br/>reads the change log<br/>and documents"] --> F["Test them<br/>read-only tools,<br/>fenced SQL"]
  end
  S2 --> S3
  subgraph S3["3 · Code: decide and route"]
    direction LR
    G["Decide<br/>put it back, timing;<br/>every cited query re-run"] --> H["Who acts?<br/>looked up in<br/>the owners file"]
  end
  S3 --> I{"A person<br/>approves"} --> J(["Report to the owning team"])
  classDef model fill:#fff4dc,stroke:#c98a00,color:#111
  class E,F model
```

The two highlighted steps use the model, with tools that code runs. The model also proposes
the cause type in stage 3, which code checks against the facts, and writes the report's words
around numbers code fills in; every other step is code. The model can also
answer "I don't know", though on the held-out cases it did so in only 2% of runs; when it
stated high confidence it was right 89% of the time.

## How it is measured

The agent has to earn its place against simpler methods, scored on the same cases: B0 (one
model call), B1+ (Sherlog's own statistics and rules, no model), B1+ with the agent's lower
bar for a named segment, a rules-first cascade, and Adtributor (a classical attribution
method from the research literature).

The cases are planted into real data from a seed, so the right answer is known. They
include deliberate traps: mix shifts, red herrings, data glitches, changed definitions,
prompt-injection attempts, and weeks where nothing happened. There are three sets: 115
development cases (thresholds tuned here), 40 sealed held-out cases (run once, after a
freeze), and 15 sealed cases on a second dataset. Cause type, location, owner and triage
are scored separately, and so are false alarms, missed changes, misroutes and whether every
cited number re-runs to the same value. Every result is in `docs/EVAL_REPORT.md`.

## Data

The main dataset is [Olist's Brazilian e-commerce data](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
a real marketplace with real events in it. A second dataset,
[UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (a UK online
retailer), checks that the agent moves to new data by configuration alone. It did, with no
agent code change; how well it scores there is in `docs/EVAL_REPORT.md`. A third,
[US airline on-time data](https://www.transtats.bts.gov/Tables.asp?QO_VQ=EFD) from the
Bureau of Transportation Statistics, feeds the historical replay below.

A dataset is weekly unless its config says `grain: day`; then an alert is about one day,
compared with the same weekday in earlier weeks. The daily path has been checked on ten
made-up cases and in the airline replay below; every other published score is weekly.

**What is simulated:** public data has no change log, pipeline log or record of
who owns what. Sherlog generates these reproducibly from a seed, and every
simulated line is marked as such. Causes tied to real-world events are reported
as "consistent with", not "proven".

## Historical replay: US airlines, December 2022

Sherlog was also run the way it would run in production: real US flights (BTS on-time data)
fed in one day at a time on a simulated clock, 1 December 2022 to 10 January 2023, with no
hindsight (a note or calendar entry exists only from the day it was public). One run, $0.12,
17 paid investigations, all stopped at approval. Code told apart a data bug (13 December, a
planted double load), the winter storm (22 to 26 December, every airline) and Southwest's own
failure (27 to 29 December); the model abstained on Southwest's first day. Flights, dates and
events are real; the owners file, the change log and the planted fault are simulated. Write-up:
`docs/REPLAY_REPORT.md`; command: `uv run python -m replay --dataset airline --reset`.

Watch it day by day at <https://sherlog-xi.vercel.app/airline>. The same days run with the model
switched off scored 15 right against 13 with it on: on these days the model did not beat the
statistics alone (F-027).

## Use it from Claude or Cursor (MCP)

Sherlog runs as an MCP server with three tools: `list_metrics`, `investigate_alert`
(a dataset, a metric and a week) and `get_report`. Ask "why did orders drop the week of
2018-05-21?" and the host calls `investigate_alert`; the reply is the draft report, marked
**pending approval**. Nothing reaches an owner from MCP: a person approves, edits or rejects
the draft on the command line, which re-runs it from the saved model replies.

A host starts the server as a child process and does not pass on your shell's settings,
so give it every variable the server needs. If you keep the virtual environment and the
databases outside the repository (as `scripts/dev-env.ps1` does), pass their folders too,
as absolute paths; otherwise the server finds no loaded dataset and says so.

Claude Code, from the repository folder (PowerShell):

```
claude mcp add sherlog -e SHERLOG_ALLOW_API=1 -e SHERLOG_DATA_DIR=$env:LOCALAPPDATA\sherlog\data -e UV_PROJECT_ENVIRONMENT=$env:LOCALAPPDATA\sherlog\venv -- uv run python -m mcp_server
```

Claude Desktop, in `claude_desktop_config.json` (absolute paths; replace `you`):

```json
{"mcpServers": {"sherlog": {
  "command": "uv",
  "args": ["--directory", "C:/path/to/sherlog", "run", "python", "-m", "mcp_server"],
  "env": {
    "SHERLOG_ALLOW_API": "1",
    "SHERLOG_DATA_DIR": "C:/Users/you/AppData/Local/sherlog/data",
    "UV_PROJECT_ENVIRONMENT": "C:/Users/you/AppData/Local/sherlog/venv"
  }
}}}
```

Leave out the last two if the databases and the environment are in their default places
inside the repository. The OpenAI key is read from `.env`. Each investigation is capped by
`MAX_USD_PER_RUN` (default $0.15) and the whole server process by `SHERLOG_MCP_MAX_USD`
(default $1.00); the process cap resets when the server restarts, so it is not a daily cap.
An investigation takes about a minute.

## Built with

Python 3.12, LangGraph, DuckDB, sqlglot, Pydantic, SQLite full-text search,
OpenAI models, the MCP Python SDK, pytest and uv. The website: Next.js (static export),
Tailwind CSS, shadcn/ui, Motion and anime.js.

## More

- `docs/EVAL_REPORT.md`: every result, development, held-out and the second dataset, with what failed
- `docs/REPLAY_REPORT.md`: the airline replay of December 2022, day by day, scored against answers written before the run
- `docs/GAMEPLAN.md`: the plan and the reasoning behind it
- `docs/PRIOR_ART.md`: what earlier projects did, and where this one differs
- `docs/DECISIONS.md`: every design decision, with the alternatives considered
- `docs/FAILURES.md`: what went wrong, how it was found, and the fix
- `SCALING.md`: what breaks first at ten times the load, from measured timings
- Branches `week-1-core`, `week-2-agent` and `week-3-agent` are frozen milestones, all merged
  into `main`. Each one's README describes the project as it stood then. `week-2-agent` keeps
  the first agent's result: cause type 0.29 against the rules' 0.63.

## Licence

The code is MIT-licensed; see `LICENSE`. The datasets are not covered by it:
Olist data is CC BY-NC-SA 4.0, UCI Online Retail is CC BY 4.0, and the airline data is a
US government work from the Bureau of Transportation Statistics; none of it is committed.
See `LICENSE-DATA.md`.
