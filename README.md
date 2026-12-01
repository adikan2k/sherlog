# Sherlog

An on-call business analyst agent. When a business metric moves, it works out
whether the number is wrong or the business changed, finds where it moved,
proves it with SQL, and names the team that owns it. A person approves every
report.

**Status: week 2 of 5.** The agent exists, with its guardrails, and it is
measured honestly. **It does not yet beat the statistics-only baseline.**
Week 3 is the fixing week; the diagnosis and the planned fixes are below.

## Week 2 result: the agent against three baselines, 30 planted cases

| row | what it is | cause type right | where right | owner right | said "I don't know" |
|---|---|---|---|---|---|
| B1+ | statistics and rules, no model | 0.63 [0.47, 0.80] | 0.60 [0.43, 0.77] | 0.60 [0.43, 0.77] | 0.00 |
| agent without its adjudicator | the agent, unchecked numbers allowed | 0.61 [0.46, 0.77] | 0.52 [0.36, 0.69] | 0.56 [0.39, 0.71] | 0.00 |
| B0 | one model call over a weekly table | 0.48 [0.31, 0.66] | 0.49 [0.33, 0.64] | 0.39 [0.22, 0.56] | 0.00 |
| **agent** | **the full agent** | **0.29 [0.14, 0.44]** | **0.29 [0.14, 0.44]** | **0.29 [0.14, 0.44]** | **0.47** |

Means over cases with 95% bootstrap intervals; model rows ran 3 times per case.
Model `gpt-6-luna`; about $0.005 and 47 seconds per agent investigation; $0.73 of
API spend for the week. Full report: `evals/results/week2_eval.md` (the first run,
before the final review's fixes, is kept unchanged in `week2_eval_first.md`).

- **The agent is behind B1+ by 0.34** on cause type, interval [−0.50, −0.19]. That is a real gap, not noise.
- **What works:** every number the agent cited re-ran to the same value (evidence validity 1.00), and it made no false causes. On the 15 data-bug, dashboard, definition and quiet cases it scores 0.58.
- **What fails:** on the 15 business changes it got 0 of 45 runs. It abstained on 26 because the model would not call a moved segment "supported" without a document explaining it (F-006). It said "no real change" on 19 because the change stayed inside its noise band (F-007, the same blind spot as B1's F-001).
- **B0's 0.48 is mostly one answer:** it said "business change" on 84 of 90 runs. It is good at finding the segment, not at judging the cause.
- **Week 3 fixes** (decided before any code, `docs/DECISIONS.md`): code, not the model, decides "supported" (D-041); a "put it back" test checks that restoring the claimed segment restores the metric (D-042); and, conditionally, a cheap first answer that escalates to the agent only when code's checks fail (D-043).

## Week 1 result: B1 on the first 15 planted cases

| | cases | cause type right | where right | owner right |
|---|---|---|---|---|
| segment drop | 5 | 2 | 2 | 2 |
| two-dimension drop | 2 | 0 | 0 | 0 |
| mix shift | 3 | 0 | 0 | 0 |
| data bugs (missing day, duplicate load, ×100 units) | 3 | 3 | 3 | 3 |
| nothing happened | 2 | 2 | 2 | 2 |
| **total** | **15** | **7** | **7** | **7** |

- No costly errors. No data bug was reported as a business change, and no business change as a data bug.
- All eight misses are the same miss. The planted change was material (the week's total moved at least 10%), but B1's noise band called it normal weekly swing. See `docs/FAILURES.md`, F-001.
- Counts, not percentages: 15 cases is too few for intervals. Full table in `evals/results/b1_dev_first.md`.

## What is simulated

Olist's public data has no change log, pipeline log or record of who owns what.
This project makes them up (`context/olist/`), reproducibly from a seed, and
every line carries `"simulated": true`. The owners, change log and pipeline log
are **simulated**. Real-event causes are "consistent with", not "proven".

## Running it (Windows PowerShell)

Once per window, keep the virtual environment and databases outside OneDrive:

```powershell
. .\scripts\dev-env.ps1
```

Download the Olist dataset from Kaggle and unzip it into `data/raw/olist/`. Then:

```powershell
uv sync
```

```powershell
uv run python -m agent.cli load --dataset olist
```

```powershell
uv run python -m evals.cli context --dataset olist
```

Investigate one alert with statistics only:

```powershell
uv run python -m agent.cli run --dataset olist --metric orders --week 2018-05-21
```

Investigate it with the agent. This makes real API calls: put `OPENAI_API_KEY` in
`.env`, and allow calls for this window only. It stops to ask you to approve, edit
or reject the report:

```powershell
$env:SHERLOG_ALLOW_API = "1"
```

```powershell
uv run python -m agent.cli investigate --dataset olist --metric orders --week 2018-05-21
```

Run the week-2 eval (all four rows, 3 runs each; replies are cached, so a re-run is cheap):

```powershell
uv run python -m evals.cli eval --dataset olist --split dev --runs 3 --max-usd 10 --out evals/results/week2_eval.md
```

The detector on clean data, and the real events:

```powershell
uv run python -m evals.cli backtest --dataset olist
```

```powershell
uv run python -m evals.cli events --dataset olist
```

Regenerate the planted cases from their seed, and score B1:

```powershell
uv run python -m evals.cli generate --dataset olist --split dev
```

```powershell
uv run python -m evals.cli score --dataset olist --split dev
```

Tests (no API key, no Olist files needed for the unit tests):

```powershell
uv run pytest -q
```

## How the agent works (week 2)

```
alert -> B1+'s nine stages (the same functions as above, plus reconcile and a segment scan)
      -> hypothesize   the model proposes up to 5 causes
      -> test loop     it asks for code tools (or one guarded SELECT); 12 steps at most
      -> adjudicate    code re-runs every cited query, checks coverage, computes confidence
      -> classify      the model proposes a cause type; code overrides it when facts forbid
      -> draft         the model writes words with placeholders; code writes every number
      -> approve       the run pauses for a person: approve, edit or reject
      -> deliver       a (simulated) Slack message to the owner; edits become new test cases
```

The SQL fence parses every query: one SELECT, configured tables only, no file or
settings functions, a row limit and a timeout, on a read-only connection.

## How it works (week 1)

```
alert -> 1. did it move?      median of 4 weeks; normal band from up to 20 earlier weeks
         2. what changed?     simulated change log, 14 days back
         3. is the data ok?   pipeline log, completeness, duplicates, units
         4. where?            Adtributor-style ranking; mix against within for rates
         5. what kind?        four rules: data bug / cannot judge / no change / business change
         6. who acts?         a lookup in owners.yaml, never a guess
      -> one-page report + the saved record, every number next to its SQL
```

Read `docs/GAMEPLAN.md` for the plan, `docs/DESIGN.md` for the agreed design,
`docs/DECISIONS.md` for every decision, `docs/GATES.md` for a plain-English
walkthrough of each module, and `docs/FAILURES.md` for what went wrong.

## Licence

The code is MIT-licensed; see `LICENSE`. The datasets are not covered by it:
Olist data is CC BY-NC-SA 4.0 and is not committed. See `LICENSE-DATA.md`.
