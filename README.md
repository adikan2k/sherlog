# Sherlog

**An on-call business analyst agent.** *Sherlock + log: a detective that works
through an investigation log.*

When a business number moves ("orders down 38% this week"), Sherlog investigates
it on its own. It starts with the question every analyst asks first: **is the
number wrong, or is the number right and the business changed?** It checks the
data pipeline, the dashboard's query and the metric's definition before it looks
for a business cause. Then it finds where the change happened, proves the cause
with read-only SQL, and names **the team that owns it**. When the evidence is
weak, it says "I don't know". A person approves every report before it goes out.

## What makes it different

Most analytics agents ask a model to read the data and write an answer. Sherlog
lets the model plan and explain, and lets code decide everything else.

- **Numbers come from code.** The model never produces a figure that reaches the
  report. It writes words around placeholders; code fills in every number.
- **Every claim is re-run.** Before a report is written, an adjudicator executes
  each cited query again and checks the result matches.
- **Code decides what is proven.** The model can propose causes and rule them
  out, but only a passing test can mark a cause as supported. The main test is
  "put it back": restore the segment the cause names, and the metric should
  return to normal. The cause must also start when the data says the change did.
- **Owners are looked up, never guessed.** A catalog file says who owns each
  metric, table, pipeline and dashboard.
- **Read-only, fenced SQL.** The database is opened read-only, and every
  generated query must parse as a single SELECT on allowed tables, with a row
  limit and a timeout.
- **Untrusted text stays data.** Alert text, change-log entries and retrieved
  documents are never treated as instructions.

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

```
alert
  -> did it move?        a noise band built from earlier weeks, with known events left out
  -> is the number ok?   change log, data checks, dashboard vs. definition, definition versions
  -> where did it move?  a segment scan with calibrated tests (band, contribution, share shift)
  -> what could it be?   relevant documents retrieved; the model proposes a few causes
  -> test them           the model calls read-only tools; code runs the required tests
  -> decide              code labels each cause supported or unclear, and re-runs every cited query
  -> who acts?           the cause type and the affected object, looked up in the owners file
  -> report              one page, every number next to its SQL; a person approves, edits or rejects
```

## How it is measured

The agent has to earn its place against simpler methods, scored on the same cases:

- **B0:** a single model call over a weekly table.
- **B1+:** statistics and rules only, no model.
- **Adtributor:** a classical root-cause attribution method from the research literature.

The cases are planted into real data from a seed, so the right answer is known.
They include deliberate traps: mix shifts, red herrings, data glitches, changed
definitions, prompt-injection attempts, and weeks where nothing happened. Each
model-based method runs several times per case, results carry bootstrap
confidence intervals, and a held-out set is kept sealed until the end. Cause
type, location and owner are scored separately, and so is whether every cited
number re-runs to the same value.

## Data

The main dataset is [Olist's Brazilian e-commerce data](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
a real marketplace with real events in it. A second dataset,
[UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (a UK online
retailer), checks that the agent moves to new data by configuration alone. It did, with no
agent code change; how well it scores there is in `docs/EVAL_REPORT.md`.

**What is simulated:** public data has no change log, pipeline log or record of
who owns what. Sherlog generates these reproducibly from a seed, and every
simulated line is marked as such. Causes tied to real-world events are reported
as "consistent with", not "proven".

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
OpenAI models, the MCP Python SDK, pytest and uv.

## More

- `docs/GAMEPLAN.md`: the plan and the reasoning behind it
- `docs/PRIOR_ART.md`: what earlier projects did, and where this one differs
- `docs/DECISIONS.md`: every design decision, with the alternatives considered
- `docs/FAILURES.md`: what went wrong, how it was found, and the fix

## Licence

The code is MIT-licensed; see `LICENSE`. The datasets are not covered by it:
Olist data is CC BY-NC-SA 4.0 and is not committed. See `LICENSE-DATA.md`.
