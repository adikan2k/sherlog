# Sherlog

An on-call business analyst agent. When a business metric moves, it works out
whether the number is wrong or the business changed, finds where it moved,
proves it with SQL, and names the team that owns it. A person approves every
report.

**Status: week 1 of 5. No model yet.** What exists is the deterministic core,
the statistics-only baseline (B1) that the agent will have to beat, and the
first 15 planted test cases.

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

## Data licence

Olist data is CC BY-NC-SA 4.0 and is not committed. See `LICENSE-DATA.md`.
