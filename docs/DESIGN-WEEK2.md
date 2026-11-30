# DESIGN-WEEK2.md — the agent and its guardrails

*Agreed in conversation on Nov 29, 2026, after Week 1 was merged. `docs/GAMEPLAN.md`
section 12 is the scope; `docs/DESIGN.md` still holds for everything this file does not
change. Lines marked **(owner)** were decided by the owner; **(call)** are my proposals,
open to challenge.*

## 1. Intent

Week 1 built B1, the statistics-only baseline, and scored it on 15 planted cases: 7 right,
zero costly errors. All 8 misses were business changes that B1's noise band called normal
(F-001). Week 2 builds the agent that has to beat B1, and the guardrails that make its
answers trustworthy.

Two rules from the start still drive everything:
- The comparison must not flatter the agent, so B1 is made as strong as it honestly can be.
- Numbers come from code. The model plans, chooses tests and explains. Every figure in a
  report comes from a query that code ran and the adjudicator re-ran.

## 2. Goals, non-goals, anti-goals

**Goals (done when):** a first full eval run with bootstrap confidence intervals, with
these four rows on about 31 cases:
- B0, a single prompt;
- B1+, statistics plus the new segment check;
- the agent;
- the agent without the adjudicator, as an ablation.

Each run reports cost, latency and evidence validity.

**Non-goals this week:** retrieval and the document corpus, and the event calendar
(week 3); the held-out set and the second dataset (week 4); Docker, the website and a
larger model (week 5); Langfuse or Phoenix.

**Anti-goals** (it fails if these happen, even if it runs):
- A figure in a report that no query produced, or that does not re-run to the same value.
- The agent beating a weakened B1. Any rule the agent gets from code, B1 gets too.
- A unit test that calls the real OpenAI API.
- A label leaking to the agent through the case files, the database or the change log
  (the Week 1 final review closed three such leaks).

## 3. Constraints

- Everything in `CLAUDE.md` holds: one week at a time, a decision before each module,
  test-first, the explain-back log in `docs/GATES.md`, ask before a dependency or paid
  service, a budget cap per run, every LLM call cached.
- **Dependencies needing the owner's yes:** `langgraph`, `sqlglot`, `openai`, `tenacity`.
  The exact versions are checked with Context7 when each is added. Nothing else.
- **Model (owner to approve):** `gpt-6-luna` for every agent call, at $0.10 input and
  $0.50 output per million tokens on OpenAI's pricing page, read on 2026-11-29.
  Estimate: under $0.01 per investigation; about $3–6 for one full eval (31 cases × 3 runs
  × 2 model rows, plus B0), and $10–25 for the week including retries and development
  runs. `MAX_USD_PER_RUN` stays at $0.15. **(call)**
- Real API calls happen only in eval runs or when the owner asks. Unit tests use a fake
  client.

## 4. Approaches considered, and what was chosen

**When the band says "no real change" but someone raised the alert (owner: B)**
- A. Keep the gate: the agent stops where B1 stops. Ties B1 on all eight misses.
- **B. The alert always opens an investigation.** Code also checks each segment against
  its own history, and B1 gets the same check, so the comparison stays fair.
- C. Fix only the band now (calendar-aware, from week 3).

**Reconcile, dashboard views, dashboard-bug and definition-change cases (owner: keep in week 2)**
- **Keep them:** mostly deterministic code, which B1 can use too, and the breadth no prior
  project covered.
- Move them to week 3: a safer week 2, but week 3 would overflow.

**How the agent tests a hypothesis (owner: C)**
- A. The model writes SQL for every test: flexible, but the riskiest and most costly.
- B. Code tools only: safest, but the SQL guard has almost nothing to guard.
- **C. Code tools first, one guarded SELECT as a fallback.** Verdicts are decided by code
  rules where a rule exists.

**Smaller calls (call):** tracing is a JSONL file per run; Docker moves to week 5.

## 5. The investigation, start to finish

```
alert (metric, week)
 1 baseline     total against its 4-week median and band               (Week 1)
 2 changes      change log, 14 days back                                (Week 1)
 3 validate     four data checks                                        (Week 1)
 4 reconcile    dashboard number against the official definition        NEW, code
 5 scan         every segment against its own history                   NEW, code
 6 attribute    Adtributor ranking, mix against within; always runs     changed
 ---------------- B1+ stops here and classifies by rules -------------------
 7 hypothesize  model proposes up to 5 causes, each with a test plan     NEW, model
 8 test loop    model calls code tools; one guarded SELECT if none fits NEW, model + code
 9 adjudicate   re-run every cited query; coverage; confidence; abstain NEW, code
10 classify     model proposes cause type and object; code checks it    NEW, model + code
11 route        owners.yaml lookup                                      (Week 1)
12 draft        model writes the words; code fills in every number      NEW, model + code
13 approve      pause for a person: approve, edit or reject            NEW
14 deliver      write the report file (mock Slack) and the saved run    NEW
```

Stages 1–6 and 11 are shared by B1+ and the agent, so any difference in scores comes
from stages 7–10 and 12. Steps 1–6 always all run. Nothing stops early, though a failed
data check still decides the cause type in classify.

### 5.1 Stage 5: the segment scan (new; B1+ uses it too)

- For each dimension of the metric, one query gives every segment's weekly value for the
  24 weeks before the alert and the alert week.
- Each segment holding at least 5% of the metric in its baseline weeks is judged with the
  same rule as the total (`judge_week`: 4-week median, band of ±3 spreads from up to
  20 weeks).
- The result is a list of segment findings (dimension, segment, value, baseline, change,
  band, distance), sorted by distance, plus the evidence query.
- **(call)** Ratio metrics are scanned on each segment's own rate, so a mix shift shows up
  as "no segment moved" while the total did.

### 5.2 Stage 4: reconcile (new; B1+ uses it too)

- Each metric gets a dashboard query in `dashboards/<dataset>/<metric>.sql`: the saved
  query a BI dashboard would run, producing one value per week. It is **simulated**, and
  says so. On the untouched data each one returns exactly what the official definition
  returns.
- Reconcile computes the alert week and the four baseline weeks both ways. It flags a
  mismatch when the alert week's gap between the two is more than 1% of the official
  value and larger than in any baseline week. **(call)**
- A dashboard-bug case edits its case's copy of that dashboard query. The alert in such a
  case comes from the dashboard number, and the baseline stage still judges the official
  number. The record keeps both.

### 5.3 Versioned metric definitions (new)

- A metric in `metrics.yaml` may carry a list of versions, each with its own
  `valid_from` and the fields that change (numerator, denominator, filter).
- `weekly_series` uses, for each week, the version in force on that week's Monday, and
  the evidence records which version produced each week.
- A definition-change case adds a version to its case's copy of `metrics.yaml`, plus a
  `definition_change` change-log entry. The number steps up or down at the change while
  the data itself does not change.
- Code detects a definition change as "a new version took effect during the alert week or
  its baseline weeks". It is a fact handed to classify, not a guess.

### 5.4 Case worlds carry config, not only data (new)

- A built case folder now holds a copy of the dataset's `semantic/` and `dashboards/`
  files, with the template's patch applied, next to the case database and context.
- Runs load their config from the built case folder, never from the repository.
- The cache key (Week 1 final review) already covers config; the patch is part of the
  recipe.

### 5.5 B1+ classify rules (code; replaces Week 1's four rules)

In order; the first that applies decides:
1. a data check failed → pipeline / data bug, on that table;
2. reconcile flagged a mismatch → dashboard logic bug, on that dashboard;
3. a new metric version took effect in the window → definition change, on that metric;
4. too little history for the total and for every segment → cannot judge;
5. the total, or any segment, is outside its own band → internal business change, at the
   most distant segment (or the top-ranked one if only the total moved);
6. otherwise → no real change.

Routing for the new types is a lookup: a dashboard bug goes to the dashboard's owner (a
new `dashboards:` section in `owners.yaml`); a definition change goes to the metric's
owner.

## 6. The agent's model steps

### 6.1 The LLM client

- One thin wrapper over the `openai` SDK. Inputs and outputs are Pydantic models, using
  the API's structured outputs.
- **Cache:** an on-disk cache of every call, keyed by model, messages, schema and run
  number (so 3 runs are real repeats, D-011).
- **Retries:** `tenacity` backoff with jitter on rate limits and timeouts.
- **Cost:** computed from the usage the API returns, at the prices in a config file (not
  from memory). The run stops cleanly with "budget reached" when the next call would pass
  `MAX_USD_PER_RUN`.
- Tests inject a fake client that returns scripted replies. No network in unit tests.

### 6.2 What the model sees

- Stages 1–6 as a compact summary: the band verdict, failed checks, reconcile result,
  definition versions, the top segment findings, the top ranked segments, the mechanism,
  and the change-log hits.
- The tool list and the schema (tables, views, columns).
- Retrieved text and change-log summaries go in quoted as data, never as instructions
  (CLAUDE.md: untrusted text).

### 6.3 Hypothesize

The model returns up to 5 hypotheses. Each has: a cause type, an object (segment, table,
dashboard or metric), a one-line claim, and a test plan naming the tools it will use.

### 6.4 The test loop and its tools

About eight code tools. Each returns numbers, the SQL that produced them, and an evidence
id:

| Tool | What it returns |
|---|---|
| `segment_history(metric, dimension, segment)` | the segment's weekly series and its band verdict |
| `compare_weeks(metric, dimension, segment, weeks)` | the segment in chosen weeks side by side |
| `timing(metric, dimension?, segment?)` | the first day of the alert week the drop shows (daily values) |
| `mix_within(metric, dimension)` | the mix and within parts per segment |
| `data_checks(table)` | the four checks on one table |
| `reconcile(metric)` | dashboard against definition, by week |
| `definition_versions(metric)` | versions and their dates |
| `changelog(object?, days)` | change-log entries |
| `run_sql(select)` | **fallback only**: one SELECT, guarded |

**The SQL guard (`sqlglot`):** one statement; SELECT only (no DDL, DML, PRAGMA, ATTACH,
COPY, or table functions that read files); tables limited to the configured views and
tables; a LIMIT added if missing (1,000 at most); a 5-second timeout; run on the
read-only connection. A rejected query is logged with its reason.

**Verdicts:** the model asks for tests and labels each hypothesis supported, ruled out or
unclear, citing evidence ids. Code then applies hard rules over the cited evidence and
overrides the label when a rule fails **(call)**:
- a business-change hypothesis needs its segment outside its own band, or explaining at
  least 30% of the change;
- a data-bug hypothesis needs a failed data check;
- a timing claim needs the change to start within 2 days of the claimed date.

**Budgets:** 12 steps, 15 tool calls (of which at most 3 `run_sql`), the dollar cap, and
120 seconds. A repeated identical call counts as a step and is refused. When a budget runs
out, the agent goes straight to adjudication.

### 6.5 Adjudicate (code)

- **Re-run** every evidence query cited by a supported hypothesis, and compare with the
  recorded numbers (exact for counts, 1e-9 relative for others). Evidence validity = share
  that match. Anything below 100% blocks the report and is logged as a failure.
- **Coverage:** the top 3 segment findings must each be cited by some hypothesis, or
  dismissed by name.
- **Confidence (computed, not asked):** high, medium or low, from code-checkable facts:
  distance outside the band, share explained, whether the timing fits, how many hypotheses
  survived, and whether the re-runs match.
- **Abstain** on low confidence: the report says "I don't know" and names two candidate
  owners with what each should check (gameplan section 4).

### 6.6 Classify, route, draft

- The model proposes the cause type and the object. Code checks it against the facts and
  overrides:
  - "data bug" needs a failed check;
  - "dashboard bug" needs a reconcile mismatch;
  - "definition change" needs a new version in the window;
  - "no real change" is not allowed when a segment is outside its band.

  Routing is the Week 1 lookup.
- **Draft:** the model writes the sentences with placeholders such as `{ev:7.change}`.
  Code fills in every number from the evidence. A draft containing a digit that no
  placeholder produced is rejected.

### 6.7 Approve and deliver

- LangGraph pauses before delivery. A CLI command shows the draft and takes approve, edit
  (with a corrected cause type, object or owner, and a reason) or reject (with a reason).
  The run resumes from its checkpoint.
- **Delivery** writes the report into `runs/<dataset>/outbox/<owner>/` (the mock Slack
  channel, simulated) and saves the run.
- **Correction loop:** an edit or rejection writes `evals/cases/from_review/<run>.yaml`
  with `status: needs_label_confirmation`. It joins the test set only after a person
  confirms its label.

### 6.8 Graph wiring

- LangGraph runs stages 1–14 as nodes over the same stage functions as B1+ (D-014). A
  test proves the graph and B1+'s runner give the same record through stage 6.
- If wiring costs more than a day, fall back to a plain loop with a saved-file checkpoint
  (D-003).

## 7. Baselines and scoring

| Row | What it is |
|---|---|
| B0 | One model call. It sees the schema, a weekly summary table (total and per segment, alert week and 4 before) and the alert. It returns cause type and object; code routes. Its numbers are not re-run (it is the "trust the model" baseline). |
| B1+ | Stages 1–6, then the rules in 5.5. Runs once per case. |
| Agent | All stages. |
| Agent without adjudicator | Ablation: stage 9 skipped, and unverified numbers allowed. |

B2 (the agent without retrieval) waits for week 3, when retrieval exists.

**New scores, added to Week 1's:**
- abstention (correct "I don't know" against giving up on an answerable case);
- evidence validity;
- cost per investigation;
- latency (median and p95);
- steps and SQL count.

**Statistics:** model rows run 3 times per case; B1+ once. Bootstrap 95% intervals over
cases (2,000 resamples), and a paired comparison of the agent against B1+ and B0. Only
differences that clear the interval are claimed.

## 8. Cases for week 2: from 15 to about 31

| Template | New? | Count | Planted change | Right answer |
|---|---|---|---|---|
| segment drop | — | 5 | as Week 1 | business change |
| two-dimension drop | — | 3 (+1) | | business change |
| mix shift | — | 4 (+1) | | business change, mix |
| two causes at once | new | 3 | two segment drops in different dimensions, same week | business change; both segments |
| missing day, duplicate, ×100 | — | 3 | | data bug |
| partial day | new | 1 | the second half of one day not loaded | data bug, new check: time of day |
| timezone shift | new | 1 | a few hours of every day booked on the next day | data bug, new check: time of day |
| type truncation | new | 1 | prices cut to whole reais | data bug, new check: precision |
| dropped filter | new | 1 | the dashboard counts cancelled orders | dashboard bug |
| double-counting join | new | 1 | the dashboard joins items without grouping | dashboard bug |
| wrong date column | new | 1 | the dashboard dates orders by delivery date | dashboard bug (dropped this week if no draw is material; see 11.2) |
| freight excluded | new | 1 | revenue v2 drops freight (−14%) | definition change |
| counting rule changed | new | 1 | orders v2 counts items, not orders (+14%) | definition change |
| currency changed | new | 1 | revenue v2 reported in US dollars at a fixed rate | definition change |
| nothing happened | — | 4 (+2) | | no real change |

That is about 31. Every new template follows the Week 1 contract and self-check
(material, not chosen by any detector), and leaves no clues (Week 1 final review). For
the data-bug templates, whether a change-log entry is written stays a parameter. Cases
with the entry missing are a week-3 trap.

## 9. Left to the builder

Module and function names within the gameplan's layout; the prompt wording; the exact
compact summary format; the tool argument names; the CLI flag names; the cache file
format; the JSONL trace fields beyond node, inputs summary, outputs summary, tokens, cost
and milliseconds.


## 10. Settled after the builder check (my calls; check these)

A fresh reviewer read this design as a builder would and asked eight questions. Each is
settled here, following decisions already on record wherever one exists.

### 10.1 Two new data checks, so every planted data bug is catchable
- **Time of day:** for each day of the alert week, the share of rows loaded in each
  six-hour block, against the same weekday in the four weeks before. It catches a partial
  day (the afternoon block empties) and a timezone shift (rows move into the night
  block). On Olist about 5% of orders fall between midnight and 6am.
- **Precision:** for each numeric column, the share of values with a fractional part,
  against the four weeks before. It catches truncation; on Olist 71% of prices have cents.
- Both thresholds are fixed before any case exists and checked by the same clean-data
  backtest as D-018 and D-023 (each check must flag at most 10% of clean weeks). They are
  never tuned on cases. Validate grows from four checks to six; the scorer's
  `where_check` kinds grow to match.

### 10.2 Materiality for the new templates
- **Data bugs** keep Week 1's rule: `verify` alone. The data check must catch them,
  whatever they do to the total.
- **Dashboard bugs and definition changes:** the reported number must differ from the
  correct one by at least 10% in the alert week. For a dashboard bug that is the dashboard
  against the official definition; for a definition change, the new version against the
  old.
- Measured on the data: freight is 14.2% of revenue (freight excluded: −14%); there are
  1.14 items per order (counting items: +14%). "Orders also excludes invoiced" would move
  the number only 0.3%, so it is replaced by "counts items, not orders".
- The wrong-date-column bug may not reach 10% at a weekly grain. It is tried with the
  delivery date; if no draw passes in 21 tries, it is dropped for this week and logged,
  as the two-dimension cells were in Week 1.

### 10.3 Every row returns one structured answer, and the scorer reads only that
- Each row (B0, B1+, the agent, the ablation) ends with an `answer`:
  - a cause type, or none to abstain;
  - an object (a table, dashboard or metric) where the type has one;
  - up to three (dimension, segment) pairs in order;
  - a cause id from `semantic/causes.yaml` (10.4);
  - a mechanism for a ratio metric;
  - the owners from routing.
- The scorer reads only the `answer`, never `attribution.ranked`, so rows no longer tie by
  construction.
- **B1+'s pairs:** segment-scan findings outside their band, by distance; then the
  Adtributor ranking, without repeats.
- **The agent's pairs:** its supported business hypotheses, by computed confidence.
- **B0's pairs:** what it returns (up to three).
- **Where for the new types:** a dashboard bug is right when the object is the planted
  dashboard. A definition change is right when the object is the metric. Labels gain
  `where_object` for both.

### 10.4 "Why" and the false-cause rate are scored from this week
- DESIGN 5.1 already says so. The agent and B0 choose a cause id from a fixed list:
  `semantic/causes.yaml`, which grows to cover the 12 new templates (for example
  `partial_load`, `dropped_filter`, `freight_excluded`) plus `unknown` and `none`.
- **Scoring is code, not a judge:** the cause id matches the label, or it doesn't.
- **False cause:** the label's cause is `unknown`, but the answer names a specific cause
  with high or medium confidence. Reported as a rate. B1+ always answers `unknown` for a
  business change and is not scored on why, as before.

### 10.5 Abstention
- Abstaining means answering with no cause type. B1+'s "cannot judge" counts as one.
- An abstention is wrong on cause, where and owner (its two candidate owners never count,
  D-026). It is also tallied apart as "gave up on an answerable case", since every week-2
  case is answerable. Cases where the right answer is "no clear cause" arrive with the
  week-3 traps.
- "Located at São Paulo, cause unknown" is an answer, not an abstention.
- The confidence thresholds are set on these same development cases this week, which is
  stated on the scoreboard. The held-out run in week 4 is the honest check.

### 10.6 What the no-adjudicator ablation removes
- Everything in stages 9 and 10's code checks: the re-run, the coverage rule, the verdict
  hard rules, the classify overrides and abstention. The model also writes its own
  numbers in the draft, because the placeholder rule is part of the adjudicator.
- **Evidence validity for rows that write their own numbers** (the ablation and B0): the
  scorer pulls every number out of the answer's text and checks each against the results
  of the evidence queries and the summary the row was given (to the shown precision). Its
  share of matches is the row's evidence validity.

### 10.7 The segment scan gets a clean-data backtest before it is used
- Many segments mean many chances for one to cross its band by luck. So before B1+'s
  rule 5 uses the scan, the scan runs over every clean week (as in D-023).
- A segment finding counts only if it is outside its band **and** its change is at least
  2% of the total's baseline value, so a tiny segment's noise can't raise an alarm.
- If B1+'s rule 5 then flags more than 10% of clean weeks, the scan's 5% share floor,
  its 2% floor and its band width may move once, from that backtest only, with the reason
  written down. Only after that are cases scored, so the quiet-week controls cannot be
  tuned against.

### 10.8 Which numbers the dashboard cases' stages use
- Stages 1, 5 and 6 and the segment tools always use the official definition, because it
  is the truth about the business. Reconcile and a `dashboard_series` tool show the
  dashboard's own numbers.
- In a dashboard-bug case the official numbers don't move, so the scan finds nothing and
  B1+'s rule 2 (a reconcile mismatch) decides before rule 5.

## 11. Open, needing the owner

- Approve the model, `gpt-6-luna`, and the four dependencies: `langgraph`, `sqlglot`,
  `openai`, `tenacity` (section 3).
