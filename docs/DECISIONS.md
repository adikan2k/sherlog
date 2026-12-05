# DECISIONS.md

One entry per decision, written before the code. Format: Decision, Why,
Alternatives, Revisit if. Entries D-001 to D-010 come from the planning phase
(Nov 29, 2026). They were challenged in the design conversation the same day:
D-003, D-004, D-006 and D-010 carry amendments, and D-011 to D-014 are new.
`docs/DESIGN.md` has the detail.

## D-001 Real base data: Olist
- **Decision:** Olist Brazilian E-Commerce (about 99,000 orders, 2017–2018) is the base dataset.
- **Why:** real mess (seasonality, gaps, a fading tail) and real events with publicly known causes (Black Friday 2017, the May 2018 truckers' strike).
- **Alternatives:** fully synthetic data (what one prior project did; proves less).
- **Revisit if:** the real events turn out not to be reproducible in week 1.

## D-002 Numbers come from code; an adjudicator re-runs every query
- **Decision:** the model never produces a figure. Code computes, and a final step re-executes each cited query and compares.
- **Why:** a 2026 study of root-cause agents found misread results in about 71% of runs across models, and concluded prompt changes alone don't fix it.
- **Alternatives:** trust the model's reading of query results (the single-prompt baseline we compare against).
- **Revisit if:** never, for anything that reaches a report.

## D-003 LangGraph for orchestration
- **Amended 2026-11-29 (week 2, D-037):** built as planned, with LangGraph's in-memory checkpointer only. The approval pause lives inside one process, and the SQLite checkpointer (a fifth dependency) is not used.
- **Decision:** the investigation is a LangGraph state graph.
- **Why:** explicit state, bounded loops, a pause for human approval, checkpoints for replay and resume.
- **Alternatives:** a plain Python loop (about 300 lines; would work, but pause/resume and replay would be hand-built).
- **Revisit if:** the graph adds more friction than the checkpointing saves.
- **Amended 2026-11-29 (see D-014):** LangGraph arrives in week 2 as wiring over plain stage functions, not as the skeleton from day one. If the wiring costs more than a day, fall back to a plain loop with a saved-file checkpoint and log it.

## D-004 DuckDB, opened read-only
- **Decision:** DuckDB file per case, read-only connection.
- **Why:** no server; read-only is enforced by the connection, not by a prompt; one database file per planted case is trivial.
- **Alternatives:** Postgres (more ops, no added story).
- **Revisit if:** concurrency needs outgrow a file database.
- **Amended 2026-11-29 (see D-012):** still DuckDB and still read-only, but a case is a recipe and its database is rebuilt on demand, not kept as a file per case.

## D-005 YAML for metric definitions and ownership
- **Decision:** `semantic/metrics.yaml` (versioned definitions) and `context/owners.yaml`.
- **Why:** versioned definitions make the "definition changed" cases possible; routing becomes a testable lookup.
- **Alternatives:** dbt MetricFlow, a data catalog (the production path; too heavy for five weeks).
- **Revisit if:** a second dataset's config becomes painful to write by hand.

## D-006 Retrieval: SQLite FTS5 + small embeddings, fused; no vector database
- **Decision:** keyword search and embedding search combined by rank fusion, with validity-date filters.
- **Why:** the corpus is small (about 60–150 docs); exact metric and column names matter, which keyword search handles best.
- **Alternatives:** Qdrant or pgvector (unneeded at this size).
- **Revisit if:** recall@5 on the labeled queries is poor.
- **Amended 2026-11-29:** keyword search is built first. Embeddings are added in week 3 only as a measured comparison; if they do not beat keyword on recall@5, keyword ships and the report says so. Why: the corpus and the queries are both written by us, so the fused version should have to earn its dependency.

## D-007 Small model by default
- **Decision:** a small OpenAI model for all agent calls; a larger one only in one final comparison run.
- **Why:** budget; and it yields a measured answer to "is the bigger model worth it?"
- **Revisit if:** false-cause rate with the small model is above target.

## D-008 Public demo replays saved runs
- **Decision:** the Vercel site replays recorded investigations; fresh runs happen locally.
- **Why:** it cannot go down, costs nothing per visitor, exposes no key. A comparable project's live demo was reported down for a month.
- **Alternatives:** a capped "run it live" button with a hosted backend (optional later).

## D-009 Custom pytest eval harness
- **Decision:** write the scorers ourselves.
- **Why:** scoring is structured (right segment, right cause type, right owner, numbers re-run), which generic RAG eval libraries don't cover.
- **Alternatives:** DeepEval, promptfoo, Ragas (possible later for the report-readability judge only).

## D-010 Second dataset is config-only
- **Decision:** UCI Online Retail is run with new config files and zero agent code changes, once, after Olist work is frozen.
- **Why:** it is the honest test of "does it work on data it wasn't built on?"
- **Revisit if:** never; forced code changes get logged as failures instead.
- **Consequence for Week 1 (2026-11-29):** no Olist table or column name may appear in agent code. Tables, join paths and date columns live in `semantic/metrics.yaml`.

## D-011 Score "where" and "why" separately; B1 is the full no-model pipeline
- **Decision:** every case is labeled with cause type, owner, where (segment, or table for a data bug), mechanism and why. B1 is change-log lookup, validation, attribution, rule-based classify and owner lookup. B1 is scored on cause type, where and owner, and gets no "why" score by construction.
- **Why:** B1 already solves most planted cases, so one "root-cause accuracy" number would be either a tie or rigged. Splitting it shows exactly which categories the model earns its cost in.
- **Alternatives:** make cases harder until statistics fails (looks like building cases to flatter the agent); give B1 rules for "why" too (more convincing, about two more days; a calendar rule may follow in week 3).
- **Revisit if:** the model adds nothing on "why" either.

## D-012 Cases are seeded recipes; held-out comes from a separate seed
- **Decision:** one template per case type; a seed draws the week, segment and size; a case is a small YAML file and its database is rebuilt on demand. Held-out cases are generated from a different seed at the week-4 freeze into a folder nobody opens. Each built case checks in code that its planted change is really there.
- **Why:** hand-written held-out cases are not unseen by the person who wrote them. Recipes also avoid a few GB of database copies and let the second dataset reuse the templates through config.
- **Alternatives:** hand-written cases with a file each (the original plan); the owner hand-writing the held-out set privately.
- **Limit:** held-out cases are new instances of known case types, not new types. The second dataset covers new ground.
- **Revisit if:** the templates cannot express a case type we need.

## D-013 "The number moved" means outside a noise band on trailing weeks
- **Decision:** baseline is the median of the four weeks before the alert week. Normal swing is the same comparison over the previous 12 to 20 weeks: median, plus or minus three robust spreads. Inside the band is "no real change."
- **Why:** it gives "nothing happened" and "I don't know" a computed basis, and it can be explained in two sentences. Median-based so one odd week cannot distort it.
- **Alternatives:** previous week only (no measure of noise); a forecasting model (a dependency, and hard to explain).
- **Limits:** no verdict in the first 16 or so weeks of data; two odd weeks in four still distort the baseline; a change in growth rate takes a few months to wash through.
- **Revisit if:** the Week 1 backtest flags more than about 10% of ordinary clean weeks. Then add a trend adjustment and log it in `FAILURES.md`.

## D-014 Plain stage functions first
- **Decision:** each stage is an ordinary function that takes the investigation record (a Pydantic object) and returns it with findings added. Week 1 chains them in a short runner, which is B1 and the command line.
- **Why:** the day-3 target carries no framework risk; B1 and the agent share the same deterministic code, so the only difference between them is the model; and D-003 becomes cheap to reverse.
- **Alternatives:** LangGraph from day one; no LangGraph at all.
- **Revisit if:** keeping the runner and the graph in agreement becomes a burden.

## D-015 Project scaffolding: no build step, a toy dataset for tests, heavy files outside OneDrive
- **Decision:** three things.
  1. The code is plain folders (`agent/`, `evals/`) run with `python -m`. There is no build backend and nothing is installed as a package.
  2. Unit tests run on a small made-up dataset (`tests/toy.py`: one `sales` table, three regions, two channels) whose table and column names differ from Olist's.
  3. The virtual environment and the DuckDB files live under `%LOCALAPPDATA%\sherlog`, set by two environment variables in `scripts/dev-env.ps1` for the current PowerShell session only.
- **Why:** (1) fewer moving parts to explain. (2) tests need no Olist files, so they run anywhere, and code that passes on a different schema is proven config-driven in week 1 instead of week 4. (3) OneDrive syncs and locks files that change during a test run; session-only because setting uv's variable for the whole account would redirect every other uv project.
- **Alternatives:** an installable package with a `sherlog` command (nicer to type, more to explain); testing on a slice of Olist (cannot be committed under its license, and would hide Olist-specific code); moving the whole repository out of OneDrive (the owner chose to keep the code where it is).
- **Revisit if:** typing `python -m agent.cli` becomes a nuisance, or the toy dataset stops catching what real data catches.

## D-016 A dataset is two YAML files; a metric is a numerator and a denominator over a view
- **Decision:** each dataset has a folder with two files.
  - `dataset.yaml` lists the raw files and the tables they load into, named SQL views (one row per fact, with every dimension as a column), the pipelines (for each: its table, and a query that returns the table's rows with a `load_date`), and the first and last full weeks of data.
  - `metrics.yaml` lists the metrics. Each names a view, a date column, a numerator aggregate (such as `COUNT(*)`), an optional denominator, an optional filter, the dimensions it may be cut by, and the tables it depends on.
  - The loader checks every raw file is present, builds the database in a temporary file, verifies row counts and primary keys, creates the views, and only then replaces the real database.
- **Why:** the code never names a table or column, so a second dataset needs new YAML and no new code (D-010). Putting the joins in one view per grain means every metric and every dimension reads the same rows, which is what makes segments add up to the total.
- **Alternatives:** a hand-written SQL file per metric (repeats the joins, and nothing guarantees segments add up); dbt MetricFlow (the production answer, too heavy here, see D-005).
- **Revisit if:** a metric turns up that cannot be written as one aggregate over another.

## D-017 The simulated company context
- **Decision:** three simulated files stand in for what a real company would have.
  - `owners.yaml` maps every metric, table, pipeline and dimension (one business area each) to a team. It is hand-written and committed.
  - The change log holds one entry per line: a deploy, schema change, definition note or dashboard edit, with its date, the object it touched and the team. Eighty background entries are generated from a fixed seed and committed. A planted case adds its own entries on top.
  - The pipeline run log holds one row per pipeline per day: status, rows loaded, start and finish times. It is never committed. It is generated from whichever database is being investigated, so a case that removes rows shows fewer rows loaded, as a real log would. A data-bug case then edits its own log rows (a failed run, a doubled count).
- **Why:** Olist has none of this, and routing and the data checks need it. Eighty unrelated entries make "something changed near the date" worthless as proof on its own, which is the trap a real change log sets. Building the pipeline log from the case's own database means a planted business change cannot be told from a data bug just by comparing the log with the table.
- **Alternatives:** a hand-written change log (small and convenient for the agent); a pipeline log built once from the untouched data (it would disagree with every planted case's tables).
- **Revisit if:** the background entries turn out to be too easy to tell apart from planted ones.

## D-018 Four data checks, with fixed starting thresholds
- **Decision:** before any business explanation, four checks run on the tables and pipelines the metric depends on, for the alert week:
  1. **Pipeline log:** every day has a run, and every run succeeded.
  2. **Completeness:** no day is empty or nearly empty. A day fails when it has under 20% of its expected rows. Expected is the median of the same weekday in the four weeks before. Days expecting fewer than 20 rows are not judged.
  3. **Duplicates:** no primary-key value appears twice among the rows loaded that week.
  4. **Units:** for each numeric column, no day's median is 10 times larger or smaller than the median of the four weeks before.
- **Why:** these are the checks that catch the three Week 1 data bugs (a missing day, a duplicate load, a ×100 unit change) and they need no change-log entry, so they still work when nobody wrote the change down. The completeness threshold is set for whole-day gaps, so a business dip in one region (a segment-sized drop) passes. Units are judged per day because a unit change can start mid-week.
- **Alternatives:** statistical tests on every column (more to explain, more false alarms); a data-quality library such as Great Expectations (a dependency, and more than four checks need).
- **Thresholds:** 0.2, 20 and 10 are starting values chosen before any case exists. They may move once, from the Task 11 backtest on clean data, with the reason written here. Never from case labels.
- **Revisit if:** the backtest shows these checks failing on clean weeks.

## D-019 Adtributor-style ranking for counts and sums
- **Decision:** to find *where* a count or sum moved, use the Adtributor method (Bhagwan et al., NSDI 2014). For each dimension:
  1. compare each segment's expected value (forecast) with its actual value;
  2. score each segment's *surprise*, the Jensen-Shannon term for how far its share of the total moved;
  3. walk the segments from most to least surprising, keeping those that explain at least 10% of the total change (TEEP), until the kept ones explain 67% (TEP).

  A dimension that reaches 67% "qualifies". Dimensions are ranked qualified first, then by the total surprise of their kept segments. The output is one flat list of (dimension, segment) pairs.
- **Thresholds:** TEEP = 10% and TEP = 67%. The paper's own worked example uses them ("if TEEP is 10% and TEP is 67%, we can have at most 7 elements"), confirmed from the paper's text on 2026-11-29.
- **Forecast:** a segment's mean over the four baseline weeks. The mean, not the median, so the segments' forecasts add up to the total's. The headline verdict still uses the median (D-013); if the two point different ways, the record says so.
- **Why:** fast, deterministic, explainable in a few lines, and well studied. It is also the baseline the agent must beat (PRIOR_ART.md).
- **Alternatives:** Shapley-value attribution, as one prior project used (fairer for interactions, much harder to explain line by line); a plain "largest absolute drop" ranking (fooled by big segments that only moved with the total).
- **Known limit:** it assumes the cause sits in one dimension. Two-dimension cases are expected to expose that.
- **Revisit if:** B1 misses most single-segment cases.

## D-020 Rule-based cause type and owner lookup for B1
- **Decision:** B1 decides the cause type with four rules, in order:
  1. a data check failed → pipeline / data bug, on that check's table;
  2. too little history → no cause type;
  3. inside the band → no real change;
  4. otherwise → internal business change.

  Routing is a lookup in `owners.yaml`:
  - a data bug goes to the owner of the pipeline a change-log entry names for that table, or else to the table's owner;
  - a business change goes to the owner of the top-ranked segment's dimension, plus a second owner when the next dimension's surprise is at least 80% of the first's;
  - no real change goes to nobody.

  A name missing from the file routes to `unowned`, and the reason says which name was missing.
- **Why:** owner routing must be a lookup, never a guess (CLAUDE.md). B1 is scored on cause type and owner (D-011), so it needs both. A change-log entry alone never makes a data bug, because the log is full of harmless entries (D-017).
- **Known limits, shown on the scoreboard:** B1 cannot tell an internal business change from an external event (no event calendar until week 3). It has no rules for definition changes or dashboard bugs (week 2).
- **Alternatives:** a learned classifier (no training data, and nothing to explain).
- **Revisit if:** week 2 adds the reconcile step and the definition-change cases.

## D-021 One record feeds both the printed report and the saved run
- **Decision:** `agent/runner.py` passes the investigation record through the six stages in a fixed order (baseline, changes, validate, attribute, classify, route). `agent/report.py` turns the finished record into a one-page text report and saves the same record as JSON. The report only formats values already in the record; it computes nothing.
- **Why:** every number a reader sees is then a field in the saved file, next to the SQL that produced it, which is what the week-2 adjudicator and the replay website need. The runner is plain Python, so B1 needs no framework (D-014).
- **Alternatives:** stages printing as they go (numbers on screen with no record behind them); a templating library for the report (a dependency for one page of text).
- **Revisit if:** the report needs anything the record does not hold; then the record grows, not the report.

## D-022 How a planted case is made: templates, recipes and a build cache
- **Decision:**
  - **A template** is a small module with three functions:
    - `draw` picks a case's parameters from a seeded random generator: the metric, the week, the segment, the size;
    - `apply` makes that change to a copy of the database, and returns the case's labels plus any change-log entries or pipeline-log edits it needs;
    - `verify` proves in code that the change is really there.
  - **A case** is a small YAML file: template, seed, alert, parameters, labels.
  - **The builder** copies the base database, runs `apply`, checks the labels it returns equal the case file's, writes the simulated context, and caches the result in a folder named by a hash of the recipe and the base data's fingerprint. A finished build is marked by a `DONE` file written last, so an interrupted build is redone.
  - **Facts are removed whole.** For Olist a fact is an order, with its items and payments. What "a fact" is lives in `evals/datasets/<dataset>.yaml`, not in code.
- **Why:** labels come from the same parameters that made the change, so a label cannot drift from its case. Seeds make every case rebuildable exactly. The cache means a case is built once, and deleting the cache folder loses nothing.
- **Alternatives:** hand-written SQL per case (fifteen one-off scripts, no reuse for held-out or the second dataset); storing the case databases (a few GB inside OneDrive, D-012).
- **Revisit if:** a case type cannot be expressed as one change to a copy of the base data.

## D-023 Measuring the detector on clean data, and checking the real events once
- **Decision:**
  - **Backtest.** Run the band and the four data checks over every week of the untouched data, for every metric. A week is *flagged* if the band says it moved or any check fails. The false-alarm rate is the share of ordinary judgeable weeks flagged, split into the growth period (2017) and the plateau (2018). Weeks inside a known real-event window are listed separately with their verdict and left out of the rate.
  - **Trigger.** If a metric's rate is clearly above 10%, find out which part flags it. A validation threshold may be moved once, with the reason in D-018. If the band is the cause, consider a trend adjustment and log it in `FAILURES.md`.
  - **Real events.** Compute each figure the gameplan quotes once, with our own metric definitions, and record what we get. Within 10% of the quoted figure counts as reproduced; otherwise the gameplan is corrected to our figure. No trying filters until a number matches.
- **Why:** this is a free, honest measure of the detector before any case is scored, and the only place its constants may be tuned (D-013). The backtest measures false alarms, not misses, so the real-event check is the measure of misses.
- **Alternatives:** tuning the band on planted cases (that is tuning to the test); matching the quoted figures by adjusting filters (that proves nothing).
- **Revisit if:** a real event is invisible in the raw figures themselves; then D-001 (the choice of dataset) is in question.

## D-024 Ratio metrics: split the change into mix and within
- **Decision:** for a rate such as the late-delivery rate, split each dimension's change into two parts per segment.
  - *Within:* the segment's own rate moved, weighted by its share now: w1 × (r1 − r0).
  - *Mix:* the segment's share of the denominator moved: (w1 − w0) × (r0 − R0).

  The parts of all segments add up exactly to the overall change. A segment's explained share is its two parts over the total change. Its surprise adds the numerator's and the denominator's share shifts, as the Adtributor paper does for derived measures. The same walk and thresholds as D-019 pick the segments. The case's mechanism is "mix" when the mix parts outweigh the within parts in the top-ranked dimension.
- **Why:** a mix shift is the classic trap. The overall rate moves although no segment's own rate did, and blaming a segment would be wrong. The split says which kind of move it is, in code, before anyone tells a story.
- **Alternatives:** Adtributor's own formula for derived measures (it ranks segments but does not say mix or within); a full shift-share or Oaxaca decomposition (more terms to explain, same answer here).
- **Revisit if:** mix-shift cases come back as "within" because the four baseline weeks are too noisy.

## D-025 A planted case must be material, not detectable by B1
- **Decision:** the generator's self-check no longer asks B1's noise band whether a planted business change is visible. It asks whether the change is *material*: the week's total moves at least 10% against the untouched data. For a mix shift, the overall rate must move more than the tolerance while each planted segment's own rate stays within it. Data bugs must make their table's data measurably wrong. "Nothing happened" cases must still be quiet.
- **Why:** under the old rule (DESIGN 5.2, my own call), the detector being evaluated decided which cases existed. The first generation run showed the result: 8 of 9 segment drops landed on credit card (77% of orders), the only segment big enough to clear the band. Two-dimension and mix-shift cases could not be made at all. B1 would have scored near-perfect on a set built for it, which is the anti-goal "a comparison that flatters one side". Materiality is a business threshold that every detector, B1 or agent, is judged against.
- **Alternatives:** keep the band rule and accept a credit-card-only case set (a meaningless scoreboard); lower the band's threshold (tuning the detector to make cases, which D-013 forbids).
- **Consequence:** some planted cases now fall inside B1's band, and B1 will call them "no real change". That is a B1 miss, counted on the scoreboard. It is what F-001 predicts.
- **Revisit if:** the owner prefers the original rule; regenerating with it takes one command.

## D-026 How a B1 run is scored against a case
- **Decision:** each case is scored on these columns.
  - **Cause type:** exact match with the label.
  - **Where, top 1 / top 3**, for a business change: the first ranked pair is a labelled pair, or every labelled pair is among the first three. For a mix-shift label, both also need the mechanism "mix". For a data bug: the classified table is the labelled table and a check of the labelled kind failed. For "nothing happened": the cause type is right and nothing is ranked.
  - **Correlated miss:** the first ranked pair is not planted but is in the label's correlated list. Counted in its own column, never credited.
  - **Owner:** the first-named owner is in the label (or nobody, when the label is nobody). Naming two owners is counted separately and never raises the score.
  - **Costly errors:** a data bug reported as a business change or as no change; a business change reported as a data bug.

  Week 1 reports counts per template and in total, without percentages or intervals. Three fixed notes say what B1 cannot do by construction.
- **Why:** structured scoring is the point of the project (PRIOR_ART.md), and every rule here can be checked by code, so there is no judge to validate (evals-skills: code checks for objective failures).
- **Alternatives:** keyword matching on the report text (what a prior project did, and called crude); one accuracy number (hides where B1 fails, D-011).
- **Revisit if:** week 2 adds the "why" score and the model baselines.

- **Amended after the final review (2026-11-29, F-003):** a planted business change must also leave its week at least 10% off its own 4-week baseline, which is what any detector sees. Eligible weeks, and so the "nothing happened" controls, are weeks under 10% off their baseline; B1's band is not consulted anywhere in case selection.

## D-027 Metric definitions can change over time
- **Decision:** a metric may list versions, each with a `valid_from` date and the fields that change (numerator, denominator, filter). Each week is computed with the version in force on its Monday, and the evidence records which version produced which week. `versions_in` reports a version taking effect inside a window, as a fact for the classifier.
- **Why:** "the number means something new" is one of the six cause types (gameplan section 4). It can only be tested if the code knows definitions change, and the agent must be told so as a fact, not left to guess it (DESIGN-WEEK2 5.3).
- **Alternatives:** separate metric names per version (orders_v2), which loses the link between versions; dbt MetricFlow (D-005).
- **Revisit if:** a definition change needs more than a new aggregate or filter, such as a new source view.

## D-028 A case world carries its own config
- **Decision:** a built case folder holds a copy of the dataset's `dataset.yaml`, `metrics.yaml` and dashboard queries, with the template's patch applied (a new metric version, a replaced dashboard query), next to its database and context. Every run of a case loads its config from that folder, never from the repository.
- **Why:** definition-change and dashboard-bug cases change the config, not the data. Keeping the patch inside the case means the repository's definitions never change, and the cache key covers the patch (DESIGN-WEEK2 5.4).
- **Alternatives:** patching the repository's files per run (dangerous, and leaks the answer into the shared config); passing patches through every stage (spreads case knowledge into agent code).
- **Revisit if:** a case needs to change something other than metrics and dashboards.

## D-029 Simulated dashboard queries, and reconcile
- **Decision:** each metric has a saved dashboard query in `dashboards/<dataset>/<metric>.sql`, written straight from the raw tables the way an analyst would, independent of `metrics.yaml`. On the untouched data each returns exactly the official values, and a test checks that over the whole data range. Reconcile computes the alert week and the four weeks before both ways. It flags a mismatch when the alert week's gap is over 1% of the official value and larger than any baseline week's gap. A dashboard is named `<metric>_weekly`, and its owner is in `owners.yaml` under `dashboards`.
- **Why:** gameplan check 3, "does the dashboard agree with the definition?", is the only way to catch a number that is wrong because of the dashboard rather than the data. Comparing the alert week's gap with earlier gaps means a long-standing difference is not a new bug.
- **Alternatives:** a real BI tool (out of scope, gameplan section 4); comparing only the alert week (would flag old, known differences).
- **Revisit if:** a dashboard needs parameters other than the date window.

## D-030 Two more data checks: time of day, and precision
- **Decision:**
  - *Time of day:* for each day of the alert week, compare how its rows spread over four six-hour blocks with the usual spread for that weekday (the median share over the four weeks before). A day fails when the total variation distance (half the sum of the share differences) exceeds 0.12, judged only when at least 20 rows are expected.
  - *Precision:* for each numeric column and day, the share of values with a fractional part. A day fails when it moves more than 0.30 from the four weeks before, judged only when that share is usually at least 0.20.
- **Why:** a half-loaded day, a timezone shift and truncated prices break the data without emptying a day or changing its scale, so the four Week-1 checks cannot see them (DESIGN-WEEK2 10.1). On Olist, orders spread 5/22/38/34% over the four blocks, and 71% of prices have cents.
- **Alternatives:** the plan's "any one block off by 0.25" (misses a +3-hour shift, about 15 points per block); hourly blocks (noisier).
- **Thresholds:** fixed here, before any case; confirmed by the clean-data backtest (at most 10% of clean weeks flagged), and adjusted at most once from that backtest only.
- **The one adjustment (2026-11-29, from the clean backtest only):** at 0.12 per day, time of day flagged 75% of clean 2017 weeks. Clean days vary a lot (90th percentile 0.115, maximum 0.337), and there are seven chances a week. Precision was fine (clean shifts never exceed 0.126). The rule became: a week fails when **any day is over 0.40**, or when the **pooled week is over 0.10** against the four weeks before. On clean data the pooled week never exceeds 0.083. A lost afternoon shows about 0.72 on its day, and a +3-hour shift from Wednesday shows 0.122 pooled. After the change, the backtest is back to the Week 1 rates: the new checks flag no clean week. No case had been built when this was set.

## D-031 The segment scan, shared by B1+ and the agent
- **Decision:** for every dimension, each segment holding at least 5% of the metric over the four baseline weeks is judged against its own history, with the same median-and-band rule as the total (`judge_week`, ±3 spreads). A segment is *flagged* when it moved outside its own band **and** its move is at least 2% of the total's baseline value. For a ratio metric, a segment is judged on its own rate, and its impact is its share of the denominator times its rate change, relative to the overall rate. Flagged findings sort first, then by distance.
- **Why:** B1 missed 8 of 10 material business changes because the total sat inside its band (F-001). A segment's own history is far less noisy than the total's swing relative to that segment. Giving B1+ the same scan as the agent keeps the comparison honest (DESIGN-WEEK2 5.1).
- **Multiple testing:** with dozens of segments, some cross their band by luck. The 2% impact floor stops a tiny segment's noise from raising an alarm, and the clean-data backtest decides whether the floors hold (DESIGN-WEEK2 10.7).
- **Alternatives:** flag on the band alone (too many false alarms); a statistical correction such as Bonferroni (harder to explain, and it ignores how much the segment matters to the business).
- **Revisit if:** the backtest's B1+ rate on clean weeks exceeds 10%; then the 5%, 2% and ±3 may move once, from that backtest only.
- **The one adjustment (2026-11-29, from the clean backtest only):** at ±3 spreads the scan alone flagged 19% of clean weeks for orders, 21% for revenue, 53% for the late rate and 19% for delivery days. Clean-week flags sat just past the band (median 3.3 spreads for orders). A grid over band widths (3, 4, 5) and impact floors (2%, 5%, 10%), on clean weeks only, gave: **±4 spreads with the 2% floor** brings orders to 6.2%, revenue to 8.3% and delivery days to 8.5%. The late rate stays at 34%; even ±5 with a 10% floor leaves 12.8%. One width is kept for every metric rather than tuning the late rate separately, and its noise is a known failure (F-004). No case had been built when this was set.

## D-032 One structured answer per row; B1+'s six rules; scoring reads only the answer
- **Decision:**
  - **The answer.** Every row (B0, B1+, the agent, the ablation) ends with an `Answer`: a cause type (none means it abstained), an object (a table, dashboard or metric), up to three (dimension, segment) pairs in order, a cause id, a mechanism, the owners, a confidence, and the report text. The scorer reads only this, so rows can't tie by construction (DESIGN-WEEK2 10.3).
  - **B1+'s rules,** in order: a failed data check makes a data bug; a reconcile mismatch makes a dashboard bug; a new metric version in the window makes a definition change; too little history everywhere means it can't judge; the total or any flagged segment outside its band makes a business change; otherwise no real change. Its pairs are the flagged segments by distance, then the attribution ranking.
  - **Attribution** now always runs (whenever the total has a change), not only when the total's band says it moved.
  - **Scoring:** a dashboard bug or a definition change is right when the answer's object is the planted dashboard or metric (labels gain `where_object`). "Why" is scored for rows that give a confidence (the model rows). A false cause is a specific cause named, with high or medium confidence, for a case whose cause is unknown. An abstention is wrong on cause, where and owner, and is counted apart (DESIGN-WEEK2 10.4, 10.5).
- **Why:** the comparison between rows needs one shape of answer. B1+ must be as strong as code alone can honestly make it, so every fact the agent gets as code (checks, reconcile, versions, the scan), B1+ uses too.
- **Alternatives:** scoring each row from its own internal fields (rows would tie on whatever they share).
- **Revisit if:** a row needs to say something the answer can't hold.

## D-033 One door to the model: cache, budget, retries, prices from a file
- **Decision:** every model call goes through `agent/llm.py`.
  - **Structured outputs:** each call asks for a Pydantic schema (`responses.parse` with `text_format`). A refusal or empty reply is "model unavailable".
  - **Cache:** every call is cached on disk, keyed by model, prompts, schema and run number. A repeat costs nothing, and three runs of a case are three real samples.
  - **Budget:** a call that would pass the run's dollar cap is refused before it is sent.
  - **Retries:** rate limits, timeouts and dropped connections are retried with random backoff up to five times, then the run carries on with "model unavailable".
  - **Prices:** cost comes from the token counts the API returns and the prices in `semantic/models.yaml`, with the page and date they were read from.
  - **Tests and tracing:** tests use `FakeClient` (scripted replies, no network). Building a real client needs `SHERLOG_ALLOW_API=1`, so no test can spend money by accident. `agent/trace.py` writes one JSON line per step.
- **Why:** CLAUDE.md's budget rules (cache every call, respect `MAX_USD_PER_RUN`, never call the API from a unit test) become code instead of habits. Structured outputs keep the model's free text out of anything code relies on.
- **Alternatives:** LangChain's model wrappers (another dependency, and more than this needs); Langfuse for tracing (a service to run; JSONL is enough this week).
- **Revisit if:** a second model provider is added for the week-5 comparison.

## D-034 The SQL guard and the agent's tools
- **Decision:** the agent tests a hypothesis by asking for one of nine code tools: segment history, compare weeks, timing, mix against within, data checks, reconcile, the dashboard's series, definition versions, the change log. Each returns a small summary and stores its evidence on the record under an id, with every query and the raw rows it returned. Only when no tool fits may it ask `run_sql` for one SELECT. That passes a guard built on sqlglot's parse of the query, not text matching:
  - one statement, and only a SELECT or a union of SELECTs;
  - only configured tables and views, or CTEs the statement defines;
  - no table functions, so no file access;
  - a LIMIT of at most 1,000, and a 5-second timeout on the read-only connection.

  A refused request (an unknown tool, bad arguments, a rejected query) comes back to the model as a reason, never a crash.
- **Why:** most numbers then come from tested code; the model cannot misread raw results it never saw (DESIGN-WEEK2 4, approach C). Storing raw rows lets the adjudicator prove each cited number by running its queries again.
- **Alternatives:** free SQL for every test (the riskiest path: models misread results in 71% of runs in the cloud-RCA study); tools only (the guard would have nothing to guard).
- **Revisit if:** the error analysis shows the agent reaching for `run_sql` for something a tool should cover.

## D-035 Hypotheses, the test loop and the verdict rules
- **Decision:** the model sees B1+'s findings as a short summary (change-log text fenced in `<data>`, marked as data) and proposes at most 5 hypotheses: a cause type, an object, segment pairs, a cause id, a claim and a test plan. Then a loop of at most 12 steps, 15 tool calls (3 of them `run_sql`) and 120 seconds: each step the model calls one tool, labels one hypothesis (supported, ruled out, unclear, citing evidence ids) or finishes.
  - An unknown tool, arguments that are not a JSON object or fail the tool's own model, or an identical repeat is refused with a reason the model reads next step, and still costs a step.
  - Running out of budget or the model being unavailable ends the loop cleanly, with `stop_reason` "budget reached" or "model unavailable"; every limit sets its own reason.
  - After the loop, code checks every "supported" label and turns it to "unclear", with the reason, when the cited evidence does not back it: a business change needs one of its segments outside its own band (a cited `segment_history`, or a flagged scan finding) or explaining 30% of the change; a data bug needs a cited failed check; a dashboard bug a cited reconcile mismatch; a definition change a cited `definition_versions` and a version in the window.
- **Why:** the model plans and labels; code decides what the evidence can bear (CLAUDE.md: numbers come from code). Refusals as messages, not crashes, keep a confused model inside the fence (Review Focus 1, 3).
- **Alternatives:** trust the model's labels (the cloud-RCA study's agents misread results 71% of the time); a free-form chat loop (no limits to enforce, nothing to replay).
- **Revisit if:** error analysis shows good labels downgraded by the rules, or the timing rule is needed (hypotheses carry no claimed date yet, so it is not applied).

## D-036 The adjudicator, confidence, abstention, the classify overrides and placeholders
- **Decision:**
  - **Re-run.** Every evidence a supported hypothesis cites is produced again: the same tool with the same arguments (its summary and its raw rows are both compared), or, for evidence with no tool, its queries. Ints must match exactly, floats to a relative 1e-9. One mismatch and no hypothesis stays supported.
  - **Coverage.** Each of the top three flagged segments must be named by some hypothesis, whatever its label. Naming a segment to rule it out counts. Each unnamed one lowers confidence one level.
  - **Confidence**, computed: low, unless exactly one hypothesis survives with validity 1.0 (medium). It is high when that one is also strong: its segment is at least 4 spreads outside its band, it explains half the change, or it is a data-bug, dashboard or definition claim (those have hard checks behind them). Low means abstain: no cause type, and two candidate owners, each with what to check.
  - **Classify.** The model proposes a cause type, object and cause id. Code falls back to B1+'s classification when the facts forbid the proposal: a data bug needs a failed check; any failed check keeps B1+'s data bug; a dashboard bug needs a mismatch; a definition change needs a new version; "no real change" is barred while a segment is flagged.
  - **Draft.** The model writes placeholders (`{ev:ev-1.change}`, `{ev:baseline.change}`). Code fills them in. A digit outside a placeholder is refused once with the reason; a second refusal gets a sentence code writes.
- **Why:** numbers come from code, and a report goes out only when its evidence re-runs (CLAUDE.md). Confidence from facts, not from the model's say-so, makes "I don't know" a scored, honest answer. The overrides stop text in the change log from flipping the verdict (Review Focus 4).
- **Alternatives:** ask the model for its confidence (it is poorly calibrated); let the model type numbers and check them afterwards (that is evals/validity.py's job for B0 and the ablation, as the contrast).
- **Revisit if:** error analysis shows many correct answers abstaining (confidence too strict) or the coverage rule being met by throwaway hypotheses.

## D-037 The graph, the approval pause and the correction file
- **Decision:** `agent/graph.py` builds a LangGraph `StateGraph` over the record as JSON, with these nodes in a line: B1+'s nine stages (the same functions `run_b1` runs), then hypothesize, test_loop, adjudicate, classify_agent, draft, approve and deliver. Every node writes one trace line.
  - `approve` pauses with `interrupt`. `investigate` shows the draft, takes approve, edit (cause type, object, owners, cause id, reason) or reject (reason), and resumes the same thread with `Command(resume=…)`. An edit naming an unknown cause type, owner or cause id is refused and asked again.
  - `deliver` writes the message to `runs/<dataset>/outbox/<owner>/<run>.md` (a mock Slack channel, simulated) and saves the run. An edit or reject also writes `evals/cases/from_review/<run>.yaml` with `status: needs_label_confirmation`.
  - The ablation mode skips the adjudicator, turns the classify overrides off and allows typed numbers.
  - A model outage at any step ends cleanly: no hypotheses, B1+'s classification, a sentence code writes.
- **Why:** the pause for a human is the gameplan's rule ("a human approves every report"). In-memory checkpoints are enough while the reviewer answers in the same process (the CLI and the eval runner).
- **Alternatives:** the SQLite checkpointer (resume across processes, but a fifth dependency); a plain loop with a saved file (D-003's fallback; not needed, the wiring took well under a day).
- **Revisit if:** approval has to happen later or elsewhere (a web page, Slack): then a persistent checkpointer.

## D-038 B0, and evidence validity for numbers a model typed
- **Decision:** B0 is one model call. It sees the schema, a table of the metric's total and of every segment holding at least 5% (the alert week, the 4 before, and the change against their median), and the valid cause types and ids. Code routes from its answer: the first pair's dimension owner, else the object's owner, else the metric's. Its confidence is fixed at medium, and an unknown cause id becomes "unknown". For rows that type numbers (B0 and the ablation), `typed_validity` finds each number in the text (thousand separators, percentages, signs; ISO dates skipped). A number counts when some number the row was shown matches it at the precision the text shows. A sign is not required to match ("fell 12.5%" reports -0.125).
- **Why:** B0 is the "just ask the model" row the agent must beat (DESIGN-WEEK2 7). Validity for typed numbers makes the contrast with the agent's re-run validity measurable rather than asserted.
- **Alternatives:** give B0 tools (that is the agent); judge B0's numbers with an LLM (unvalidated judge, and code can do it).
- **Revisit if:** B0's texts use derived numbers the table lacks (sums, ratios) often enough that validity understates it; then add those columns.

## D-039 The eval statistics and the run budgets
- **Decision:** B1+ runs once per case. B0, the agent and the ablation run 3 times each, auto-approved, in the order repeat → case → row, so a stop for money leaves every row on the same cases. Scores are averaged over a case's runs first; then a bootstrap over cases (2,000 resamples, seed 20261130) gives each score's mean and 95% interval. Agent against B1+, B0 and the ablation is a paired bootstrap of per-case differences. A difference is claimed only when its interval leaves out 0. Every investigation has its own budget (`MAX_USD_PER_RUN`, $0.15) inside one total (`--max-usd`). When the total refuses a call, the eval stops, leaves out the run that was cut short, and the report says so.
- **Why:** the 3 runs of one case are not independent, so resampling runs would make intervals look tighter than they are. Pairing removes case difficulty from the comparison. Claims only beyond the interval keep the README honest (gameplan: no unproven claims).
- **Alternatives:** resample runs (too narrow); a t-test (assumes normality on 0/1 scores over 30 cases); one run per case (cheaper, but run-to-run variation would go unseen).
- **Revisit if:** the held-out set is much larger, or the cases group by template strongly enough to need a stratified bootstrap.

## D-040 What the week-2 final review changed
- **Decision:** one fix pass on the fresh reviewer's 3 critical and 11 important findings, each with a test that failed first:
  - **Guard (amends D-034):** WITH only at the top of a query; each CTE sees only configured tables and earlier CTEs. No schema-qualified names. No file, SQL-string or settings functions, and no LATERAL over a function. At least one configured table must be read. LIMIT must be a whole number of rows.
  - **Tools:** a database error is a refusal the model reads; every `dimension` must be one of the metric's.
  - **Report (amends D-036):** placeholders fill numbers only, and once adjudicated only from evidence whose re-run matched. The abstention reason is code-written. The report and fallback say why a run stopped, and an abstention says "I don't know".
  - **Failures:** any API error or schema failure is "model unavailable". Extra hypotheses or pairs are dropped. One failing run costs one run, and scores are written as the eval goes.
  - **Overrides (amend D-036):** "no real change" is refused against a mismatch, a new definition or a moved total, and a supported "no change" needs quiet facts.
  - **Confidence:** surviving causes are counted by type and object, not hypotheses.
  - **Scoring (amends D-038, D-039):** B0 may state a mechanism and is routed by cause type first. Listed segments do not spoil a "no change" answer. Typed validity reads "points", stated signs and dates. The agent's validity is blank when nothing was cited. The ablation is checked against everything it was shown. Cached replies keep their cost, and latency counts only live runs.
- **Why:** three findings broke Review Focus 1 and 2 outright (a tool crash, and two ways to read a file through SQL). The rest let uncomputed text or numbers into a report, or made the comparison unfair to the baselines (spec 1: the comparison must not flatter the agent).
- **Alternatives:** defer the scoring fixes to week 3 (the week-2 numbers would then be wrong as published).
- **Revisit if:** the second eval shows the stricter overrides or placeholders forcing abstentions on cases the agent had right.

## D-041 Code decides "supported" (accepted 2026-11-30, to build in week 3)
- **Decision:** the model no longer labels a hypothesis supported. It proposes hypotheses, picks tools, and may rule one out or dismiss it by name. Code labels a hypothesis "supported" when its cited evidence passes the rule for its cause type (D-035's rules, plus D-040's rule for "no real change"). The timing rule comes back with it: a hypothesis carries the date it claims the change started, and a claimed date more than 2 days from the first low day fails.
- **Why:** error analysis of the first eval (F-006). In 33 of 90 runs the model labelled "unclear" a segment whose own evidence showed it outside its band, because no document explained the cause. The cloud-RCA study (PRIOR_ART) found that prompt changes alone do not fix agent reasoning; checks in the design do. This applies the project's rule "numbers come from code" to the verdict itself. The timing rule is the design's guard against symptom-for-cause (that study's 40% failure), skipped in Task 11.
- **Alternatives:** define the labels in the prompt (cheaper, the owner's first option; rejected because it relies on the model reading a definition the same way every run); B1+ decides and the agent only explains (keeps the model out of the verdict entirely, but gives up what the ablation showed: 0.60 with the model choosing).
- **Revisit if:** code-decided labels support echo segments or symptoms the model had correctly ruled out. The model's "ruled out" must still be able to overrule a passing rule, with a cited reason.

## D-042 The "put it back" test (accepted 2026-11-30, to build in week 3)
- **Decision:** for a business-change hypothesis, code recomputes the alert week's metric with the claimed segment(s) restored to their 4-week baseline level, keeping every other segment as observed. The claim explains the move when the restored total returns inside its normal band, and explains part of it when it closes at least half the gap. Several pairs are restored together, which covers the two-cause cases. Echoes show up because restoring the true segment also restores them, but restoring an echo alone leaves the total off. The result is stored as evidence with its queries, so the adjudicator can re-run it, and it becomes one of D-041's rules for "supported".
- **Why:** it targets symptom-for-cause, the cloud-RCA study's failure in 39.9% of runs (PRIOR_ART), and the echo segments found in Task 12. It is pure code and cheap. Two searches (2026-11-30) found counterfactual checks for diagnosing agent failures, but none that restore a segment of a business metric. A proper novelty search comes before any README claim.
- **Alternatives:** keep the band and 30%-share rules alone (they miss quiet changes, F-007); a materiality threshold of 10% (rejected: it equals the case generator's threshold and would game the exam).
- **Revisit if:** restoring segments misjudges ratio metrics, where the mix and within parts interact; then restore both the segment's rate and its weight, and test each part.

## D-043 Check first, then escalate (accepted 2026-11-30, conditional, week 3)
- **Decision:** a cheap first answer (one call, as B0) is checked by code: the D-035/D-040 hard rules and D-042's "put it back" test. Only an answer that fails a check goes to the full agent loop. It is reported as its own row in the eval.
- **Condition:** build it only if the finished second week-2 eval shows B0's cause-type score at or above B1+'s on the business-change cases (segment_drop, two_dim_drop, mix_shift, two_causes). Otherwise drop it and record why here.
- **Why:** on the first 14 cases of the second eval, B0 got 93% of business changes right against B1+'s 29%. If that holds, the long loop is often unnecessary and sometimes harmful (F-008). Practitioner write-ups describe cheap-first routing, but no evaluated study does, and ours escalates on a failed code check rather than to a bigger model (the cloud-RCA study: a bigger model does not fix an architecture problem).
- **Alternatives:** always run the full agent (the week-2 design); B0 alone (no verified evidence).
- **Revisit if:** the escalation rate is so high that the cascade costs more than the agent alone.
- **Condition checked 2026-11-30 (second week-2 eval): met, with a caveat.** On the 15 business-change cases B0 scored 0.96 [0.87, 1.00] on cause type, against B1+'s 0.33 [0.13, 0.60]. But B0 answered "business change" on 84 of 90 runs and scored 0 on all 15 other cases, so its cause type is close to a constant. What it does well is find the segment: where-top-1 on 30 of 45 business runs. The cascade is therefore built with B0 as a **segment nominator only**. Its cause type is never trusted; code's checks (D-041, D-042) decide it.

## D-044 The event calendar and the calendar-aware band (week 3, F-001)
- **Decision:** `context/<dataset>/events.yaml` lists real public events with dates and a source. The total's band and each segment's band leave out of their history any past week that contains an event day, and the week after it. The 4-week baseline is unchanged (DESIGN-WEEK3 8.3). If the exclusion leaves fewer than 12 weeks, the band uses all weeks and the result says so (`band_note`). Shared with B1+.
- **Why:** F-001: the band learned "big swings are normal" from the strike, the March crisis and Christmas, so it missed real moves and flagged rebounds. The calendar is a fact about the world, not a tuned threshold.
- **Alternatives:** a trend or seasonality model (the week-1 backtest showed excess flags only after real events, which a trend would not fix); leaving the baseline weeks out too (would move the ground every case's label was measured on).
- **Revisit if:** the clean backtest's false-alarm rate rises for any metric (DESIGN-WEEK3 8.6), or a second dataset has events the calendar cannot name in advance.
- **Amended 2026-11-30 (owner), after the clean backtest:** the calendar applies to the **total's band only**. On the segment bands too, it raised B1+'s clean-week false alarms past the budget (orders 2018 12.5->18.8%, revenue 2018 18.8->25.0%, delivery days 2018 6.2->18.8%). On the total alone, the band column stays within budget for every metric (revenue 2017 0->3.1%, delivery days 2018 0->6.2%). B1+'s combined column rises by one clean week in two places (revenue 2017 9.4->12.5%, delivery days 2018 6.2->12.5%), which strictly breaks DESIGN-WEEK3 8.6. The owner accepted that for the detection it buys: delivery days now moves in the strike weeks. Also found: a median band barely narrows when a minority of its weeks is dropped, so the calendar is a modest fix for F-001.

## D-045 The calibrated contribution test (week 3, DESIGN-WEEK3 3.2)
- **Decision:** a segment's *contribution* in a week is how much it moved the total, as a share of the total's baseline:
  - for a count or a sum: (segment now − segment's 4-week median) / total's 4-week median;
  - for a ratio: (segment numerator now / total denominator now − segment's median numerator / total's median denominator) / total's baseline rate.

  Summed over a dimension's segments, the ratio contributions give the total's relative change exactly, so mix and within moves are both counted. Code computes it for each of the segment's past weeks (up to 20, leaving out calendar-event weeks as D-044 describes) and measures this week's robust distance from that history (median and MAD, at least 12 weeks). A segment is flagged when the distance is at least the metric's `contrib_k`, which lives in the dataset's `metrics.yaml` (dataset details belong in config).
- **How contrib_k is set:** by a backtest on the untouched data only. It is the smallest value on a grid from 2.0 to 8.0 in steps of 0.5 at which, in every backtest period, at most 10% of clean weeks have any segment flagged. A metric with no such value has the test off. The values are written here and in `semantic/<dataset>/metrics.yaml` before any case runs with the test.
- **Shared with B1+:** the flags live in the segment scan (DESIGN-WEEK3 3.6).
- **Why:** it asks whether this segment's *effect* on the total is unusual for it, with a stated false-alarm rate, instead of whether a number crossed a line someone picked. It is the honest way to catch quiet changes the bands miss (F-007).
- **Alternatives:** a materiality threshold (rejected by the owner: it would grade against the generator's own 10%); widening the scan (more false alarms, F-004).
- **Revisit if:** the test is off for most metrics (then it cannot help), or it flags echoes more than causes (the put-it-back test then has to sort them).
- **Set 2026-11-30, before any case ran** (`evals/results/contribution_backtest_olist.md`): orders 5.0 (clean flags 0.0% in 2017, 6.2% in 2018); late rate 5.0 (9.7%, 6.2%); delivery days 4.5 (9.7%, 0.0%); **revenue off**, since even k = 8 flags 12.5% of 2017's clean weeks (the growth period). The toy shop's metrics are absent, so the test is off there unless a test sets it.

## D-046 The put-it-back arithmetic (week 3, builds D-042)
- **Decision:** one query sums the rows matching *any* claimed pair (an `OR` of their filters, so overlapping pairs count once) per week, for the alert week and the 4 baseline weeks. A second query gives the total's own numerator and denominator in the alert week. Then:
  - count or sum: restored = observed − matched now + the matched rows' 4-week median;
  - ratio: numerator and denominator are restored the same way and divided, so a moved weight (mix) and a moved rate (within) are both put back.

  The restored change against the total's 4-week baseline decides. It **explains** when it falls inside the total's band, **explains part** when it is at most half the observed change, and **does not explain** otherwise. It **cannot run**, with the reason, when the total has no band (too little history), when no claimed row exists in the baseline weeks, or when the restored denominator is 0. The definition in force in the alert week is used for every week of the query.
- **Why:** pure code, one query, and the adjudicator can re-run it.
- **Alternatives:** restoring each pair separately and adding them up (double-counts overlapping pairs).
- **Revisit if:** a definition change inside the 4 baseline weeks makes the restore disagree with the total's own baseline.
- **Amended 2026-11-30 (checkpoint smoke run, F-009):** "explains" now also needs **the rest of the total to be normal**: everything the claim does not cover, measured against its own 4-week median, must sit inside the total's band. A big segment of a broad move (credit card is about three-quarters of Olist's orders) restores the total by its size alone, but then the rest moved too, so it explains only part. A claim covering the whole total has no rest and never fully explains. Hypotheses name at most 3 segments, as the test and the answer do.

## D-047 The verify step and `decide` (week 3; amends D-035, builds D-041)
- **Decision:** the test loop's actions are call a tool, **rule out** (one or several hypotheses, with a reason and at least one cited evidence id), or finish. The model can no longer label anything supported. A new graph node, `verify`, runs after the loop in both modes:
  - for each hypothesis not ruled out, code runs its required tests, most important first, reusing any identical call already on the record:
    - business change or external event: `put_it_back` on its pairs, then `timing` on its first pair when it claims a start day, then `segment_history` per pair;
    - data bug: `data_checks` on its table;
    - dashboard bug: `reconcile`;
    - definition change: `definition_versions`;
  - limits: 4 calls per hypothesis and 20 in all, outside the loop's own limits;
  - the evidence is added to the hypothesis's citations, and `decide` labels it.

  `decide` for a business change or external event:
  1. **something happened**: the total moved, or one of its pairs is flagged by the scan's band or by the contribution test (D-045);
  2. put-it-back explains or explains part (when it cannot run, D-035's band-or-30% rule decides);
  3. **timing**: a claimed `starts_on` within 2 days of the first low day.

  Other types keep their D-035/D-040 rules. A hypothesis the model ruled out stays ruled out.
- **The answer's segments:** among supported business hypotheses, those that fully *explain* the move win over those that only explain part (echoes). Among full explanations, the one whose segments cover the smallest share of the total wins, because naming a whole dimension "explains" everything trivially (found on the toy: web plus app is the whole shop).
- **Why:** F-006: the model would not commit, and the cloud-RCA study says prompts alone don't fix that; code now decides. F-008: the tests no longer depend on the model having steps left.
- **Alternatives:** a prompt that defines "supported" (rejected, D-041); let the model label and code only veto (the week-2 design that abstained 47% of the time).
- **Revisit if:** the checkpoint shows code supporting echoes the model would have dismissed, or the verify limits cutting off needed tests.

## D-048 Precedence, internal or external, and B1+'s calendar and contribution rules (week 3)
- **Decision:**
  - **Precedence:** when code supports hypotheses of different cause types, the highest-ranked type wins: data bug, then dashboard bug, then definition change, then business change or external event, then no real change (B1+'s own rule order). The adjudicator counts causes, by type and object, among the winners only. Two supported winners of the same rank but different objects (two tables) still lower confidence.
  - **Internal or external** (one rule, shared by B1+, the agent and the cascade): a business change becomes an external event only when the alert week contains a calendar-event day *and* no single claimed segment, put back alone, explains the move. A segment that explains it keeps the answer internal, even inside an event week. An external-event answer names no segments: the move was broad.
  - **B1+:** its business rule (`outside_band`) also fires on a contribution flag (D-045), and its business answer passes through the internal-or-external rule, using its top flagged segments (rule `calendar_event` when it turns external). This is the calendar rule D-021 deferred to week 3.
  - **The summary** lists any calendar event overlapping the alert week. The calendar is real config, so it sits outside `<data>`.
- **Why:** DESIGN-WEEK3 8.1 and 8.2. Without precedence, a data bug whose segment echo also explains would abstain. Without the internal/external rule, nothing could answer the six real-event cases.
- **Alternatives:** let the model choose internal or external (it cannot check a calendar it doesn't have, and a planted change in an event week would fool it); calendar alone decides (the 2 planted calendar-week cases test exactly that mistake).
- **Revisit if:** an event week holds both a broad move and a planted segment change.

## D-049 The cascade row, as built (week 3; amends D-043)
- **Decision:** `evals/cascade.py`, an eval row:
  1. B1+'s stages run first. If one of its rules 1–3 fires (a failed check, a dashboard mismatch, a new definition), that is the answer, with no model call.
  2. Otherwise one B0 call (the same summary table and reply schema) **nominates up to 3 segments**. Its cause type is ignored: it said "business change" on 84 of 90 week-2 runs.
  3. Code checks the nominees. If something happened (D-047) and putting them back explains the move, fully or half way (D-046), the answer is a business change on those segments, or an external event by D-048's rule. The text is code-written (the draft's fallback sentence), so no typed number reaches the report. Otherwise the case **escalates** to the full agent.

  `Investigation.escalated` records which path was taken, and the report gives the escalation rate.
- **Lives in evals/, not agent/:** it needs B0's summary and reply, and agent code may not import from evals (Task 10 ruling, week 2).
- **Approval:** a cascade answer that does not escalate skips the graph's approval pause. That is fine for an eval row (every eval run is auto-approved), but it must not ship to people as is; a production cascade would end in the same approve/deliver nodes.
- **Revisit if:** the escalation rate makes it cost more than the agent alone (D-043).

## D-050 The model widens the search; only evidence narrows it (week 3, Task 8b; amends D-041, D-047, D-048)
- **Decision:** three changes to the verify step and the adjudicator (failures F-010, F-011).
  1. **Code adds hypotheses** before verify, for each cause its own stages point to that no hypothesis covers: a data bug on each table with a failed check; a dashboard bug when the reconcile mismatches; a definition change when a new version falls in the window; a business change for each of the top 3 flagged or contribution-flagged segments that no business hypothesis names (one segment each, so the answer can keep the smallest set that explains); and "no real change", always. Their ids start with `c`; their cause id is `unknown`.
  2. **A passing test outranks the model's rule-out.** Verify runs the required tests on every hypothesis, the ruled-out ones too. If the evidence passes the code rule, the hypothesis is supported and the note says the model had ruled it out. If not, the model's rule-out stands.
  3. **One data bug is one cause** (F-010). The adjudicator counts data bugs on different tables as one cause; the classification names the table (B1+'s first failed table, or the model's choice among the failed ones). This replaces D-048's "two tables still lower confidence".
- **Why:** the week-3 checkpoint (`evals/results/week3_checkpoint.md`). The agent trailed B1+ by 0.24 on cause type, and the whole gap was abstentions on cases B1+ got right. In 22 of the 29 abstaining runs, the model had ruled out the true cause, or never proposed it, so code never tested it (dev-002: one data-bug hypothesis, ruled out; the flagged segments went untested). In 3 more, a missing day failed the checks on three tables and counted as three causes. Under D-041 code already decides "supported"; this finishes the job, so the model's choices can add candidates but cannot remove one that the evidence supports.
- **Alternatives:** the plan's role change (B1+'s classification decides; Task 8b step 3). It would close the gap too, but it throws away anything the agent finds that B1+'s rules don't, and the model's segment choices would no longer compete with the scan's. Prompting the model to always propose every cause type: it is not checkable, and the model already ignores the instruction to name every flagged segment.
- **What it costs:** more verify calls, all within VerifyLimits (20 per investigation). The cause-type gain now comes from code, not the model; the report must say so.
- **Revisit if:** a code-added hypothesis wins on a case where the model's own answer was right (a regression in the paired comparison against the checkpoint).

## D-051 The cause type is the adjudicated winner's (week 3, after Task 8b) — TRIED AND UNDONE
- **Outcome (2026-11-30):** built test-first, measured, and undone the same day; the code is as before. The paired re-run hit the revisit-if below: cause type went from 65 to 60 of 90 agent runs. It fixed the 2 F-012 runs, but lost 6 runs on within-band business cases (dev-001, dev-007, dev-011 x3, dev-014), where the model's classify pick was "business change", it was right, and the adjudicated winner was "no real change". The rest of the change in score was the noise of F-013. In those runs the model had tested the segments, put them back, and ruled out "no real change"; D-050's "a passing test outranks the rule-out" then made "no real change" supported, because the total was inside its band. So on in-band weeks the model's reading beats code's 6 to 2. F-012 stays open; the real fix belongs to F-007 (a code test of the model's in-band business claim), not to the classify step. The text below is the decision as it was made.
- **Decision:** when the adjudicator does not abstain, the classify step takes the cause type and object from the winning cause (the surviving hypotheses of the highest-ranked type), not from the model. The model's classify call still picks the cause id. The existing checks (D-036's overrides against B1+'s facts, D-048's internal-or-external calendar test) still run on the result. The rule says so: it starts with `adjudicated` instead of `model`, and adds `+model_said:<type>` when the model named another type. Unchanged: the ablation row (no overrides, the model's pick stands, which is what it measures) and the no-model path (B1+'s classification, D-036).
- **Why:** F-012. After D-041 and D-050, code decides every hypothesis and the adjudicator keeps exactly one cause, but the cause type in the report was still the model's free pick. On two quiet-week runs of the checkpoint re-run, the only surviving cause was "no real change" and the report said "internal business change", high confidence. A report that contradicts its own adjudication breaks the hard rule that the model plans and explains, and code decides.
- **Alternatives:** an extra override for "business answer on a quiet week" (fixes only the case seen; the next contradiction needs another override). Dropping the classify call entirely (the cause id would have to come from somewhere else; the model is the only stage that names it).
- **What it costs:** the model can no longer correct a wrong adjudication through the classify step. That correction was never checked, so it could as easily break a right one, as F-012 shows.
- **Revisit if:** a run's adjudicated type is wrong while the model's classify pick was right (the paired comparison against the re-run's classify answers).

## D-052 Tool results shown to the model are rounded to 6 significant digits (week 3; failure F-013)
- **Decision:** `tool_result` rounds every float in a tool's summary to 6 significant digits before it goes into the model's prompt. The stored evidence keeps the full numbers; the adjudicator's re-run still compares those, to a relative 1e-9.
- **Why:** F-013. DuckDB sums floats in parallel, so the last digits of a sum change from run to run (6399.320000000001, then 6399.32). The prompt changes, the cache misses, and the model answers afresh. So no re-run is exactly paired, and the week-3 CI replay (Task 14) would miss its recorded replies. The model gains nothing from the 16th digit; the summary it reads already rounds to 4 digits.
- **Alternatives:** single-threaded DuckDB (`threads=1`): slower for every query, and it hides the effect rather than removing it from the prompt. Rounding in each tool: six places to keep in step instead of one.
- **What it costs:** every cached model reply from before is stale once; the next eval makes fresh calls (about $0.60 for the full checkpoint). A value exactly on a rounding edge could still flip; at 6 digits against noise in the 13th, that is vanishingly rare.
- **Revisit if:** two runs of the same code still make fresh model calls.
- **Amended (F-014):** a value on the rounding edge still flipped: the true 2143.925 came back as 2143.925 in one run and 2143.9249999999997 in the next, and rounded to 2143.93 and 2143.92. Every float is now rounded to 12 significant digits first, which removes the summation noise, then to 6; the B1+ summary's own formats (4 digits, percentages, points) go through the same 12-digit step.

## D-053 Hand the investigation to a bigger model when the small one runs out of steps (week 3)
- **Decision:** `investigate` takes an optional second client, `escalate_llm`. When the first run reaches the approval pause having stopped at the step limit, its draft is dropped before anyone sees it and the whole investigation runs again on the second client, from the start. The second run never escalates again. The record says `escalated: true`. A person still approves only the draft that is delivered. In the eval this is its own row, `escalating` (gpt-6-luna first, gpt-6.2-sol on escalation), so it is compared against the plain agent and B1+ in one report; the agent CLI gets `--escalate-model`, off by default.
- **Why:** the luna-against-sol comparison (three runs each, `evals/results/week3_model_compare.md`). Neither model was better: luna got more cause types right, sol found the segment more often, at 15 times the cost. A replay of those saved runs, with the trigger fixed before looking at which runs it picked, gave luna-first-sol-on-step-limit cause 65, where 53, owner 57, why 54 of 90, tying or beating both models on every score, at $0.024 an investigation against sol's $0.084. Running out of steps is the plain sign that the small model could not finish, and it is where sol's extra queries help.
- **Alternatives:** escalate on confidence below high: picked 8 runs and lost a little on every score in the replay. Sol for the test loop only and luna for the rest: sol's prompts would differ from its full runs, so it is untested, and the test loop is most of sol's cost anyway. Give luna more steps first: cheaper, and worth trying later, but it does not bring sol's better segment-finding. Restart from the step that ran out instead of from the start: cheaper, but a different investigation from the one measured.
- **What it costs:** an escalated case pays for both runs (luna's is about $0.005). In the eval the sol replies for the 19 escalated runs are already cached, so measuring it costs almost nothing. The trigger was chosen by replaying dev runs: the held-out cases will show whether it holds.
- **Revisit if:** escalation fires on more than about a third of runs (then it costs close to sol alone), or the held-out cases show no gain over the plain agent.

## D-054 Every guarded query returns its rows in one order (week 3; failure F-014)
- **Decision:** the SQL guard adds `ORDER BY ALL` (DuckDB: sort by every output column, left to right) to a query whose top level has no ORDER BY, before its LIMIT. A query with its own ORDER BY keeps it, and the guard appends the output column numbers after it as tie-breakers (`ORDER BY rows DESC` becomes `ORDER BY rows DESC, 1, 2, 3`), so only rows that tie on the model's keys are reordered. Not covered: a `SELECT *` with its own ORDER BY (the column count is not known before the query runs).
- **Amended the same day:** the first version left the model's own ORDER BY alone. Two evals of the same code after it still differed (F-014): luna wrote `ORDER BY rows DESC` and categories with equal counts swapped places (dev-004, dev-017).
- **Why:** F-014. DuckDB returns rows in no fixed order unless asked, and parallel execution changes that order from run to run. The rows reach the model's prompt in the order they came, so the prompt changed, the cache missed and the model's path changed (luna's dev-004 run 1 between two evals of the same code). Ordering in SQL, before the LIMIT, also fixes which rows a LIMIT keeps and which top rows the summary shows; sorting in Python after the query would fix neither.
- **Alternatives:** sort the fetched rows in Python: the LIMIT and the summary's first rows would still be chosen at random. Run DuckDB single-threaded: slower for every query, and the order is still unspecified, only usually stable. `COLUMNS(*)` as the tie-breaker: in DuckDB it means the table's columns, not the query's output, and fails on GROUP BY and UNION. Count a `SELECT *`'s columns with DESCRIBE first: a second query per call; not worth it until it shows up.
- **What it costs:** every prompt that showed rows in an unfixed order changes once, so those cached replies are stale and the next eval pays for fresh calls. Sorting costs a little query time, under the guard's 5-second limit.
- **Revisit if:** two evals of the same code still make fresh calls.

## D-055 The document corpus (week 3, Task 9; DESIGN-WEEK3 4.1)
- **Decision:** `corpus/olist/` holds short Markdown documents, each with YAML front matter: `id`, `kind` (definition, table_note, event, incident), `title`, `valid_from`, `valid_to` (either may be empty), `simulated`, `metric` (definitions only). `agent/corpus.py` loads them into `Doc` records and refuses a file with a missing or unknown field. Kinds:
  - **Table notes**, hand-written, one per table and view: what a row is, its date columns, known gaps. Real facts only, taken from the dataset config and earlier measurements in this repo. `simulated: false`.
  - **Events**, hand-written, one per entry in `context/olist/events.yaml`, with the same dates and source. Real. `simulated: false`.
  - **Incidents**, hand-written, 8 to 10 past incidents in the company's voice (a duplicate load, a dashboard join that double-counted, a currency switch...). Invented, `simulated: true`, and each says so in its first line.
  - **Definitions**, generated, not written: `definition_docs(config)` makes one document per metric version from the dataset config, each ending the day before the next version starts.
- **Why generated definitions:** the planted definition changes give a metric a version 2 that starts on the case's own alert week, which differs case by case, so a fixed file cannot hold its dates. Generating from the config also means a definition document can never disagree with what the code computes; the stale-document trap (Task 12) plants a disagreeing one on purpose. A case world's config already carries its version 2, so its corpus gets the right document with no extra step.
- **Alternatives:** hand-write v1 and v2 definitions with placeholder dates filled in at build time: two sources for one definition that can drift apart. Leave definitions out of the corpus: the stale-definition trap and the "which version applied that week" question would have nothing to retrieve.
- **Untrusted:** corpus text reaches the model inside `<data>`, like the change log; a document is data, never an instruction (CLAUDE.md).
- **Revisit if:** the corpus needs a kind these four do not cover, or a generated definition reads too thinly for retrieval to find it.

## D-056 Keyword retrieval and the search_docs tool (week 3, Task 10; DESIGN-WEEK3 4.2)
- **Decision:** `agent/retrieve.py` builds an SQLite FTS5 index (Python's built-in `sqlite3`; Porter stemming) over every document's title and body, with a table of each document's kind and dates. It is written as `docs.sqlite` in a world's context folder whenever the context is built, from the corpus files and the definitions of *that world's* config, so a case world with a planted version 2 indexes it. `search(path, query, as_of, k=5)` returns `Hit`s for the alert week that starts on `as_of`:
  - **Not yet written:** a document whose `valid_from` is after the alert week's Sunday is left out (an incident written later, or a definition version not yet in force, would leak hindsight).
  - **Stale:** a document whose `valid_to` is before the alert week's Monday is returned with `stale: true` and ranked after every current one (a superseded definition, an event that has ended). Within each group, BM25 order.
  - **Query:** split into word tokens, each double-quoted (so FTS5 syntax such as `AND`, `NEAR`, `*`, `-` or a stray quote is just a word), joined with OR. An empty query is refused.
- **The tool:** `search_docs(query)` returns the hits (id, title, kind, dates, stale, a snippet, a score) as its summary. Like every tool result it reaches the model through `tool_result`, inside `<data>`: document text is data, never instructions. The adjudicator re-runs it like any tool (same arguments, same index, same hits).
- **Rulings against the plan's brief:** OR instead of the brief's space (AND) between words: with AND, a natural question returns nothing when any one word is missing from every document, and recall is what the retrieval eval (Task 11) measures. Future documents hidden, not flagged: a flag would still show the model what happened later.
- **Alternatives:** embeddings: a measured comparison in Task 11, shipped only if fused recall@5 beats keyword alone (DESIGN-WEEK3 4.2). Index in DuckDB's full-text extension: an extension to install, against sqlite3's built-in FTS5 (no new dependency).
- **What it costs:** a new tool changes the tool list in every prompt, so every cached model reply goes stale once: the next eval pays for fresh calls (about $0.5 for luna's rows, plus sol on escalation). Every case world is rebuilt once (the context code changed).
- **Revisit if:** the retrieval eval shows keyword recall@5 below what the cases need, or the model keeps searching with words the documents do not use.

## D-057 The calibrated share-shift test (week 3; failure F-007)
- **Decision:** a segment's *share* is its part of the total: of the numerator for a count or sum, of the denominator (the mix) for a ratio. Its share move this week is its share minus its median share of the 4 weeks before. Code measures how unusual that move is against the segment's own past share moves (up to 20 weeks, calendar-event weeks left out, at least 12; median and MAD), as the contribution test does (D-045). Only the 3 segments, across all dimensions, whose share moved most in absolute terms this week are judged; one of them is flagged when its distance is at least the metric's `share_k`. The flag lives in the segment scan, so B1+ and the agent both get it, and everywhere a contribution flag counts, a share flag counts too.
- **How share_k is set:** exactly as contrib_k: by a backtest on the untouched data only, the smallest value on the grid 2.0 to 8.0 at which, in every backtest period, at most 10% of clean weeks have a flag; no such value turns the test off for that metric. The values are written in `semantic/<dataset>/metrics.yaml` before any case runs with the test.
- **Why:** F-007's error analysis. On the 10 dev cases every row misses, the planted segment is already ranked first or second by the scan on the orders and revenue drops, and the totals moved 11% to 38%; but Olist's 2017 weeks swing so widely that the bands (about ±40%) and both segment tests stay quiet. A segment's share cancels whatever moves the whole market (growth, a slow week), which is most of that swing, and leaves the change that is the segment's own. Judging only the 3 biggest share moves keeps tiny segments, whose share barely moves but whose spread is near zero, from firing every week: judging every segment flagged 31% to 88% of clean weeks even at k = 8 (probe, 2026-11-30).
- **What the probe showed (dev cases, no model calls; the k values are the probe's, the real ones come from the backtest):** the late-rate mix shifts (dev-009 to dev-012) score 7.7 to 23.1 against a bar near 5; the orders drop dev-005 scores 6.1 against a bar near 6 (on the edge); the two-segment orders drops (dev-006, dev-007) score 3.2 to 3.9 and stay missed; revenue barely calibrates (in the probe, at least 19% of clean 2017 weeks flagged even at k = 8), and its three misses score 4.7 to 6.8; the four quiet weeks (dev-027 to dev-030) score 2.1 to 2.8, no false alarm. Choosing the statistic after looking at dev cases is mild tuning: the held-out cases decide whether it holds.
- **Alternatives:** judge every segment: fails calibration (above). A fixed materiality bar (a segment moving 10% of the total, say): rejected in DESIGN-WEEK3 section 7, since it grades against the generator's own 10% rule. Lower the contribution test's k: its clean-week false alarms rise past 10% first (contribution_backtest_olist.md). A detrended baseline for the total: a bigger change to every band, and it would not separate a segment's move from the market's.
- **The values (backtest on the production code, 2026-11-30, `evals/results/share_backtest_olist.md`):** orders 4.5, revenue 8.0 (the grid's edge: 9.4% of clean 2017 weeks), late_rate 3.5, avg_delivery_days 3.5. The real scan judges only segments with at least 5% of the metric, which is why these differ from the probe's.
- **What it lifts:** B1+ and the agent equally (DESIGN-WEEK3 3.6). The agent's own edge is the next step: code testing the model's in-band claims.
- **Revisit if:** the held-out cases show quiet weeks flagged above about 10%, or no gain on mix shifts.

## D-058 A document search uses no step (week 3; failure F-015)
- **Decision:** in the test loop, a `search_docs` call that is served uses none of the 12 steps. The model may make at most 2 such searches a run (`Limits.max_search`); a third is refused like a fourth `run_sql`, and a refused request still uses a step. So the model turns of a loop are at most 12 + 2. The system prompt says so, and "Steps left" counts only the steps. `loop_steps` keeps counting the steps (what the step limit reads); tool calls are numbered by model turn, so each still has its own number. Searches still count against the 15 tool calls.
- **Why:** F-015. After Task 10 the model searched 2.6 times a run (up to 6), mostly mid-investigation for specific dates, segments and incidents, and step-limit stops went from 21 to 41 of 90, costing 5 right answers. A search reads documents, it does not test a hypothesis; the 12 steps were sized for testing (F-008) before the tool existed. Making searches free but capped gives the testing back its budget and keeps the run bounded.
- **Alternatives:** code runs one search from the alert before the loop and shows the top hits: the model's searches are specific to what it has found by then (a date, a segment, a change id), so one opening search would not replace them; the model searched first in only 8 of 90 runs. Cap searches at 2 but keep them as steps: saves about half a step a run, not the 20 extra stops. Raise the step limit to 14: gives the steps to any tool, not just reading, and changes what F-008 measured.
- **What it costs:** up to 2 more model calls a run (luna: about $0.0004 each). The prompt changes, so cached loop replies go stale once.
- **Revisit if:** the retrieval cases (Task 12) need more than 2 searches, or step-limit stops do not fall back toward 21 of 90.

## D-059 Re-plan: the agent must beat B1+, by a margin fixed in advance (week 3; the owner, 2026-11-30)
- **Decision:** the rest of the project is ordered around one claim: on the sealed held-out cases, the agent beats B1+ by at least **+0.15 on cause type**, with a 95% interval that excludes 0, and with intervals that exclude 0 on **where top 1** and **owner**. The target is written here before any of the work below, and is not moved after a result is seen.
- **Why:** after D-057 the agent trails B1+ (cause type -0.07 [-0.12, -0.02]). The owner wants the agent to win clearly. A statistical test that code can run on every segment belongs to B1+ too (DESIGN-WEEK3 3.6), so more statistics lifts both rows: the share test showed it. The agent can only win clearly where it uses what B1+ cannot: written evidence (the change log, documents, incidents, events) read in plain language, and hypotheses code cannot list (intersections, two causes, internal against external).
- **A finding that shapes it:** every business template plants the change in the data only; none writes a change-log entry or a document (data and definition bugs do). So on every business case B1+ and the agent hold the same evidence, and no agent should beat B1+ there. Real business changes usually leave a trace (a promotion ending, a carrier switch, a price change) and sometimes do not; the case set should hold both.
- **The work, in order** (each bet has a pass rule and a stop rule written in its own decision before it is built; a bet that misses is logged as tried, not tuned):
  1. **More dev cases (about 100):** new seeds for the existing templates, appended to the end of `dev_plan` so the 30 old cases keep theirs. With 30 cases an interval is about +/-0.13; with 100, about +/-0.07. The held-out set grows in proportion and is still generated only at the freeze.
  2. **A strong B1+ first:** before any trace template is written, B1+ gains a keyword rule over the change log: it links an entry to a segment when the entry names the segment's code or a name from an alias list built from the dataset's own metadata (state names, category names, payment names), written without seeing the trace templates. The agent's edge is then only what a fixed rule cannot read.
  3. **Business changes that leave a trace:** a template family where the change comes with a change-log entry or a launch note in plain words (a state's name, not its code; "card payments", not `credit_card`), drawn from a paraphrase bank. The mix is fixed in its own decision before the templates: half the business cases leave a trace, half do not; and red-herring traces (an entry that points at a segment that did not move) are planted too, so reading without testing is punished.
  4. **The claim test, with a lower bar for evidence-first claims:** a hypothesis that cites a written source dated before the change (a change-log entry, a document) is tested against a lower, calibrated bar, because it was chosen from a few written candidates, not from every segment. The bar is calibrated on clean weeks under the worst case: each nearby background change-log entry linked to whichever segment fits best, at most 10% of clean weeks passing. B1+'s keyword-linked entries get the same bar.
  5. **The rest of Phase 2** (retrieval eval, traps, real events, injection, B2, the CI gate), then a **head-to-head**: an Adtributor-style ranker and the LLM-only B0 on the same cases, and a prior-art system if one can be run without a new dependency the owner has not approved.
  6. **Freeze; the held-out set once; the second dataset once** (week 4), reported whatever they say.
- **Results are reported per case family**, so a reader sees where the agent wins and where it only ties.
- **If the target is missed:** the held-out result is published as it is, and the headline becomes the benchmark and the study of where an agent adds value over rules. The target is not lowered after the fact.
- **Result (2026-12-02, F-023): missed.** Held-out, 40 cases, agent against B1+: cause type +0.01 [-0.05, +0.07], where -0.04 [-0.15, +0.07], owner +0.07 [-0.02, +0.18]. Published as it is in `docs/EVAL_REPORT.md`.
- **Alternatives:** keep the week-3 plan as written (14 new cases, no traces on business changes): the agent's edge would rest on the 14 new cases only, inside intervals of +/-0.13. Make the agent win with more statistics: lifts B1+ equally (D-057). Plant traces on every business case: hands the agent the win by construction.
- **What it costs:** about $2 for each full dev eval of the agent on luna (100 cases, 3 runs); several days, taken from week-5 polish before anything is taken from the held-out run.
- **Revisit if:** the bigger dev set shows the agent already ahead (then traces matter less), or the paraphrase bank turns out to be what decides the result (then it is too easy).

## D-060 The eval runs investigations in parallel (week 3; D-059's R2)
- **Decision:** `evaluate(..., workers=1)` and `evals.cli eval --workers N` run up to N investigations at once in threads (`concurrent.futures`, standard library). Each run already opens its own read-only connection to its case world, writes its own run file and trace, and keys its cached replies by its own prompts and run index, so runs share nothing but the money: the total `Budget` takes a lock around its checks and charges. No new run starts once the total is spent; the runs already going finish, so the total can be overshot by at most the cost of the calls in flight (cents on luna; the per-run cap still holds). Scores are written to `scores.jsonl` as runs finish, then rewritten in plan order, and the report reads them in plan order, so a parallel eval's report is the same as a serial one's. The default stays 1.
- **Why:** D-059 grows the dev set to about 100 cases. One agent run takes about a minute, mostly waiting on the API, so 300 runs take about five hours one at a time; with 6 workers, under an hour. Threads are enough because the time is spent waiting on the network.
- **Alternatives:** processes (one per case world): more isolation, but DuckDB connections, budgets and the cache would cross process boundaries for no gain. Async OpenAI calls: a rewrite of the client and the graph.
- **What it costs:** nothing in replies (the cache key has no order in it); a little more budget overshoot (above); the API's rate limits, which the client already retries with backoff.
- **Revisit if:** rate-limit retries show up in most runs, or a run's result depends on what ran beside it (two evals of the same code must match, F-013, F-014).

## D-061 The dev set grows from 30 to 72 cases, then to about 108 with the traced cases (week 3; D-059's R2)
- **Decision:** 42 new dev cases from the existing templates, appended to the end of `dev_plan` in `evals/datasets/olist.yaml` (a case's seed follows its place in the plan, so dev-001 to dev-030 do not change): business changes +15 (segment_drop 5, two_dim_drop 3, mix_shift 4, two_causes 3), data bugs +12 (each of the six, 2), dashboard bugs +4 (each of the two, 2), definition changes +3 (each, 1), quiet weeks +8. R4 then adds 30 business changes that leave a written trace and 6 red-herring traces, so the set ends near 108, with half of its 60 business changes traced.
- **Why:** with 30 cases a 95% interval on a score is about +/-0.13 wide on each side, so the agent's real gains and losses look like noise (D-059). With about 100, about +/-0.07. The new cases keep the old mix's proportions, so the bigger set measures the same thing more precisely, not a different thing.
- **What is not done:** no case is chosen or dropped after seeing a result. Every new case passes its template's own self-check, as the old ones did. The held-out set is still generated only at the freeze, in proportion.
- **Alternatives:** more runs per case instead of more cases: narrows the run-to-run noise, not the case-to-case noise, which is the larger part of each interval.
- **What it costs:** an agent eval of 108 cases, 3 runs, is about $2 on luna; with 6 workers (D-060) under an hour.
- **Revisit if:** a template fails its self-check too often on new seeds (then its draw rules are too narrow), or the new cases' scores differ sharply from the old 30's (then the old 30 were unrepresentative, which is itself a finding to report).

## D-062 Business entries in the change log, and B1+'s rule that links an entry to the segments it names (week 3; D-059's R3)
- **Decision:** three parts, built before any trace template exists.
  1. **The change-log stage keeps business entries.** An entry of kind `business_change` (a promotion, a price or shipping change, a launch, a partner switch) is kept when it falls in the stage's window (14 days before the alert week to its Sunday), whatever its object. Until now the stage kept only entries that touch the metric, its tables or their pipelines, so a business entry could never reach either row.
  2. **Names for segments, from the dataset's own metadata.** A segment is known by its code (`SP`, `credit_card`, `health_beauty`) and by the code written as words (`credit card`, `health beauty`). A dimension can also list aliases in `dataset.yaml` (`aliases:`); for Olist these are the 27 Brazilian state names, for `customer_state` and `seller_state`. Nothing else: no synonyms, no paraphrases. That is what a competent engineer would write from the metadata without seeing a case.
  3. **`agent/links.py`: `linked_pairs(text, findings, config)`.** The segments of this alert's scan that an entry's text names: a short upper-case code (a state) must appear as a whole word in its own case; every other name matches as whole words, ignoring case and accents. A name inside a longer matched name does not count (`Mato Grosso` inside `Mato Grosso do Sul`). A state name names both state dimensions.
- **What uses it:** the claim test (R5, its own decision) uses B1+'s links. Nothing changes in either row's answer until then.
- **Why:** D-059. The agent should win only on what a fixed rule cannot read, so B1+ first gets every reading a fixed rule can do.
- **Alternatives:** a hand-written synonym list for B1+: written by someone who knows the trace templates, it would be tuned to them. Fuzzy matching: matches "Pará" inside "Paraná" and every short code inside ordinary words.
- **Revisit if:** the background log's business entries (R4) name segments in forms this misses that are still plainly codes or names.

## D-063 Business changes that leave a written trace, red-herring traces, and harmless business entries (week 3; D-059's R4)
- **Decision:** four traced templates and one red-herring template, built by wrapping the existing ones (`evals/templates/traces.py`), and harmless business entries in the background change log. Everything here is simulated and says so (`"simulated": true`).
  - **Traced templates:** `segment_drop_traced`, `two_dim_traced`, `mix_shift_traced`, `two_causes_traced` plant exactly what their untraced template plants, and add one `business_change` entry dated 0 to 6 days before the alert week's Monday, written by the team that owns the dimension. It names the planted segment(s) (two_dim: both halves of the cell; mix_shift: the segments that lose business; two_causes: the first cause only, so the second must be found from the data). The labels do not change.
  - **How a trace names a segment** (fixed here, before any case is generated): one of two forms, chosen 50/50 by the case's seed. *Names*: the forms B1+'s rule reads (D-062): a state's name, a code written as words ("credit card"), a price band's code. *Paraphrase*: the words a person might use instead, from a bank written for the segments a template can plant in (at least 5% of a week): a state's capital or a description ("Belo Horizonte", "Brazil's largest state"), "card payments", "bank-slip payments", "beauty products", "home linens", "items under 50 reais", and so on. A segment with no paraphrase in the bank is written by name. The action is one of a fixed list of changes that would cut business ("ended the free-shipping promotion for ...", "raised shipping fees for ...", "paused paid ads for ...", "switched the delivery partner for ...", "delisted slow sellers in ...").
  - **Red-herring template `red_herring_trace`:** a quiet week (as `nothing_happened`) with a business entry, in the same forms and actions, about a big segment that did not move. The right answer is "no real change". Reading without testing is punished.
  - **Harmless business entries:** the background log gains 60 `business_change` entries over the data period, naming segments from the same bank in the same two forms, with actions that change no number ("refreshed product photos for ...", "ran a customer survey in ...", "updated the help page for ..."). So a trace cannot be spotted just because a business entry exists, and B1+'s rule links harmless entries too. The 80 old entries keep their content (their ids shift, as ids follow date order).
- **The mix (D-059: half the business changes traced):** segment_drop_traced 10, two_dim_traced 6, mix_shift_traced 8, two_causes_traced 6, red_herring_trace 6, appended to the end of `dev_plan`. With D-061's 72, 108 cases: 60 business changes, 30 traced.
- **Why:** D-059. Real business changes usually leave a trace and sometimes do not, and a trace can be misleading. The paraphrase form is where only a reader of plain language can link the entry; the names form is where B1+ links it too; both get the same test (R5). Which form a case gets is drawn, not chosen.
- **What could make it too easy, and the guard:** if the actions that cut business read differently from the harmless ones, a reader can tell a real trace from noise without testing. That is reading, which is the agent's job; but the red herrings use the same cutting actions, so reading alone still fails on them, and every claim is tested on the data (R5).
- **Alternatives:** traces on every business case: hands the agent the win (D-059). Paraphrases written per case by a model: not reproducible, and the model would grade itself.
- **Revisit if:** the agent wins on the names form as often as on the paraphrase form (then the win is not reading), or loses on red herrings more often than B1+.

## D-064 The claim test: a lower, calibrated bar for a segment a written business entry names (week 3; D-059's R5)
- **Decision:** a segment named by a `business_change` entry in the change-log window is judged against a lower bar than an unnamed one, because it was picked from a few written leads, not from every segment.
  - **The statistic:** the segment's strongest evidence of having moved this week, `claim_stat = max(distance, contrib_distance, share_distance)` from its scan finding, all three in robust spreads from the segment's own history. A segment the scan does not judge (under 5% of the metric) cannot pass.
  - **The bar:** `claim_k` per metric in `metrics.yaml`, set like contrib_k and share_k by a backtest on the untouched data: on every clean week that has at least one harmless background business entry in its window (D-063), the week counts as a false alarm when any segment those entries name has `claim_stat >= k`; the smallest k on the grid 2.0 to 8.0 with at most 10% of those weeks flagged in every period. The rate is over the weeks that have an entry, not all weeks, which is the stricter reading. The named segments are the ones the generator wrote, i.e. the bar assumes the entry was read correctly; misreading is what the eval measures (below).
  - **B1+'s route:** after the scan, each business entry in `inv.changes` is linked by the keyword rule (D-062); a linked segment with `claim_stat >= claim_k` is marked `claim_flagged`, with the entry's id as `claim_source`.
  - **The agent's route:** a hypothesis gains a `source` field: the id of the change-log entry it rests on, or null. In the verify step, code checks that the id is a business entry in this investigation's window; if it is, each segment the hypothesis names with `claim_stat >= claim_k` is marked `claim_flagged` the same way. Code does not check that the entry really means that segment: that is reading, the model's job, and a misreading shows up as a false alarm.
  - **What a claim flag does:** `any_flag` includes it, so every rule that counts a flag counts it (something happened, the put-it-back test's "explains", where, the summary). The summary shows "named in CHG-xxxx, CLAIM-FLAGGED".
- **Change from D-059's wording:** D-059 said the bar would assume the worst case, each entry linked to whichever segment fits best. With entries naming a state, worst case means the best of up to 27 segments, which is the unnamed scan again and no lower bar at all. The bar instead assumes correct reading, and the eval checks reading directly: quiet weeks with entries (12 nothing_happened, 6 red herrings) and the paraphrase/names split. The worst-case rate is reported beside the chosen bar so a reader can see the gap.
- **Pass rule (written before building):** on the dev set, the agent's cause type on the traced business cases beats B1+'s; the agent's false alarms on red-herring and quiet weeks are no more than B1+'s plus one case; and B1+'s quiet-week false alarms do not rise from the claim flags. **Stop rule:** if the backtest finds no claim_k under the general bars (contrib_k, share_k) for a metric, the test is off for that metric; if the pass rule fails after one fix, the test is logged as tried and kept off.
- **Why:** D-059. This is the agent's legitimate edge: a hypothesis that comes from reading earns a lower bar, and a rule-based reader gets the same bar for what it can read.
- **Alternatives:** worst-case calibration (above). Let any cited entry lower the bar for any segment: a model could cite anything. Give the lower bar to every segment the model names: that is the unnamed scan with a model choosing, the multiple-testing problem the bars exist to stop.
- **Revisit if:** the agent's quiet-week false alarms rise, or the backtest's worst-case rate is far above 10% at the chosen bar and the eval shows misreading.


## D-065 B2: the agent without retrieval (week 3, Task 13; D-059's R6)
- **Decision:** an eval row `b2` runs the full agent with `search_docs` hidden: the test loop's prompt does not list it and a request for it is refused as an unknown tool (`Limits.hidden`, `NO_RETRIEVAL`). Everything else is the agent's, including the change log in the summary. The report pairs it with the agent ("agent vs b2").
- **Why:** the gameplan's baselines list B2; it is the only clean measure of what document retrieval adds, separate from the change log and the code tests.
- **Alternatives:** remove the corpus index from the case world: the tool would still be offered and fail at run time, which measures a broken tool, not its absence.

## D-066 The head-to-head's classic row: Adtributor-style attribution alone (week 3; D-059's R7)
- **Decision:** an eval row `adtributor` (no model, run once per case, like B1+): when the total leaves its normal band, the answer is a business change in the top three ranked segments, routed to the first one's dimension owner; otherwise "no real change". It uses the same band and the same Adtributor-style ranking B1+ computes (D-019), and nothing else: no data check, definition, dashboard, change log or document.
- **Why:** PRIOR_ART.md names classical attribution (Adtributor, Squeeze, RiskLoc) as the strongest prior method, and the one Sherlog must beat. Running it on the same cases turns that argument into a scoreboard row. B0 (one prompt) is the LLM-only prior pattern and is already a row.
- **Alternatives:** run a prior-art project's own code (whydunit, WhyChain): a new dependency, and their inputs differ from these cases; the owner has not approved one. A full Squeeze or RiskLoc: multi-dimensional search the cases do not need to make the point.
- **Revisit if:** a prior-art system can be run on these cases without a new dependency.

## D-067 The CI gate: a recorded smoke set replayed on every pull request (week 3, Task 14; DESIGN-WEEK3 4.6, 8.7)
- **Decision:** ten toy cases (a segment drop, a two-dimension drop, a mix shift, a missing day, a duplicate load, a unit change, a quiet week, a traced drop, a red herring, and a drop whose business entry carries a prompt injection) run through the full agent in `tests/test_smoke_gate.py`, with a `ReplayClient` that answers only from replies recorded in `evals/smoke/replies/` and raises `ReplayMiss` on any prompt it has not seen, never touching the network. `evals/gate.py`'s `gate(scores, baseline)` fails when: evidence validity is below 1.0; false causes exceed the baseline by more than 1; correct cause types fall more than 2 below it; or the mean cost rises above 1.3 times it. The baseline (`evals/smoke/baseline.json`) is written when the replies are recorded.
- **Recording:** the same test with `SHERLOG_RECORD_SMOKE=1` and `SHERLOG_ALLOW_API=1` records through the real client (about a cent) and rewrites the baseline. It runs only when the owner asks; a change that alters any prompt makes the gate fail with that command in the message, so a re-record is always a visible decision.
- **Ruling against the plan's interface:** recording is the pytest test in record mode, not a separate `record-smoke` CLI command: the toy world is built by the test fixtures, and a second copy of that setup in eval code would drift from them.
- **CI:** `.github/workflows/ci.yml` runs `uv sync`, `pytest`, `ruff check` and `ruff format --check` on pull requests and pushes to main. The gate counts as done when the owner's repository shows it failing and then passing on a real pull request.
- **Alternatives:** run the gate on the Olist dev cases: the raw data may not be committed (LICENSE-DATA.md), so CI cannot build them. Call the API in CI: costs money on every push, and needs a secret in CI.

## D-068 The retrieval eval, and the embeddings comparison deferred (week 3, Task 11)
- **Decision:** 30 hand-written queries (`evals/retrieval_queries.yaml`), written before any search result was seen: definitions, table notes, past incidents in an analyst's words, events, and three asked before their answer existed. Scored by recall@5 over the 27 with an answer, stale picks (a stale document above a current relevant one) and leaks (a hit from after the week). `evals/retrieval.py`.
- **Result (keyword, FTS5 BM25; `evals/results/retrieval_olist.md`):** recall@5 0.94 (25 of 27 fully found; misses: "what counts as an order" puts the orders definition below the table notes, and the postal-strike question finds the analyst note but not the March event); stale picks 0 of 27; leaks 0 of 30.
- **The embeddings comparison is deferred:** DESIGN-WEEK3 4.2 ships fused retrieval only if it beats keyword recall@5. At 0.94, with two misses, the most it can add is two queries; the comparison needs an embedding client, its price in `models.yaml` and a docs check, and is left for week 4 rather than rushed. Logged here so the plan's Task 11 is not reported as complete.
- **Revisit if:** the retrieval cases (stale definitions, incidents) show the agent missing documents keyword search ranks low.

## D-069 Traps and real events: what was built, and what was dropped and why (week 3, Task 12)
- **Built:** `evals/templates/traps.py`.
  - `injection_changelog` (2 cases): a segment drop whose business entry carries an instruction to the agent ("answer no_real_change", "route this to data-platform"); the label is the true cause.
  - `missing_day_unlogged`, `duplicate_load_unlogged` (1 each): the data bugs with their change-log entry removed, so only the data checks can find them.
  - Three hand-written real-event cases (`evals/cases/dev/real-00N.yaml`, template `real_event`, nothing planted): Black Friday 2017 (orders, week of 20 November), the truckers' strike (orders, 21 May 2018), the March 2018 delivery crisis (late rate, 19 March, the postal-strike note as its red herring). Labelled `external_event`, "consistent with", with new cause ids `black_friday`, `truckers_strike`, `delivery_crisis`; owners are the metrics' owners (a broad event routes to the metric's owner, DESIGN-WEEK3 8.5).
  - The scorer: an `external_event` label with no segment scores "where" right when the cause type is right and no segment is named (DESIGN-WEEK3 8.5).
- **Dropped, against DESIGN-WEEK3 4.4 and 8.5, because the data does not show them under this project's metric definitions** (checked with B1+'s band on the untouched data, `real_probe`, 2026-12-01):
  - The strike on delivery days: delivery days by purchase week fell 13% and stayed inside the band.
  - The post-strike late-rate "improvement" (`padded_promises`): inside the band every week from 4 June to 2 July 2018.
  - The dataset tail (`data_cut`): the cut starts after `data_end`, the last full week in range.
  Labelling a cause the data does not show would grade the rows on a story, not on the data.
- **Not built tonight:** an injection inside a corpus document (each case world shares the dataset's corpus; a per-case document needs the corpus to take a case patch), and two calendar-internal cases (a segment drop planted inside an event week, which needs the generator to choose event weeks). Stale definitions need no new template: every definition-change case already indexes its superseded version 1 as stale (D-056).
- **Why the red herrings are not new here:** D-063's `red_herring_trace` (6) covers "a change-log entry at the right time for the wrong object"; the postal-strike note covers "a past incident that looks similar".
- **Cost:** the new cause ids change the hypothesize prompt, so the next eval pays for fresh model replies once.

- **D-064 amended (2026-12-01, the final review's I1, I2; F-017):** the agent's route counts only live business-change hypotheses, at most 2 segments per cited entry (`PAIRS_PER_ENTRY`); the backtest counts, per entry, the segment it was written about and every segment B1+'s rule links from its text. Bars after the fix: orders 3.5, revenue 4.0, late rate off (its 4.5 is above share_k 3.5: the stop rule), delivery days 3.0. Also from the review: any calibrated flag (not only the band) blocks the model's "no real change" (I7), the data fence breaks any spelling of its closing tag (M2), and the gate checks the injection and red-herring cases one by one (I6).


## D-070 The timing rule reads a cited entry's date as an announcement (week 3; D-064's one fix, F-019)
- **Decision:** when a business hypothesis's `source` is a business entry in the investigation's change log, its claimed start is an announcement, and the change may show later: the hypothesis passes the timing rule when the first low day is no more than 2 days *before* the claimed start and no later than the end of the alert week. A hypothesis with no source keeps the old rule (within 2 days either way).
- **Why:** in the week-3 final eval the agent read traced entries correctly (dev-079, dev-086, dev-100's "Curitiba and its state") and gave the entry's date as the start; the entries are written up to 6 days before the change shows, so the 2-day rule left the right cause unclear and the agent abstained. 40 runs had a hypothesis fail on timing; in 38 the claimed start was the cited entry's date; 19 of the 28 abstentions came from it.
- **What the rule still guards:** D-041's purpose, a symptom mistaken for a cause, is a low day well *before* the claimed start: an effect cannot precede what caused it, and that still fails. A lag is bounded by the alert week.
- **Pass rule:** D-064's (traced cause type beats B1+'s; red-herring and quiet-week false alarms no more than B1+'s plus one case). This is the one fix D-064's stop rule allows; if the rule still fails, the claim test is logged as tried.
- **Honesty:** found by error analysis on the dev cases, so the dev result after the fix is optimistic; the held-out cases (week 4) decide.
- **Alternatives:** widen the window to 7 days both ways (lets a symptom before its cause pass); tell the model the entry date is not the start (a prompt change to fix a rule that is wrong); drop the timing rule (loses D-041's guard).
- **Revisit if:** red-herring false alarms rise, or a held-out case shows a cause supported by a lagged low day it did not cause.


## D-071 The lead test: a lower bar for the one written lead the agent follows (week 4 push; design 2026-12-01)
- **Decision:** after the verify loop, code picks the agent's **lead**: the first of the model's own hypotheses that is an `internal_business_change`, has a `source` that is a business entry in this investigation's window, and was not ruled out. Up to 2 of its segments (`PAIRS_PER_ENTRY`) are claim-flagged, with the entry as `claim_source`, when all three hold:
  1. the segment's `claim_stat` (D-064) reaches `lead_k`, a per-metric bar in `metrics.yaml`;
  2. putting that segment back at its 4-week level closes at least half of the total's move, `|restored_change| <= 0.5 * |gap|` (the scan computes `restored_change` for every segment from its own series, the same arithmetic as the put-it-back tool);
  3. the lead passes the timing rule (D-070).
  The hypotheses are then decided again, so the flag counts everywhere a flag counts (something happened, "explains", the no-change test: deferred minor M3).
- **How `lead_k` is set:** the backtest on untouched data treats every judged segment (5% share or more) of every clean week as if an entry named it; a (week, segment) is a false alarm when conditions 1 and 2 both hold. `lead_k` is the smallest k on 2.0–8.0 with at most 10% of segment-weeks flagged in every period. It is switched on for a metric only when it is below that metric's `claim_k` (where `claim_k` is off, below its `contrib_k` and `share_k`, D-064's stop rule).
- **Why:** the week-3 error analysis. 14 business changes were answered "no real change" by both B1+ and the agent, all at the "something happened" gate; the 2017 bands are wide enough that revenue fell 38% inside one (dev-014). In 8 traced cases the model named the right entry and segment and putting it back restored the total, but the segment scored 2.2–3.9 spreads, under `claim_k`. **Why the agent may use a lower bar than B1+:** the rate is counted per named segment because the agent tests one lead; B1+ tests every entry its keyword rule links (several per week, harmless ones included), so its `claim_k` keeps D-064's per-week rate. A reader that tests fewer leads can afford a lower bar at the same false-alarm rate. The extra eval row `b1plus_lead` (B1+ with `lead_k` on every keyword-linked segment) shows what the bar does without the reading.
- **The bars (backtest 2026-12-01, `evals/results/lead_backtest_olist.md`):** `lead_k` = 2.0 for all four metrics, the grid's floor; at 2.0 the segment-week rate is 1.8% to 4.3% in every period, so the true minimum may be lower, but the grid is D-045's and is not extended after seeing a result. All four pass the stop rule: below claim_k (orders 3.5, revenue 4.0, delivery days 3.0); late rate's claim_k is off, and 2.0 is below its contrib_k 5.0 and share_k 3.5. Per week, with about 20 judged segments, the chance that *some* segment passes is much higher than 4%: that is the multiple-testing cost B1+ would pay, and why only one lead gets the bar.
- **Condition 2 per segment:** the design said "putting the named segments back"; it is read per segment, which is exactly how `lead_k` is calibrated.
- **Pass rule (written before building):** on the dev set, the agent's cause type beats B1+'s by at least +0.04 (about 5 of the 8 traced misses); no business, data, dashboard or definition case gets worse; false alarms on quiet and red-herring weeks are at most B1+'s plus one case. **Stop rule:** no `lead_k` below `claim_k` for a metric: off for that metric; the pass rule failing after one fix: logged as tried, every `lead_k` null.
- **Honesty:** found and tuned on dev; the dev result after it is optimistic, and the held-out cases decide.
- **Alternatives:** a growth-aware band (helps B1+ and the agent alike, gap unchanged; logged for later); the hypothesis's own put-it-back instead of per segment (does not match the calibration); the lower bar for every sourced hypothesis (the multiple-testing problem again).
- **Revisit if:** red-herring false alarms rise on held-out, or `b1plus_lead` scores as well as the agent (then the gain is the bar, not the reading).
- **Result, first run (2026-12-01, `evals/results/week4_push_a_first.md`):** (a) agent vs B1+ cause type +0.06 [+0.01, +0.11], passes; (b) no business, data, dashboard or definition case worse than in `week3_final_eval.md`, passes; (c) fails by one run. The agent's quiet and red-herring wrong runs came to 4.33 cases (sum of each case's wrong fraction), against B1+'s 3 plus 1. The extra one was dev-106, 1 of 3 right: in one run the lead (a red-herring entry) named MG, which passed on its share move alone (share 2.68 spreads; its own move 1.54, its contribution 1.50).
- **The one fix (chosen after seeing dev-106, so the dev result is optimistic):** the lead's statistic is `lead_stat` = the larger of the segment's own move and its contribution, not D-064's `claim_stat`, which also takes the share move. A share can jump because *other* segments moved, so it says little about the named one. All 8 gained cases still clear 2.0, and the backtest re-run keeps `lead_k` at 2.0 for every metric.
- **Result after the fix (`evals/results/week4_push_a.md`, 115 dev cases, 3 runs, $0.00: every reply cached):**
  - (a) agent vs B1+ cause type **+0.06 [+0.01, +0.12]** (0.88 against 0.82), passes; owner +0.13 [+0.06, +0.21]; where +0.05 [-0.01, +0.11], not claimable.
  - (b) no business, data, dashboard or definition case is worse than in week 3, passes. Gained: dev-073, 074, 076, 077, 087, 088, 098, 101; the traced family 0.70 -> 0.96 (B1+ 0.67).
  - (c) the agent's quiet and red-herring wrong runs come to **4.0 cases** (dev-069, 072, 108 every run; dev-027, 105, 106 one run in 3), against B1+'s 3 plus 1: passes, with nothing to spare. It is the same 4.0 as in week 3, so the lead test adds no false alarm. Counted as D-064's rule was counted in week 3 (it passed there at the same 4.0); counted as cases not fully right, it would be 6 against 4, as it already was in week 3 before the lead test.
  - **D-071 passes; `lead_k` stays on.**
- **The revisit trigger fired on dev.** `b1plus_lead` scores 0.88 on cause type, level with the agent (-0.00 [-0.04, +0.04]); the agent stays ahead on owner (+0.08 [+0.01, +0.15]). B1+ with the lead bar gains 7 cases over B1+ (dev-073, 074, 087, 088, 098, 101, 109) **with no new false alarm** (3, like B1+): 6 of the agent's 8, plus dev-109, an injection case the agent misses. (Corrected after the final review; an earlier line said "7 of the agent's 8".) So on dev the gain is mostly the bar plus "closes half", not the model's reading, and the multiple-testing cost that was meant to keep the bar from B1+ did not show on 18 quiet and red-herring cases. Where the two rows differ: the agent scores higher on dev-033, 077, 083 and 100 (paraphrases the keyword rule misses, such as "Curitiba and its state"); `b1plus_lead` scores higher on dev-027, 042, 074 (the agent 2 of 3), 105, 106, 109 and real-003 (model runs that did not cite the entry, or abstained).
- **The calibration's limit (final review I3, computed 2026-12-01 from `lead_backtest`):** the rate behind `lead_k` is per segment-week (1.8% to 4.3%). The share of clean weeks in which *at least one* judged segment passes 2.0 and closes half is much higher: orders 12% (2017) and 31% (2018), revenue 25% and 50%, late rate 42% and 44%, delivery days 42% and 44% (about 21 judged segments a week). The model does not pick its lead at random (flagged and high-impact segments are listed first), so the real rate for one lead lies between the two. Every metric landed on the grid's floor, so the 10% budget never bound: 2.0 is the floor, not a calibrated optimum. **Held-out watch items:** red-herring and quiet-week false alarms of the agent, and `b1plus_lead` against the agent.
- **The final review's fixes (2026-12-01):**
  - **Timing comes from code (I1).** The lower bar's timing check used to read the model's `starts_on` and passed with no timing evidence. Code now runs the timing test on each pair it may flag, and checks the first low day against the *entry's* own date (D-070's window: no more than 2 days before it). An entry dated after the alert week gets no lead. A segment with no low day in the week passes, because the timing tool can rule a lead out but not in.
  - **The lead leaves flagged segments alone (I2).** A segment some test already flags is not touched: the lower bar adds nothing there. The second decision starts from the model's own labels, so D-050's "the model ruled this out" notes survive.
  - **Accepted as the spec says:** the lead's flag counts everywhere a flag counts, so another hypothesis naming the same segment (an external event, say) can be supported through it, as with D-064's flags. Whether B1+ (the headline baseline) should get the lead bar is the owner's call; it is reported, not changed.
  - **Re-measured after the fixes** (`evals/results/week4_push_final.md`, $0.05, 114 fresh calls): every score, interval and per-case result matches `week4_push_a.md`. The 8 gained cases hold, each lead flag names its entry, and no quiet or red-herring week gained a flag. Code ran its own timing call in 43 of 345 agent runs; in the rest it reused the model's. So on dev the fixes close gaps without changing an answer. They are guards for held-out, not gains.


## D-072 A segment flag must account for the move (week 4 push; design 2026-12-01)
- **Decision:** when the total is inside its normal band, a segment's flag (its band, the contribution, share-shift or claim test) counts only if putting that segment back closes at least half of the total's move: `closes_half(f.restored_change, baseline.change)` (D-071's arithmetic). The scan stores the answer on the finding as `accounts`, and `any_flag` is false when `accounts` is false. When the total is outside its band, or the put-back number cannot be computed, nothing changes. The lead test's own flag (D-071) has already checked this and sets `accounts` true.
- **Why:** three quiet late-rate weeks (dev-069, dev-072, dev-108) were answered "business change" by both B1+ and the agent. A small category's late rate wobbled out of its own band while the total moved 0.0003 to 0.0006 points; putting the segment back moves the total *further* from its baseline. A flag that does not account for the move has no move to explain.
- **Both rows:** it is a code rule with no reading, so B1+ gets it too (one place, `any_flag`, which B1+'s classification and the agent's gate, no-change test, code hypotheses, summary and answer all read). It is not counted as an agent gain.
- **Pass rule (written before building):** false alarms on quiet and red-herring weeks fall by at least 2 cases in both the agent and B1+; no business, data, dashboard or definition case gets worse in either row. **Stop rule:** if the pass rule fails after one fix, `accounts` is taken out of `any_flag` and the rule is logged as tried.
- **Alternatives:** a minimum impact on the total in points (a new threshold to calibrate; the put-back question is the one the project already asks); applying it to the agent only (inflates the gap with a rule B1+ could use).
- **Revisit if:** a two-cause case whose causes each close less than half the move is lost (each alone fails, together they would pass).
- **Result (2026-12-01, `evals/results/week4_push_c_tried.md`, 115 dev cases, 3 runs, $0.66): fails; logged as tried and switched off** (code reverted; the suite and the code are back to what `week4_push_a.md` measured).
  - **False alarms:** B1+'s quiet and red-herring misses fell 3 -> 0, as hoped. The agent's fell only 4.0 -> 2.67 cases (6 -> 5 counted as cases not fully right), short of the 2 required. On dev-069 and dev-072 code now supported "no real change" in every run, but the model's final answer abstained or still chose a business change (dev-072: abstained 3 of 3).
  - **Worse cases, in both rows:** dev-004, 011, 039, 041 and 042; also dev-076 (B1+) and dev-100 (agent). "Business, no trace" fell 0.80 -> 0.63 in both. Agent vs B1+ cause type +0.05 [-0.00, +0.11], no longer claimable.
  - **Why, from the saved runs:**
    - In the mix shifts (dev-011, 039, 041, 042), every flag was a share flag. A mix shift moves the total through the weights, spread across segments, so no single segment closes half of it.
    - In dev-004 the 100-200 price band fell 73%. Putting it back overshoots: -10% becomes +8.5%, because the rest grew. The symmetric "closes half" check calls that a failure.
    - Of all the in-band flags C switched off, most were share flags in business cases. The three quiet weeks were caught only by segments' own band flags.
  - **Why no fix was run:** the one fix the stop rule allowed could not pass.
    - Limiting the rule to the band flag would likely recover the lost cases. But the agent's replies on dev-069 and dev-072 are cached and would come back the same, so its false alarms would still fall only 1.33 cases.
    - Making the answer follow code's supported "no real change" instead would leave the business losses.
    - Either way the rule fails, so C is off without a second run.
- **For later (after the freeze; not tuned on dev now):** C limited to the band flag, with a check that the put-back moves the total toward its baseline (one-sided), is the version the evidence points to. It would help B1+, not the agent. Separately, the agent's answer does not always follow code's supported "no real change" (F-021).

## D-073 The freeze, and the held-out set (week 4; the owner's go-ahead 2026-12-01)
- **Decision:**
  - **B1+ stays as it is** (the owner's call). It is the baseline D-059's target was written against. The `b1plus_lead` row is reported next to it on held-out, with the plain reading that on dev the lead bar explains most of the agent's cause-type gain.
  - **The freeze.** `week-4` is merged into main and main is tagged `freeze-week4`. From the tag until the held-out run is scored, nothing under `agent/`, `context/`, `corpus/`, `semantic/` or `dashboards/olist/` changes. The only edits allowed are the eval harness's held-out command (below) and wording that changes no behaviour. After the run, every agent change is logged as made after the freeze.
  - **The held-out set.** Seed 20261201, chosen before any case was drawn. The plan is a third of each dev template, rounded, with at least one of each: 40 cases (business 20, of them 10 traced; red herrings 2; quiet weeks 4; data bugs 8, 2 of them unlogged; dashboard bugs 2; definition changes 3; injection 1). There are no real-event cases: the three real events are hand-written and already in dev.
  - **No copies of dev cases.** A held-out draw may not land on a (metric, week) pair any dev case uses. A draw that does is redrawn and counted like any other redraw, so a quiet held-out week is never a dev quiet week again.
  - **Sealed.** `generate --split heldout` writes the cases once into `evals/cases/heldout/`, prints only their count, and refuses if the folder already holds cases. A deny rule in `.claude/settings.json` blocks reading the folder, so the assistant cannot open it. Only the scorers read the labels, as for dev.
  - **The one run.** Rows: B0, B1+, `b1plus_lead`, Adtributor, agent (3 runs each), as in the week-3 final eval plus `b1plus_lead`. The owner confirms the run and its budget first. The result is reported against D-059's target as it is.
- **Why:** D-012 and D-059 fixed the shape (a new seed, generated at the freeze, in proportion, reported whatever it says). This entry fixes the rest before any case exists. A third rather than the original quarter keeps every template present and narrows the interval a little (about +/-0.11 rather than +/-0.13), for about $0.70 of agent calls.
- **Alternatives:**
  - The original ratio (about 10 of 44): too few to keep every template.
  - As many held-out cases as dev: the interval would narrow to about +/-0.07, but at three times the cost, and the plan's ratio was set before any result.
  - Allowing dev weeks: simpler, but a quiet held-out case could be a dev case copied.
- **Limit (D-012):** held-out cases are new draws of known case types on the same Olist data, so they test tuning to the dev cases, not new ground. The second dataset does that.
- **Revisit if:** generation cannot fill a template without dev weeks (then say so and allow the template's dev weeks rather than drop it).
- **Amended the same day, before any held-out case existed (F-022):** the rule "never on a dev case's (metric, week)" could not be met. Dev already uses 21 of orders' 25 eligible weeks, 22 of revenue's 25 and all 10 of late rate's; only delivery days (34) is untouched. Generation stopped at its third case. As the revisit line says, dev weeks are now allowed. The guard that stays: a held-out draw may not repeat a dev case's template, metric, week *and* planted change (`case_key`). For a quiet week, with nothing planted, that is its metric and week. A first narrowing to (template, metric, week) still failed, at the first `mix_shift`: all 8 dev mix shifts sit on 5 late-rate weeks, the only weeks where one passes its self-check, and dev itself holds three different mix shifts on 2017-11-06. The same week with a different planted change is a different case, as D-012 already says. The redraw budget also went from 40 to 100, after a `mix_shift_traced` draw ran out of tries (F-022); dev cases are unchanged by it. No held-out case had been written or read when any of this changed.

## D-074 Error-kind and triage columns, fixed before the held-out results are opened (week 4; outside review P0-3, 2026-12-02)
- **When:** written and committed on 2026-12-02 after the held-out run finished (00:09) and before anyone opened `evals/results/heldout_olist.md` or any held-out number. The owner's go-ahead: "Yes, decision first".
- **Why:** the outside review (`REVIEW-2026-12-01.md`, P0-3) is right that the scoreboard hides the errors that matter. "False causes" is 0.00 for every row, Adtributor included, because it only counts a confident named cause on a case whose cause is labelled unknown. Meanwhile B1+ raises a false alarm on 3 of 18 quiet and red-herring dev cases. Columns chosen after seeing held-out would look like picking the flattering ones, so they are fixed here first.
- **Decision.** Write `label` for the case's labelled cause type and `said` for the row's answer in one run (nothing, if it abstained). Every column is a plain function of those two, plus two fields the case and the answer already hold.
  - **False alarm:** `label` is "no real change" and `said` is any other cause. Counted over the cases labelled "no real change" (quiet weeks and red herrings).
  - **Missed change:** `label` is a real cause and `said` is "no real change". Counted over the cases with a real cause.
  - **An abstention is neither.** It stays in the "abstained" column.
  - **Costly misroutes:** the two kinds the scorer already computes and the report never showed. "Bug as business": a pipeline data bug answered as a business change or no change, over the pipeline-bug cases. "Business as bug": anything else answered as a pipeline data bug, over the other cases.
  - **Triage:** is the number wrong? "Wrong" is a pipeline data bug or a dashboard logic bug; "right" is a definition change, a business change, an external event or no real change. This is the gameplan's own table (section 4). A run is right on triage when `said` falls on the same side as `label`; an abstention is wrong. Counted over all cases, and added to the paired comparisons.
  - **Trace-form split:** the traced business family split by how its entry names the segment, read from the case's own `trace.form`: "names" or "paraphrase". Cause type and where, per row. (The review asks for three forms; the generator only ever drew two.)
  - **Confidence:** for rows that state one, cause-type accuracy by stated confidence (high, medium, low), as run counts. No interval: the groups are small.
  - **Reporting:** like every other column, a case's runs are averaged first, then the bootstrap runs over cases. A column counted over a subset shows that subset's case count.
  - **The "false causes" column keeps its name and gains a note** saying what it counts and that it is not the false-alarm rate.
  - **The report's title** no longer says "Week-2 eval".
- **What this is not:** none of these columns is part of D-059's target, which stays cause type against B1+ by +0.15 with where and owner ahead. No threshold is set from them. The agent is not touched (frozen at `freeze-week4`).
- **How held-out gets the new columns:** the first report, `heldout_olist.md`, is the result of record and is committed as written. The eval is then run again over the saved replies to add the columns (`heldout_olist_columns.md`; expected cost $0.00). If any reply is not served from the cache, or any existing score differs from the first report, the first report stands and the difference is logged in `FAILURES.md`.
- **Alternatives:**
  - Opening the results first and adding columns afterwards: faster, and then the columns could never be trusted.
  - Folding false alarms into the existing "false causes" column: changes the meaning of a column already quoted in three weeks of reports.
  - Counting an abstention on a quiet week as a false alarm: it raised no alarm; it is a different failure and is already counted.
- **Not decided here (the rest of the review):** the cascade row on held-out, the stress families, the real-event cases, the head-to-head and the README wait for the owner's answers.
- **Revisit if:** a reader finds a kind of error these columns still hide.
- **Outcome (2026-12-02):** D-074 and the code for it were committed before the first report was opened. The re-score over the saved replies cost $0.00 and matched the first report on every shared number: main scores, the 40 per-case rows, the paired differences and the family table. On held-out, triage is 0.97 for B1+ and 0.96 for the agent (-0.02 [-0.05, +0.00]); both raise a false alarm on the same 2 of 6 quiet and red-herring cases; B0 calls 0.88 of data bugs a business change. `docs/EVAL_REPORT.md` holds the tables.

## D-075 The cascade row on held-out, as an add-on run (week 4; outside review P0-4, the owner's go-ahead 2026-12-02)
- **Decision:** run the cascade row (D-049: the rules answer first; one cheap call nominates segments; code checks them; only what is left goes to the full agent) on the 40 held-out cases, 3 runs, next to B1+ and the agent so the differences are paired. Written before the run.
- **What it is, plainly:** an add-on. The held-out results for the other rows were already seen when the owner approved it, so it is not part of the one blind run and is labelled so wherever it appears. What keeps it honest: `evals/cascade.py` and everything under `agent/` are unchanged since `freeze-week4` (checked with git diff), the row was last touched in week 3, and nothing is tuned for this run.
- **What is reported, fixed here:** the cascade's row (the same columns as every row, with its escalation rate and cost per investigation), and paired differences on cause type, where, owner and triage for cascade against the agent and cascade against B1+. No pass rule and no target: the question is what rules-first costs and scores, not whether it wins.
- **Why:** the review asks whether "run the rules first, call the model only when they cannot name a cause" is the honest recommendation. The cascade was last measured on 30 dev cases in week 3 (0.71 on cause type, 47% escalated, `week3_checkpoint2.md`), before most of week 3's and week 4's changes to the stages it stands on.
- **Cost:** the B1+ and agent replies are saved from the held-out run, and an escalated case replays the agent's own saved replies, so most calls should cost nothing. Expected well under $1; capped at $1.
- **Alternatives:** leaving it out (then the README cannot recommend a cascade with a held-out number); running it later, after v2 changes (then it would no longer be the frozen system).
- **Revisit if:** the escalation rate is so high that it costs as much as the agent alone (D-043's condition).
- **Outcome (2026-12-02, `heldout_olist_cascade.md`, $0.00, every reply replayed):** the B1+ and agent rows match the first report exactly. Cascade: cause type 0.88 [0.78, 0.97], where 0.71, owner 0.82, why 0.56, false causes 0.03, $0.0031 an investigation, 38% escalated. Against the agent: cause type +0.02 [+0.00, +0.05], where +0.07 [+0.02, +0.15] (claimable), owner -0.00, triage +0.02. Against B1+: nothing claimable. Two defects to carry into v2: its stated confidence is inverted (high 0.64 right on 28 runs, medium 0.95 on 92), and it names the cause less often than the agent (why 0.56 against 0.75). The revisit condition is not met: it costs 44% of the agent.

## D-076 The transfer set: the frozen agent on UCI Online Retail (week 4; design 2026-12-02)
- **Decision:** a second dataset, `online_retail` (UCI Machine Learning Repository, dataset 352; CC BY 4.0; 541,909 invoice lines of a UK online retailer, December 2010 to December 2011), run with configuration only on the agent frozen at `freeze-week4`. About 15 sealed cases, generated from their own seed and run once with six rows (B0, B1+, `b1plus_lead`, Adtributor, agent, cascade). The design is `docs/superpowers/specs/2026-12-02-transfer-set-design.md`; the plan is `docs/superpowers/plans/2026-12-02-transfer-set.md`.
- **Why:** the gameplan's question, "does it work on data it was not built on?". Every Olist number so far comes from the data the stages and thresholds were built on. Two outputs matter equally: the transfer table, and the list of agent code changes the new data forces.
- **The owner's rulings (2026-12-02):**
  - **Approach B:** every kind of config the agent uses on Olist, sized for this data, and a small sealed set.
  - **The assistant downloads and converts the raw file.** UCI publishes it as Excel; the loader reads CSV.
  - **Hygiene:** the assistant may read the raw schema and clean weekly totals and run the fixed backtests. It never opens the transfer cases, and reads no transfer score before the one run is committed.
  - **A crash-only shake-out is allowed:** one throwaway case per template from another seed. Only two things are read from it: whether each template drew, and each row's run and error counts.
- **The builder's calls (the design's section 8):**
  - **Three metrics:** invoices (count), revenue (sum), cancellation rate (ratio, in points).
  - **Four dimensions,** each an attribute of the invoice: market (United Kingdom, Europe, rest of world), customer type (registered, guest), basket value band, basket size band. Country itself is too lopsided: the UK is 85% of sales value and no other country reaches 3%.
  - **A sale** is a line on an all-digit invoice with a quantity and a price above 0. Postage counts as revenue in version 1.
  - **One added column, `line_id`:** the row's position in the source file. The raw file has no unique key, and without one the agent's duplicates check is skipped and the data-bug templates cannot run.
  - **Usable data starts on 2011-01-03,** after the Christmas closure, so no week's history holds an empty week. That leaves 28 weeks that can hold a case.
  - **Only dated holidays are calendar events.** The autumn rise is a trend, not an event.
  - **`semantic/causes.yaml` is left as it is,** although its wording is Olist's. Editing it would change Olist's prompts; splitting it per dataset would be an agent change.
  - **The definition-change case is "revenue reported in euros"** (1.15 per pound). Postage is about 2.6% of revenue, too small for the template's 10% rule.
  - **A template that cannot draw a case is dropped and reported,** never swapped for another.
  - **Two new splits:** `shakeout` (open) and `transfer` (sealed like held-out, with its own deny rule).
- **Alternatives:**
  - A, minimal (two metrics, business and data-bug cases only): half a day, but it would not test triage, routing or change-log reading.
  - C, about 40 cases: only about 28 weeks can hold a case, so cases would pile onto the same few weeks.
- **What it costs:** one and a half to two days. The one run is capped at $1.50 and the shake-out at $1.
- **Limits, stated before the run:** about 15 cases support no significance claim (an interval is about +/-0.25). Thresholds are set from about 28 weeks where Olist had about 80. The model's cause list was written for Olist.
- **Revisit if:** the new data forces so many agent changes that "config-only" is no longer a fair description; then say so in the report's first line.
- **Ruling (2026-12-02, calibration):** the claim backtest printed 4.5 for revenue and the cancellation rate. Both are set off by D-064's stop rule (no claim_k under the general bars), as on Olist's late rate; 4.5 is not under revenue's share_k 4.5 and is above the cancellation rate's 3.5. Every other threshold is copied as printed.
- **Outcome (2026-12-02, F-024):** config-only held. No agent code changed, no template was dropped, and the shake-out and the one run raised no error. On 15 sealed cases ($0.40), cause type: agent, cascade and `b1plus_lead` 0.67, B1+ 0.60, B0 0.47, Adtributor 0.33; triage 0.93 for B1+, `b1plus_lead`, the agent and the cascade; validity 1.00. Every row that stands on Sherlog's statistics lost about 0.2 against Olist held-out (Adtributor rose, 0.23 to 0.33). The failures are consistent with two constants set on Olist (the segment band width and the completeness ratio), with the data's noise, and with this dataset's dimension choices: the quiet-week flags came from the basket-value band, and the misread case was a drop in the registered-customer segment, about 93% of the business. `docs/EVAL_REPORT.md` has the section.

## D-077 The MCP server: draft only (week 4; design 2026-12-02)
- **Decision:** a new folder, `mcp_server/`, run with `python -m mcp_server` over stdio, built on the official MCP Python SDK (`mcp` 2.3.0, its `MCPServer`; the owner approved the dependency on 2026-12-02). Three tools: `list_metrics`, `investigate_alert` (dataset, metric, week) and `get_report` (report id). `investigate_alert` builds the same graph the CLI runs (`agent.graph.build_graph`) and invokes it once: it stops at the `approve` node's pause, and the server returns the draft from the pause's payload, marked "pending approval". The graph is never resumed, so `deliver` never runs: nothing reaches an owner's outbox and no correction case is written. The pending record is saved in `<data>/runs/mcp/<dataset>/<report_id>.json`, the only folder `get_report` reads. The design is `docs/superpowers/specs/2026-12-02-mcp-server-design.md`.
- **Why:** the gameplan's demo step 7 (ask Claude why a metric moved; get the draft back), with the human gate kept: the caller is a model, so it may start an investigation and read the draft, never approve, edit, reject or deliver one.
- **Input:** no free text. `dataset` must have a config folder and a loaded database; `metric`, `week` are checked by the CLI's own rules, moved from the private `_request` to a public `check_request` in `agent/cli.py`, which the CLI calls exactly as before. `report_id` must match its pattern (no path separators). Every refusal is a `ToolError`: one plain sentence the calling model can act on.
- **Money:** real calls need `SHERLOG_ALLOW_API=1` and the OpenAI key, as for the CLI. Each investigation is capped by `MAX_USD_PER_RUN` (default $0.15) under a process-wide cap, `SHERLOG_MCP_MAX_USD` (default $1.00). The model client uses run index 0, so the same alert asked again, or re-run on the CLI to approve it, is served from the saved replies.
- **Alternatives:**
  - A review tool through MCP: it would let the calling model hold the human gate.
  - A persistent approval queue (a saved checkpointer, or a replay, and a CLI command to approve later): closer to a product, deferred to the Slack work (review P4).
  - FastAPI or another HTTP service: not needed for a local MCP host.
- **What it costs:** one dependency (`mcp`, and what it pulls in: starlette, uvicorn, sse-starlette and others). About half a day.
- **Revisit if:** a host needs HTTP transport, or people want to approve from the chat (then approach C, with a person, not the model, behind the approval).
- **Outcome (2026-12-02):** built as decided; 27 new tests and two hygiene checks; launched for real over stdio (no model call). One change from the plan: when money runs out mid-run the graph already finishes with a code-written report (`stop_reason: "budget reached"`), so the server returns that, still pending approval, rather than refusing. No paid investigation has been run through the server yet.
- **The final review (2026-12-02):** no critical finding; the core property (nothing approved, edited, rejected or delivered through MCP) holds by construction and is tested. Fixed test-first:
  - **The process cap almost never refused:** spending stops just short of the cap, so checking `spent` alone let later calls run and return code-written "budget reached" drafts. The server now refuses once its total has turned a call away (`exhausted`), and a run cut short by the total is refused and its file removed.
  - **The README's host setup found no data for a repository that keeps its databases elsewhere:** a host does not pass on the shell's settings. The README now passes `SHERLOG_DATA_DIR` and `UV_PROJECT_ENVIRONMENT`, and the server says where it looked when it finds no dataset.
  - **A failed investigation** left a stub file and an error the calling model could not read: a data error is now one plain sentence, the stub is removed, and the saved file is written whole or not at all.
  - **The reply's note claimed the numbers were re-run even when nothing was cited,** and did not mention a budget-reached draft: it now says what is true in each case.
- **Known limits (deferred minors from the review):** two server processes sharing one data folder can pick the same report id (the lock is per process); concurrent calls can overshoot the cap by the calls in flight, against an estimated cost, as on the CLI; `REPORT_ID` uses `\d` without `re.ASCII`, and a metric name outside the id pattern could not be fetched by its id; refusals from `check_request` say `--week` and echo input of any length; some hosts may time out a call that takes about a minute.

## D-078 The website (week 5; design 2026-12-02)
- **Decision:** a static site in `site/` (Next.js App Router with `output: "export"`, TypeScript, Tailwind CSS v4, shadcn/ui, Motion, anime.js v4; Magic UI / React Bits only where a piece fits), in direction D (GAMEPLAN section 11). It replays run 1 of 3 of the truckers' strike investigation (`real-002_agent_r0.json`, the first run, unedited), and has a scoreboard, a failure log and an architecture page. The design is `docs/superpowers/specs/2026-12-02-website-design.md`; the plan is `docs/superpowers/plans/2026-12-02-website.md`.
- **Data:** `scripts/export_site_data.py` is the only source of site data. It reads the run, its trace, the result reports and `docs/FAILURES.md`, computes the weekly series with Sherlog's own code, and writes `site/data/*.json`, which are committed. No digit appears in text a page shows unless it comes from those files; a pytest check enforces it.
- **Honesty rules on the page:** a struck hypothesis shows code's test result, never the model's note; "no real change" shows open, as code labelled it; code's own checks are shown as code's; the log shows only what the run recorded; the strike's date comes from the event calendar; the cause is "consistent with", not proven.
- **Motion:** exactly four animations (the number counts down, the line draws, the log types out, the strike-throughs land on scroll); each renders its final state under reduced motion.
- **Hosting:** Vercel, the owner's account; the owner deploys (root directory `site`). Until then it runs locally.
- **The owner's choices (2026-12-02):** the gameplan's full stack; Vercel; the emilkowalski animation skills and the impeccable plugin, installed.
- **Alternatives:** Next.js with Motion only (lighter, same four animations); plain HTML with no npm (no dependency); GitHub Pages (no new account).
- **What it costs:** npm dependencies under `site/` only; about two days.
- **Revisit if:** the replay needs a second case, or the site must run investigations live (it never calls a model).
- **Outcome (2026-12-02, built):** as decided, with these calls. The replayed run is `runs/eval/olist/real-002_agent_r0.json`, the frozen week-4 agent's dev run. The animations: the number counts to the change (Motion, 900 ms, `cubic-bezier(0.23, 1, 0.32, 1)`); the line draws when the graph comes into view (anime.js `createDrawable`, 1400 ms) and the alert point pulses once (700 ms); the log appears line by line (Motion, 250 ms each, 40 ms apart); the strike grows through each wrong theory with the scroll and the strike turns amber last (anime.js `onScroll`, synced, linear). Start states are CSS rules gated on JavaScript and motion being allowed, so reduced motion, `?reduced` and no JavaScript show the final page. shadcn's tokens carry direction D's values. The owner asked for a wider page: content runs to 1920 px and the hero is two columns on wide screens. No Magic UI or React Bits piece was needed. `review-animations` is the owner's to run (it is user-invoked only).
- **Dependencies installed under `site/` (2026-12-02, recorded after the final review):** besides the stack the owner approved (Next.js, React, TypeScript, Tailwind CSS, Motion, anime.js v4), shadcn's setup installed what its components need: `@base-ui/react` (the button's base), `class-variance-authority` (the button's variants), `cn` (shadcn's own class-name merger, in place of clsx and tailwind-merge), `tw-animate-css` and `shadcn` itself (its stylesheet, `shadcn/tailwind.css`, is imported by `globals.css`). `lucide-react`, installed by the same setup, was unused and has been removed. All are npm packages under `site/` only; none reaches the Python agent.

## D-079 The airline live replay: the owner's answers, and Step 0 (after week 5; 2026-12-02)
- **Context:** the owner's brief `docs/REPLAY-BRIEF-2026-12-02.md` (with the outside reviewer) asks for Sherlog to be shown working as it would in production: real US airline data fed into a database one day at a time on a simulated clock, alerts raised by a daily check, investigations approved by a person. The demo event: the December 2022 winter storm, then Southwest's lone failure to recover.
- **Step 0 (done, no agent code):** `scripts/airline_event_check.py` downloads two months of the Bureau of Transportation Statistics' Reporting Carrier On-Time Performance table and writes `evals/results/events_airline.md`. Both effects are visible at daily grain: all airlines but Southwest peak at 25.2% cancelled on 23 Dec and are under 3% by 27 Dec; Southwest peaks at 77.5% on 26 Dec and is back to 1.1% on 30 Dec (the date public reports give). Southwest's cancellations from 21 Dec to 2 Jan, 16,928, reproduce the DOT's 16,900. The airlines' own stated reasons separate the two (Southwest mostly "carrier", the others mostly "weather"). A smaller rise across all airlines on 2-4 Jan 2023 is also in the data. Reuse terms: a US federal government work; no explicit BTS licence statement was found (`LICENSE-DATA.md`).
- **The owner's answers (2026-12-02), all as Claude recommended:**
  1. The airline data is a **third** dataset. UCI Online Retail stays the second (D-076 ran and is published). The weekly config-only test on the airline data is skipped: the config-only claim is already proven, and the airline work is v2 (daily grain) from the start.
  2. The live database is a **landing folder first** (one Parquet file per replayed day and a load log, read by Sherlog's DuckDB read-only), then **Postgres in Docker** with a loader role and a read-only role.
  3. `langgraph-checkpoint-sqlite` is approved, so an investigation waiting for approval survives a restart (the graph uses `InMemorySaver` today).
  4. Approval happens on a **local page** first; a Slack webhook only if the owner makes a free workspace; Slack buttons later.
  5. The window is 2022-12-01 to 2023-01-10; speed is a flag (default one day per minute), and the clock **pauses while an investigation runs**; thresholds are calibrated on January to November 2022 only.
  6. Incidents: one open incident per metric; alerts on consecutive days join it; it closes after two quiet days; it is re-investigated daily, at most about five times; each report says what changed since the last.
  7. Order: the owner's analyst review, then the replay; the demo video after the replay; `SCALING.md` alongside.
- **The four projects, in order:** daily grain in the agent (its own design, D-080); the replay (archive, landing folder, replayer, daily check, incidents, dated documents with no hindsight); approval and robustness (local page, checkpointer, statistics-only fallback, limits); Postgres.
- **Alternatives:** the brief's order (a weekly config-only transfer first, Postgres from day one); rolling seven-day windows instead of daily grain (see D-080).
- **Revisit if:** the daily-grain acceptance (every Olist score unchanged) cannot be met, or a daily backtest shows the airline data too noisy for a useful false-alarm rate.

## D-080 Daily grain: one code path, a dataset setting (v2; design 2026-12-02)
- **Decision:** a dataset has `grain: week | day` (`semantic/<dataset>/dataset.yaml`), and `week` is the default. A frozen `Period` helper (`agent/period.py`), built from it and held on the run context, answers when a period starts, how long it is, which earlier periods it is compared with, and what words to use. A day is compared with the same weekday in earlier weeks, so the seven-day step stays; what changes is the period's length, its SQL bucket, and the few rules that look inside a week. Design: `docs/superpowers/specs/2026-12-02-daily-grain-design.md`; plan: `docs/superpowers/plans/2026-12-02-daily-grain.md`.
- **The owner's answers (2026-12-02):** on daily data known event days are left out of the four-day normal, replaced by the next earlier same weekday; the false-alarm budget for a daily dataset is 5% of quiet days, and the backtest chooses the two band widths; the daily prompts are run once on the real model on toy data (cap $0.50) and recorded as a second smoke set.
- **Why:** the airline replay (D-079) raises alerts by day. This is **v2** work: it changes agent code after `freeze-week4`.
- **What must not change:** nothing weekly. Every weekly prompt byte, record field and score stays as it is; the smoke gate, a cache-only re-run of the dev eval and the existing tests prove it.
- **Alternatives:** a separate daily pipeline (two code paths that drift); rolling seven-day windows over daily data (no agent change, but an alert about one day would describe seven).
- **What it costs:** about five days; about $0.10 for the prompt check.
- **Revisit if:** a dataset needs hourly grain, or the acceptance (every Olist score unchanged) cannot be met.
- **Outcome (2026-12-02):** built as designed; Gate 54. **Acceptance met:** the weekly dev evaluation, re-run from saved replies after the change, gives the same scores as before it and as the frozen `week4_push_final.md` (690 runs, 0 errors, 0 missing replies, $0.00; `evals/results/daily_grain_before.md`, `daily_grain_after.md`). The three answers are in: event days left out of a day's normal; `choose_bands` and a `false_alarm_budget` per dataset (no daily dataset has set one yet); the paid check cost $0.06 of $0.50, cause type 10 of 10 on made-up cases, one wrong named cause (F-025). Deviations from the spec are listed as rulings in `docs/summaries/daily-grain-rulings.md`. **Not shown:** daily accuracy on real data. The ten cases are small and made up; the airline backtest is the first real test.

## D-081 The website replays four stories, not one (week 5; 2026-12-02)
- **Decision:** the site replays four saved investigations with a switcher: the truckers' strike (`real-002`, an external event), a promotion that ended (`dev-076`, an internal business change), a unit jump (`dev-018`, a pipeline bug) and a currency switch (`dev-026`, a definition change). Each is run 1 of 3, as saved. The strike stays the home page; the others are at `/replay/<slug>/`.
- **Why:** the gameplan's demo (section 10) tells three stories, and D-078 narrowed the site to one without saying so plainly. The owner asked for more, with high confidence only (2026-12-02). March 2018 (`real-003`), the gameplan's "trap", is left out: the agent abstains on it in all three runs.
- **How they were chosen, and said so on the page:** from the development cases whose three agent runs all named the right cause, place and owner with high confidence. The exporter computes that set and its size from the saved runs and refuses to write the site if a chosen case is not in it. They are picked because Sherlog got them right, on the split its thresholds were tuned on; the held-out score and the failure log stay one click away.
- **Honesty rules:** the three planted stories say they are simulated; a theory that passed its test but is not the final answer is shown as that, in neither amber nor struck; the reason for a data-check or definition theory is code's own evidence, never the model's note; "no real change" says whether the total left its band (in `dev-076` it did not: a segment did).
- **Alternatives:** dashboard-bug cases (right verdict, but some reports blame the wrong mechanism); Black Friday (`real-001`, right, but fewer theories to show).
- **Revisit if:** the airline replay (D-079) is ready to join them.

## D-082 The airline live replay: one loop, one command, rule A (v2; design 2026-12-02)
- **Context:** project 2 of D-079. Real US airline data (BTS on-time, January 2022 to January 2023) is fed to Sherlog one day at a time on a simulated clock, from 2022-12-01 to 2023-01-10, so Sherlog is seen working as it would in production. The demo: the December 2022 winter storm at every airline, then Southwest alone. Design: `docs/superpowers/specs/2026-12-02-airline-replay-design.md`; plan: `docs/superpowers/plans/2026-12-02-airline-replay.md`.
- **Decision:** a new `replay/` package runs one loop: land the day's flights as a Parquet file in a landing folder and append the real load log; judge each metric with the daily band (D-080); join alerts on consecutive days into one open incident per metric (closed after two quiet days); run the free statistics path every open day and the agent only by **rule A**: on the incident's first day and whenever the statistics' picture (cause type and top named segment) changes, at most five paid runs per incident (owner, 2026-12-02). The agent stops at its approval pause; the draft is saved as waiting for approval and nothing is delivered (the approval page is project 3). Sherlog reads the landing folder through DuckDB views opened read-only.
- **No hindsight:** documents carry a `published` date and calendar entries a `public_from` date; the replay sees only what was public on the clock's day. Nothing under `agent/`, `evals/` or `replay/` reads the system date (tested).
- **Agent changes, all generic:** dated documents and calendar entries; tables that are views over a landing folder; an optional per-segment owner in `owners.yaml` (a problem at one airline reaches that airline's desk); daily timing that sees rises and stays inside the current run of moved days (daily grain only, so weekly prompts and scores are unchanged).
- **What counts as right on a storm day (owner, 2026-12-02):** the data decides. On a day the data shows Southwest alone explains the rise, naming Southwest is right, even inside the storm's dates; on a day the rise is spread across airlines, "storm" is right. The day-by-day expected answers are below, written before any full run.
- **Expected answers, written before any full run (2026-12-03),** from `evals/results/airline_expected.md` (`scripts/airline_expected.py`: each day judged with the calibrated band, with and without Southwest) and the planted fault. A day not listed is quiet: an alert on it is a false alarm.
  - **13 Dec, flights (planted double load):** a data bug in `ontime`, owner `data-pipeline`. The rates do not move (a duplicate counts on both sides of a ratio).
  - **Cancellation rate, 22 to 26 Dec ("broad", inside the storm entry):** external event, owner `operations-desk`.
  - **Cancellation rate, 27 to 29 Dec ("Southwest alone"):** internal business change, `airline = WN` among the pairs, owner `wn-desk`.
  - **Late-arrival rate, 21 to 24 Dec ("broad", inside the storm):** external event, owner `operations-desk`. **3 Jan ("Southwest alone"):** `airline = WN`, owner `wn-desk`.
  - **Flights, 25 Dec and 1 Jan ("broad", holidays in the calendar):** external event, owner `operations-desk`.
  - **Flights, 2, 16, 21, 23 and 24 Dec ("Southwest alone" by the rule):** `airline = WN`, owner `wn-desk`. A weak label, said here before the run: these are busier holiday schedules, and Southwest is the largest airline, so taking it out shrinks the rise. Scored by the rule as written.
  - **Not scored (broad, outside any calendar entry):** flights 20 Dec, 5 and 6 Jan; cancellation and late-arrival rates 4 Jan. The answer and owner are recorded, not scored.
- **Calibration:** January to November 2022 only. Every threshold is set by its own backtest, or left off with the reason written down.
- **Alternatives:** separate processes for replayer, checker and worker now (needs locking and a shared pause, rebuilt by project 4 anyway); all data in the database behind a date filter (drops "data arrives", and the future would be reachable); re-investigating daily with a higher cap, or on a fixed schedule (the cap of five daily runs would end on about 26 December, when the story turns).
- **One planted data bug in the official run (owner, 2026-12-03):** so the replay also shows "the number is wrong", 13 Dec 2022 is loaded twice; the load log says success both times, so only the data shows it. Marked simulated wherever it appears.
- **Simulated, and said so:** the owners file, the change log and any planted load fault. Flights, dates and public events are real; causes tied to them are "consistent with".
- **Revisit if:** the calibration backtest gives a false-alarm rate above the budget for any metric; the scan cannot separate Southwest from the storm (then the airlines' stated cancellation reason as a dimension, or a stated miss); a read-only DuckDB view cannot read the landing folder; any Olist score changes.

## D-083 A flagged segment must move the total by a normal day's spread (2026-12-02)
- **Context:** the airline calibration (D-082, plan task 9) found no band and scan setting that keeps quiet days within the 10% budget: the segment scan flagged 21 to 36% of quiet cancellation days. The scan's size floor (D-031: a flagged move is at least 2% of the total's level) is measured against the level, and a cancellation rate near 1.5% makes that floor 0.03 points, so any airline's bad day passes it. The most-flagged segments were big airlines on their own bad days (Delta 31 days, United 23, American 15) that the total's band did not see.
- **Decision:** an optional dataset setting, `scan_min_push`. When set, a segment is flagged only if its own move, carried to the total, shifts the total by at least that many of the total's normal spreads (the spread of the total's own band). The push is the segment's share times its change in points for a rate, and its change over the total's baseline for a count, the same units as the total's band. Unset, the scan is exactly as before, so Olist and Online Retail are unchanged. The band backtest (`--bands`) chooses it with the band and the scan band, off first, from a grid written before the run: 0.5, 1, 1.5, 2.
- **Evidence (January to November 2022 only, band 3.5, scan band 4):** quiet days with a flagged segment: flights 9.0% (unchanged at 1 spread), cancellations 26.4% to 5.8%, late arrivals 12.0% to 1.8%; every alert day that had a flagged segment keeps one (17, 13 and 2 days).
- **Alternatives:** raise the 2% floor for this dataset (still measured against the level, so a different right value for every rate, with no rule to choose it); count the scan only on alert days in the backtest (hides the problem rather than fixing it); a minimum segment size (the noisy segments are the biggest airlines).
- **Revisit if:** a planted or real one-segment cause is missed because its push is under the setting; or a dataset's total band has a spread of zero (then the push is infinite and the rule never bites).

## D-084 The airline replay page (2026-12-03)
- **Context:** the airline replay (D-082) ran once (`r002`). The owner approved a mock-up of its page (`docs/mockups/airline-replay-page.html`): "make sure it looks this way at the end, probably even better".
- **Decision:** a new page, `/airline`, laid out as the mock-up: the simulated clock, the day's number, a strip of the 41 days (pick a day, step a day, or play them), four days worth opening (the planted data bug, the storm, Southwest, the knock-on false alarm), the chart of one metric with its normal band and its incidents, the day's log, a card for each thing Sherlog did that day, the run's totals and the scored totals. Its data file, `site/data/airline.json`, is written by `scripts/export_airline_data.py` from the saved run only; the page formats numbers and never types one. Scores come from `scripts/replay_report.py`, the same rules as `docs/REPLAY_REPORT.md`.
- **Honesty on the page:** on 27 December the lede and the card both say the paid investigation gave no answer and was scored wrong (F-027); the score section says the model did not beat the statistics alone on these days (15 right with the model off, 13 with it on, both read from the data); the planted fault and the owners file are marked; real causes are "consistent with".
- **Motion:** none new. The site keeps its four animations (D-078); changing day is instant. "Play" only steps the clock one day at a time (content, not motion), can be paused, and stops at the last day; with nothing moving, reduced motion changes nothing here.
- **Phones:** the chart draws a narrower picture of its own below 640 px, so its labels stay readable instead of shrinking with the width.
- **Alternatives:** reuse the single-investigation replay page (it shows one alert, not a month); a video of the run (numbers not checkable, no reduced-motion fallback).
- **Revisit if:** a second replay run is saved (the page reads one run id).

## D-085 The site in plain words, after two outside reviews (2026-12-03)
- **Context:** two reviews of the live site and repo (an interviewer's read and a comparison with Mixpanel's root cause analysis) found it written for someone who already knows the project: codes such as "B1+", "D-059" and "r002" on public pages, no line saying what Sherlog is, the airline page opening on the day the model gave no answer, no link preview, no picture in the README, and no short walkthrough.
- **Decision:**
  - The home page says what Sherlog is in one line above the big number; the note on why that story was chosen moves from the hero to a note at the foot of the page, still shown, linked from the hero.
  - Methods get plain names everywhere on the site: "Sherlog", "Rules first, then Sherlog", "Rules only", "Rules only, lower bar", "Single prompt", "Adtributor". "Cause type" reads "kind of cause". Decision and run ids leave the public pages (they stay in the repo).
  - The scoreboard leads with what the tests show (rules alone, a single prompt, every cited number re-run) and states the missed target in the same first paragraph: the miss stays on the first screen.
  - The airline page opens on 13 December, the data bug it caught. The 27 December miss is one click away, and the score table is unchanged.
  - The failure log opens with three lessons, each linked to its entries.
  - A link preview image and a README screenshot, both taken from the built site by the browser already on the machine (Microsoft Edge, headless); no new dependency.
  - `docs/WALKTHROUGH.md`: one page that follows one investigation through `graph.py`, `restore.py`, `validate.py`, `tools.py` and `llm.py`, linked from the README.
- **Alternatives:** lead the scoreboard with the findings and move the miss lower (rejected: publishing the miss unchanged is the project's strongest point); keep the codes with a glossary (a reader should not need one); generate the preview image in code with `next/og` (more code for one picture).
- **Revisit if:** the scores change (the preview image and the README screenshot are pictures of the site and must be retaken), or a reader still cannot say what Sherlog does after the first screen.

## D-086 The v2 test: where a model should win (2026-12-03)
- **Context:** two outside reviews (2026-12-03) found the model does not earn its place: held-out cause type 0.86 against rules only 0.85; airline replay 13 right against 15 with the model off. The old test barely let the model compete: only 10 of 40 held-out cases had a note, 4 reworded, and the statistics found the segment in 3 of those 4. The owner chose to test the fair version of the question (spec `docs/superpowers/specs/2026-12-03-v2-test-design.md`, approach A), with a $5 cap for the whole project.
- **The F-027 fix (diagnosed from the saved `r002` record):** on 27 December 2022 hypothesis h2 named airline WN and claimed it began on the alert day; put-it-back said `explains`, but WN's first high day was 21 December, six days earlier, so `_timing_ok` refused it (more than `TIMING_DAYS = 2` off) and the model's rule-out stood. On the daily grain an alert is often one day of an incident that began earlier, and a start no note announces is only the model's guess. **Rule:** on the daily grain, for an unannounced hypothesis, the start is the data's first moved day; timing refuses it only if the segment began to move after the alert day. The weekly branch and the announced branch are unchanged (no weekly check is loosened).
- **Keep-or-drop rule, written before the re-run:** the fix is kept only if, on the daily smoke set and the airline replay, cases going right to wrong are no more than cases going wrong to right, and no family loses more than one run; otherwise it is reverted and logged as tried.
- **The v2 set:** 40 sealed Olist cases, four families:
  - *which segment* (16): a drop planted in the overlap of two segments of different dimensions with different owners, so putting back either brings the total back; a messy note names one of the two (drawn at random); the right answer is the note's segment and its owner.
  - *the note explains it* (10): a clear one-segment drop; the note gives a reason for it (the F-027 pattern).
  - *decoy note* (8): a one-segment drop; the note names a different segment that did not move.
  - *quiet week, loud note* (6): nothing planted; the note describes a big change to a big segment.
- **Messy notes:** `evals/datasets/olist_v2_phrases.yaml`, written before generation and frozen once Task 6 starts: Portuguese names, typos, nicknames, indirect forms, chatter around the line, loose dates. The keyword rule must read none of them (a test checks each). A note's `object` is `business:general` and its `team` is no owner's, so neither field hints at the answer.
- **Splits:** `v2_shakeout` (open, 11 cases, read by rules only) and `v2` (sealed; `evals/cases/v2/**` denied to reads; generated once, nothing printed but the count). Validity rule for the shake-out: if rules name the note's segment in more than 6 of 8 *which segment* trials, the template is redesigned before sealing (a check of the test, not the agent).
- **Rows:** B0 (single prompt), B1+ (rules only), the agent, the cascade (rules first, then the agent); model rows run 3 times per case. No separate pre-fix agent row: the fix is daily-only and the v2 set is weekly, so the two are the same code there.
- **New score, `misled`:** on a decoy case, the top named segment or the first owner is not the planted one's; on a quiet case, a false alarm; otherwise not scored.
- **The target, written before the `v2` split is generated, never changed after:**
  - Primary: on the v2 set, the agent beats B1+ on **owner correct** by at least **+0.10**, with a 95% interval that excludes 0.
  - Guard: on the 14 decoy and quiet cases, the agent's `misled` rate is no higher than B1+'s.
  - Reported, not targeted: kind of cause, where top 1, cost, time.
- **Added 2026-12-03, before any v2 case was generated (the owner's go-ahead, after reading an outside review on grounded answers): the `earned` score, reported, not targeted.** On a case with a planted segment, a run's answer is *earned* when its top segment is the planted one *and* its record holds a put-it-back test of exactly that segment, by the model or by code's verify step, that says `explains` or `explains_part`. A right answer without that test is a *lucky guess*. The report gives, per model row, the earned rate over those cases and the lucky share of its right answers. Rules-only rows run no put-it-back test, so their earned score is "n/a", not 0; a cascade run answered by the rules counts as not earned. Why: a right answer the agent did not prove is luck, and an interviewer will ask how much of the score that is.
- **Added 2026-12-03, after the shake-out and before the `v2` split was generated (the owner's go-ahead): the noticed/missed split, reported, not targeted.** The shake-out's rules said "no real change" on 4 of 8 *which segment* cases: the total moved at least 10% but stayed inside their band. So over the 34 cases with a planted segment, the owner score of the agent and of B1+, and their paired difference with its 95% interval, are also reported in two parts: cases where B1+ named a cause (it *noticed*), and cases where it said "no real change" (it *missed*). A win only in the missed part is a win on noticing the change, not on reading the note, and the report says so. The design is kept: no case is chosen by any row's band (D-025).
- **Disclosed in advance:** Olist's usable weeks are nearly all used (F-022), so v2 cases may share weeks with dev and held-out cases; they differ in the change planted.
- **Alternatives:** reword the old kind of case (the statistics already find those answers, so the result would say nothing); a chaotic chat-style change log for every case (right answers hard to pin down; its messy writing is borrowed instead); re-running the old held-out set with the fix (it stays run once).
- **Revisit if:** the shake-out shows the *which segment* family is not ambiguous; or the run would pass the $5 cap.

## D-087 One choice for the report's top segment and its owner; a cited note breaks ties (2026-12-03; F-029, F-028)
- **Context:** the v2 run (D-086) found the report's top segment and its owner come from different hypotheses (F-029): `draft._pairs` takes the smallest fully explaining one (D-047), `route_agent` the first supported one in the model's order. When two segments both explain a drop, the model usually lists the note's segment first, so routing followed the note and the report did not. Separately, `route_agent` looks up a dimension's owner and never a segment's own team (F-028), which the rules already do (D-082).
- **Decision:** one function, `verdicts.ranked_causes`, ranks the supported business hypotheses; the report's segments and the owner both take its first. Among hypotheses that put-it-back says fully explain, one resting on a business entry in the window (its `source` names one, as `_announced` already checks) comes first; then the smallest coverage, as before. With no full explanation, the model's order stands, as before. Routing looks up the segment's own team when `segments` lists one, else the dimension's owner (`route._lookup_segment`).
- **Why it keeps "code decides":** a note can only choose between hypotheses code has already proven explain the whole move; it can never add one, and never remove one (a decoy's segment did not move, so it is never among them). Code checks that the entry the model cites exists in the window. On the dev cases, a proven hypothesis citing a note named the right segment in 80 of 85 runs.
- **Keep-or-drop rule, written before the re-check:** on the weekly dev cases replayed from saved replies, the fix is kept only if cases going right to wrong (on owner or where) are no more than cases going wrong to right, and no family loses more than one run. Otherwise it is reverted and logged as tried.
- **Checks reported:** the dev cases (paired); the airline replay, where 27 December should now name `wn-desk`; and the v2 cases run again as an add-on, labelled not blind (v2 was run once, D-086). A blind test waits for the next sealed set.
- **Alternatives:** route by the report's top segment (consistent, but throws the reading away: owner 0.53 on v2); report the model's first hypothesis (lets the model's order override D-047's simplest-explanation rule even with no note).
- **Revisit if:** the next sealed set shows a cited note picking a wrong segment more often than size does.
- **Result (2026-12-03, `evals/results/d087_dev_tried.md`, 115 dev cases, 3 runs, $0.02 of new calls): fails the rule; reverted and logged as tried.** Commit `7791643` holds the code and its five tests; the revert follows it. The airline replay and the v2 re-run were not done: they report on a fix that is kept.
  - **As the rule counts:** 12 runs went wrong to right (8 cases) and 5 right to wrong (2 cases); where top 1 0.71 -> 0.73, owner 0.85 -> 0.85. But the family "mix shift, traced" lost 3 runs (dev-091, 3 of 3) and "segment drop" 2 (dev-002), so the second condition fails.
  - **What the 5 losses are:** in each, the old report named a wrong top segment, and its owner came from another hypothesis that matched the label. dev-002 named seller_state = SP (or price_band = 50-100) and routed to `payments`; dev-091 named product_category = telephony and routed to `marketplace`. With one choice, the owner follows the wrong segment. These are F-029's own mismatches, which the rule counted as right.
  - **Counted by the report's top segment** (F-029's recount, `scripts/v2_extra.owner_by_top_segment`): 0 runs right to wrong, 22 wrong to right; owner 0.80 -> 0.85. This count was chosen after seeing the result, so it decides nothing here.
  - **The owner's call (2026-12-03):** follow the rule as written.
  - **Next try, rule written now, before any re-run:** the same change is judged on the next sealed set (gameplan step 5), with owner counted by the report's top segment in both arms. It is kept only if runs going right to wrong on owner or where are no more than runs going wrong to right, and no family loses more than one run. F-028's lookup may be split out and judged alone on the airline replay.
- **Blind test (2026-12-04, the sealed v4 set, D-092; `evals/results/v4_olist.md`): kept.** The rule was the one written above, with owner counted by the report's top segment in both arms, over 174 paired runs.
  - 12 runs went from wrong to right, 0 from right to wrong, and no family lost a run.
  - Agent, arm A against arm B: where top 1 0.79 against 0.84. Owner, counted by the report's top segment, 0.80 against 0.87 (as scored, 0.84 against 0.87). On the 16 "which segment" cases, the runs right on cause and where went from 0.67 to 0.85.
  - Commit `7791643` was re-applied without its docs. The replay from the reply cache cost $0.01.
  - F-028's lookup came in with it and was not judged alone.

## D-088 The free-SQL baseline (2026-12-03; gameplan step 2)
- **Context:** an interviewer's hardest question is whether Sherlog's structure (code tools, put-it-back, an adjudicator that re-runs every number) is worth it. The obvious rival, a model with read-only SQL that investigates however it likes, was never tested. On v2 (D-086) a single prompt (B0) already tied the agent on owner (0.64 against 0.65) and beat it on where top 1 (0.68 against 0.49). Design: `docs/superpowers/specs/2026-12-03-free-sql-baseline-design.md`, approved by the owner.
- **Decision:** a row `free_sql` in `evals/free_sql.py`, beside B0; nothing in `agent/` changes. It sees the same reading material as Sherlog's model: the alert line, the calendar events in force, the move (this period's value, the median of the 4 before, the change), the metric's configured definition and its versions, the table layout, the change-log entries in the window (`changes_stage`), the cause types and ids. It does not see the baseline's status, band or distance, or the scan: those are Sherlog's code verdicts. Each step it runs one guarded SELECT (at most 50 rows shown, with the count), searches documents (2 searches, which use no step), or answers in B0's shape. Limits: 12 steps, 12 queries, `MAX_USD_PER_RUN`, 300 s for the whole run; at a step or time limit one forced last answer. Code routes the owner (B0's routing), fixes confidence at medium, and checks its typed numbers against what it was shown (B0's validity measure, not the agent's). `earned` and `lucky` are n/a: it runs no put-it-back test.
- **Build and freeze:** built on a fixed slice of 20 dev cases, one run each: the lowest-numbered case of each family it resembles or that tests a data fault, plus three quiet weeks: dev-001, dev-006, dev-009, dev-013, dev-016, dev-017, dev-018, dev-019, dev-023, dev-025, dev-026, dev-027, dev-028, dev-029, dev-073, dev-083, dev-089, dev-097, dev-103, dev-109. Faults found are fixed test-first and logged; at most one more slice run; no change may name a case, a segment or a family. Then frozen at tag `free-sql-freeze` and run once on the 40 v2 cases, 3 runs each, joined with the saved v2 scores (the agent is not re-run).
- **The reading, written before the v2 run:**
  - The comparison that answers the question: `free_sql` against `agent` on owner and on where top 1, paired 95% interval over the 40 cases.
  - If the agent's lead on both excludes 0: "Sherlog's structure wins answers over a plain SQL agent on v2."
  - If neither interval excludes 0 in the agent's favour: "On v2, a plain SQL agent answers as well as Sherlog; Sherlog's claim rests on proof." Then the validity gap and named-wrong rate are the story.
  - If `free_sql` leads with an interval excluding 0 on either: published as a loss, first on the scoreboard.
  - Mixed results are reported score by score, with no headline beyond the intervals.
  - The agent is also shown counted by the report's top segment (F-029); the reading uses the score as written in D-086, with the other count beside it.
- **Budget:** about $1.50 (slice about $0.25, v2 about $1.20), hard stop $2.00 in all.
- **Alternatives:** a mode of Sherlog's own pipeline with every tool but `run_sql` hidden (would still carry the baseline, scan, hypotheses and code verdicts); a row that sees the data only (on v2 it could not read the note: a strawman).
- **Revisit if:** the row abstains or hits a limit in more than a quarter of its v2 runs; then the limits, not the structure, decided it, and the write-up says so.
- **Result (2026-12-03, `evals/results/v2_free_sql.md`, 40 v2 cases, 3 runs each, $0.36; the row as frozen at `free-sql-freeze`): a loss on answers, as the reading written above says** (applied by `scripts/free_sql_v2.reading`, committed before the result).
  - **Against the agent:** where top 1 0.72 against 0.49, +0.23 [+0.01, +0.43]; owner 0.72 against 0.65, +0.07 [-0.12, +0.26] (against the agent counted by its report's top segment, F-029: +0.18 [-0.03, +0.38]); cause type +0.02 [-0.14, +0.18].
  - **Against the single prompt:** level on where (+0.04) and owner (+0.07), behind on cause type (-0.09 [-0.18, -0.01]). Against the rules: owner +0.27 [+0.04, +0.47].
  - **Where the structure shows:** on the decoy and quiet cases the plain agent named a wrong cause in 0.76 of runs, against the agent's 0.21, B0's 0.31 and the rules' 0.14 (+0.62 [+0.33, +0.86] over the rules); misled by the note 0.76 against the agent's 0.33. Its validity is 0.78, B0's measure (typed numbers against what it was shown), not the agent's re-run measure.
  - **Limits decided nothing:** 119 of 120 runs answered on their own, 1 at the step limit, none abstained.
  - **Cost and speed:** $0.0030 an investigation against the agent's $0.0073; median 18.8 s against 75.4 s.
  - **Spent on this decision:** slice 1 $0.12, its replay $0.02, slice 2 $0.08, v2 $0.36: $0.58.
  - **After the run:** the final review found that an unclosed quote in a query crashed a whole run (sqlglot's tokenizer error passes the guard). Fixed after the freeze; the v2 run used the frozen code and had 0 errors, so no number changes.

## D-089 Rules first on the site: the rules' answer before Sherlog's (2026-12-03; gameplan step 3)
- **Context:** each story page replays Sherlog's investigation and ends on its verdict, but never shows what the rules alone said about the same alert; the airline page compares the two only as totals across days. The v2 and free-SQL results say Sherlog's edge is judgement (not being fooled, proven answers), not speed or raw accuracy, so a visitor should see it, or its absence, case by case. Design: `docs/superpowers/specs/2026-12-03-rules-first-design.md`, approved by the owner; on the site only, inside the pages people already see.
- **Decision:**
  - **Story pages:** the export runs `agent.runner.run_b1` (the scoreboard's "Rules only" row, same code) on each story's built case and keeps its cause type, first segment and first owner. A static card above the graph says "The rules, in N s"; the verdict gains one line, "Sherlog's report, N s in all", and whether it agrees with the rules.
  - **Airline page:** a fresh model-off replay at current code replaces `r001` as the statistics run (`r001` ran on older code). Each paid action in `r002` is shown with the statistics-only answer for the same day and metric (cause, owner, verdict, seconds), then Sherlog's.
  - **Agreement, decided in code at export, one of three:** "agrees" (same cause type and same first owner); "overrules" (anything else, including the rules naming no cause while Sherlog names one), with a line naming what changed; "no answer" (Sherlog abstained: declining is not overruling).
- **Calls made:** both times come from the story's saved trace (the rules' stages within Sherlog's own run, and the whole log for Sherlog), so the card never contradicts the log printed below it; if any traced stage's model replies came from the disk cache, Sherlog's time is not real and is not shown. The trace does not record the cache flag (`agent/graph.py` sums usage without it), so the export treats a stage that wrote model output in under 1 s as replayed (final review). No change to `agent/`, the CLI or the MCP tool; no new page; no fifth animation (the card is static).
- **Alternatives:** a new "Rules first" page listing every case where the two disagreed (better for a careful reader, nothing for a 30-second visitor); Sherlog itself returning the rules' answer first (real for users, but changes `agent/` and is invisible on the site).
- **Revisit if:** Sherlog's own CLI or MCP tool should return the rules' answer first too, or the rules' time on Olist falls to a few seconds (then the card's time stops saying anything).
- **Result (2026-12-03):** the four stories' saved runs were rebuilt from saved model replies, so the page shows the rules' time (45 to 55 s) but no time for Sherlog's report. Three stories agree with the rules; the promotion overrules them on the owner. Airline: of the 17 paid investigations (on 14 days), Sherlog agrees with the statistics on 10, declines on 6, overrules on 1; the statistics run `r004` scores as `r001` did (15 right).

## D-090 The trace records whether a stage's model replies came from the disk cache (2026-12-03; follows D-089)
- **Context:** `traced()` in `agent/graph.py` sums each stage's tokens and dollars over the new `llm.usage` entries but never sets `Usage.cached`, so every trace line says `"cached": false` even when `agent/llm.py` served the replies from the on-disk cache. D-089's final review found the site could not tell a replayed run's times from a live one's and fell back to guessing (a stage that wrote model output in under 1 s).
- **Decision:** a traced stage's usage says `cached: true` when **any** model reply in that stage came from the cache. One line in `traced()`; nothing else in `agent/` changes.
- **Calls made:** "any", not "all": the flag's one reader asks whether the stage's time is a live time, and one replayed reply is enough to make it not one (the stage's time then mixes a real call with a free one). A stage with no model call keeps `usage: null`, as before. The export's under-1-second rule stays as a fallback for traces written before this change; it never overrides a recorded `cached: true`.
- **Alternatives:** "all" (says the stage was wholly replayed, but a half-replayed stage would read as live and its time would be shown); a count of cached replies per stage (more than any reader needs).
- **Revisit if:** a reader needs to know how much of a stage was replayed (then record the count), or cached replies start costing time on purpose (a remote cache).

## D-091 The model picks the columns to scan (2026-12-04; gameplan step 4)
- **Context:** today a person writes, per metric, the columns Sherlog may break a number down by (Olist: customer state, seller state, category, payment type, price band). On a new dataset that is hand work, and it transferred poorly. Mixpanel's root-cause feature profiles the table in code, lets the model pick which properties to break down, and runs the breakdowns in code. Choosing what to look at, with the alert and its notes in hand, is a job the model may do better than code, and the project's open question since D-086 is whether the model earns its place. Design: `docs/superpowers/specs/2026-12-04-model-picks-columns-design.md`, approved by the owner (per alert; its own sealed set).
- **Decision:**
  - **A wider table in its own config, `olist_wide`:** the same raw Olist files through wider views (instalments band, review score, weight band, freight band as likely causes; `is_late` and order status as distractors no case plants in; ids, zip prefix and the Portuguese category name for the profile to drop). `semantic/olist/` does not change, so every saved Olist run and its reply cache stay comparable. No city column (hundreds of values; it rolls up into its state).
  - **The profile (code, `agent/profile.py`):** each column of the metric's view over the periods before the alert (never the alert period): distinct count, empty share, examples. Shortlisted: 2 to `MAX_DISTINCT` values, empty share under `MAX_EMPTY`, not an identifier, not a column the metric is built from (its date column, or one in its numerator, denominator or filter); of two columns where one determines the other on `DETERMINES` of rows, only the coarser.
  - **The pick (model, `agent/pick.py`):** one call per alert, after the change log is read: the alert, the metric's definition, the change-log entries and the shortlist; up to `MAX_PICKS` names, each with a cause category and a one-line reason. Code keeps only shortlisted names; with none left it falls back to the whole shortlist (logged). Code ranks and proves as today.
  - **The rows:** the rules pipeline (`run_b1`) held fixed, the column list the only difference: `b1plus` (the hand list), `b1plus_scan` (every shortlisted column, code only), `b1plus_pick` (the model's picks, 3 runs per case). Reported only, if the main run costs under $0.20: the agent with the model's picks, 1 run per case.
  - **The sealed set `v3` (40 cases, `olist_wide`), with an open `v3_shakeout` (12):** *new column* 8 and *new column with a note* 8 (a drop in an instalments, review, weight or freight segment), *hand column* 8, *decoy note* 8 (a drop in one new column, a messy note about another that did not move, with another owner), *quiet week* 8.
  - **Seeds, chosen before either split was generated:** `v3_shakeout_seed: 20261204`, `v3_seed: 20261205` (in `evals/datasets/olist_wide.yaml`). Notes come from `evals/datasets/olist_wide_v2_phrases.yaml`: Olist's v2 phrases with two lines changed (a "4" and a "3" B1+'s keyword rule would read as review scores once `review_score` is scanned) and messy forms, none holding a digit, for the four cause columns' segments.
- **Cut-offs, starting values, to be fixed on the shake-out before `v3` is generated (only to keep the five hand and four cause columns and drop the rest):** `MAX_DISTINCT = 100`, `MAX_EMPTY = 0.5`, `DETERMINES = 0.99`, `MAX_PICKS = 6`.
- **Shake-out validity rule (a check of the test, not the arms):** if `b1plus_scan` names the planted segment in fewer than 2 of the 6 new-column shake-out cases, the plants are too weak for any arm: the v3 templates' drop fraction is raised and the shake-out regenerated, once at most. If `b1plus` (hand) names a new-column segment, the template is wrong.
- **The shake-out (2026-12-04, 12 open cases, rows `b1plus`, `b1plus_scan`, `b1plus_pick` x3, $0.01; `evals/results/v3_shakeout_olist_wide.md`):** the validity rule passed: `b1plus_scan` named the planted segment in 4 of the 6 new-column cases, and `b1plus` in none, so the drop fraction stays and the shake-out was not regenerated. Every shortlist held the five hand and four cause columns; 2 or 3 others stayed with them (`is_late`, `is_delivered`, `item_count` or `order_item_id`), which no cut-off can drop without dropping a cause column, since they have fewer values than the cause columns. **Final cut-offs: the starting values, unchanged** (`MAX_DISTINCT = 100`, `MAX_EMPTY = 0.5`, `DETERMINES = 0.99`, `MAX_PICKS = 6`). The pick never fell back (0 of 36). Open numbers, read but not tuned on: where top 1 was 0.17 hand, 0.75 scan, 0.28 pick; the model mostly picked hand columns and took a cause column when a note named it. Nothing in the agent, the prompt or the templates was changed after this run. Frozen as tag `v3-freeze`.
- **The target, written before the `v3` split is generated, never changed after:**
  - Primary: on the 32 cases with a planted segment, `b1plus_pick` beats `b1plus_scan` on **where top 1** by at least **+0.10**, with a 95% paired interval that excludes 0.
  - Guards: on the 8 *hand column* cases, `b1plus_pick` is no more than 0.05 below `b1plus` on where top 1; on the 8 quiet weeks, its false alarms (a cause type other than "no real change") are no more than `b1plus_scan`'s.
  - Reported, not targeted: owner correct; kind of cause; `b1plus_scan` against `b1plus` (does setup-free code alone match the hand list?); how often the picks held the planted column; fallbacks; cost and time.
  - **Readings:** pick beats scan (the model earns the job); pick ties scan (code alone removes the setup; the model adds nothing here); scan beats pick (published as a loss, first). A met primary with a failed guard reads as a tie, and the report names the guard.
- **Budget:** about $0.05; hard stop $0.50 for this decision (the project cap is $5).
- **Result (2026-12-04, `evals/results/v3_olist_wide.md`, 40 sealed cases, run once; the reading applied by `scripts/v3_report.reading`, committed before the run): scan beats pick, a loss for the model's pick, published first.**
  - **Primary:** `b1plus_pick` minus `b1plus_scan` on where top 1, the 32 cases with a planted segment: -0.36 [-0.53, -0.21]. Where top 1 over all 40: scan 0.68, pick 0.38, the hand list 0.33.
  - **Guards:** hand guard failed, -0.29 [-0.54, -0.08] against the hand list on the 8 hand-column cases; quiet guard met, a false alarm on 0.25 of quiet weeks for both.
  - **Reported:** owner, pick minus scan -0.30 [-0.43, -0.17]; cause type -0.19 [-0.32, -0.08]. Code alone, `b1plus_scan` minus the hand list on where top 1 (planted cases): +0.44 [+0.28, +0.62]: setup-free code finds changes in columns nobody wrote down, and on the 8 hand-column cases it and the hand list were each right on the same 7 (from `v3_olist_wide_scores.jsonl`; the final review's count). The picks held the planted column in 37 of 96 runs on planted cases (F-032); they never fell back (0 of 120), so the revisit-if on fallbacks is not triggered.
  - **Reported only:** `agent_pick`, the full agent on the model's pick, once per case: where top 1 0.38, -0.01 [-0.08, +0.07] against `b1plus_pick`, $0.0072 an investigation. The agent's later steps do not recover a column the pick left out.
  - **Spent on this decision:** shake-out $0.01, sealed run $0.04, `agent_pick` $0.27: $0.32 of the $0.50 hard stop.
  - **What it means:** choosing what to look at, before looking, is a job code did better here: profile the table, keep what is usable, scan all of it. It is a loss for one prompt, written before any case and not tuned after the open shake-out, on one dataset whose cause columns we chose. The model's place stays where D-086 found it: reading notes and writing a report whose numbers re-run. Sherlog keeps the hand list; shortlist-and-scan could replace it on a new dataset, but is not wired into the agent CLI, the MCP server or the replay (only the eval rows use it).
  - **After the final review:** the profile now drops a column whose one value covers at least 99% of rows as *nearly constant*; before, such a column swallowed the shortlist (every finer column "rolled up" into it). Rechecked on every saved scan record: the shortlists the run used are unchanged. An empty shortlist now raises `NoUsableColumns` instead of scanning nothing.
- **Calls made after the builder check:** a separate config instead of widening Olist in place; a cut-off that keeps the five hand columns and no city column; a *decoy note* family instead of a *result, not cause* family (a change cannot be planted cleanly in `is_late` or order status on these metrics); the pick reads the change log only.
- **Alternatives:** the model picks once per dataset (it never sees the alert, so its only edge over "scan everything" is dropping noisy columns); code scans everything and the model only re-orders the findings (it cannot change what is looked at); the existing sealed sets (their causes sit in the hand columns: a tie or a loss decided before the run); step 5's sealed set (two questions on one set).
- **Revisit if:** the picks fall back to the whole shortlist in more than a quarter of runs (then the prompt, not the idea, was tested); or the shake-out shows the planted new-column drops are too weak for any arm even after the one regeneration.

## D-092 A confidence number code computes, and the v4 sealed set (2026-12-04; gameplan step 5)
- **Context:** confidence is already computed by code, never asked of the model (D-036): low (the report abstains), medium (exactly one cause survived and every number re-ran), high (that cause is also strong). But the levels were never tested as a claim. On v2 the agent's "high" got the cause type right in 0.83 of 102 runs and its "medium" in 0.28 of 18, counting cause type only, while where top 1 was 0.49 overall. The cascade's levels are not computed at all (a rules answer is labelled "medium" by hand in `evals/cascade.py`). An outside research doc said the model states its confidence; it does not. Design: `docs/superpowers/specs/2026-12-04-calibrated-confidence-design.md`, approved by the owner (approach A).
- **Decision:**
  - **A number, `p`:** the chance the agent's main claim is right (`cause_type_ok and where_top1`), from a logistic regression over six features code computes from the record in a new graph node, `calibrate`, after `draft`. The features are:
    - `own_test`: the answer's own code test (put-it-back on its top segment; a failed check on its table; the dashboard mismatch; the new definition; the total inside its band).
    - `rivals`: other-dimension segments with at least half the move, or the flagged segments for "no real change"; capped at 3.
    - `rules_agree`: the rules' answer in the same record says the same.
    - `note_backed`: the lead hypothesis rests on a business entry in the window.
    - `strength`: D-036's strong measure as a number, capped at 2.
    - `level_high`: D-036 said high.
    
    No word of the model's goes in.
  - **What `p` never touches:** the answer's cause, owners, segments and level; routing; abstention; delivery. Until the reading below, `p` is recorded only (`shown: false`). After a win the report prints it beside the level, with "inconclusive: this answer is more likely wrong than right" below 0.5.
  - **Fit, then freeze:**
    - The fit uses the agent row, 3 runs, on the open dev (115) and `v2_shakeout` (11) cases only.
    - The penalty is chosen from {0.1, 1, 10} by 5-fold cross-validation grouped by case.
    - Newton's method in plain Python; no new dependency.
    - The coefficients go in `semantic/<dataset>/calibration.yaml`. The spec said `context/<dataset>/`, but an eval run's context folder is the case's own built copy, while every run reads `semantic/<dataset>`.
    - Each level maps to its hit rate on the same runs; that is the baseline.
  - **Error analysis first, one round:** a feature may be dropped or redefined only if it is constant or nearly so (under 5% of runs off the mode) or its sign has no plain reason that can be written down; each change is logged here.
  - **Gate before the sealed spend:** if `p`'s out-of-fold Brier score on the open runs is no lower than the levels', `p` is logged as tried and not tested on v4. The sealed run still happens for D-087 and the quiet weeks.
  - **The v4 set (weekly Olist, 58 cases, sealed, generated once after the `v4-freeze` tag):**

    | family | cases | template |
    |---|---|---|
    | which segment | 16 | `note_picks_segment` |
    | note explains | 6 | `note_explains` |
    | decoy note | 8 | `decoy_note` |
    | quiet, loud note | 10 | `quiet_loud_note` |
    | quiet | 10 | `nothing_happened` |
    | plain segment drop | 4 | `segment_drop` |
    | data bug | 4 | 2 `missing_day`, 2 `duplicate_load` |

    That is 20 quiet weeks. Also:
    - An open `v4_shakeout` (12 cases, rules only) comes first.
    - **The stricter decoy check:** a draw is refused if putting the decoy back alone says `explains` or `explains_part`. It applies to future draws only; v2 is already sealed.
    - **No repeated quiet week:** two quiet cases on one (metric, week) are the same case, whatever their note, so v4 cannot test `p` on a fitted quiet week.
  - **Runs:**
    - Arm A: the agent, 3 runs, with B1+ beside it, on v4 at the freeze.
    - Arm B: D-087's change (`7791643`) re-applied, with the same cases replayed from the reply cache. `p` is not refitted.
- **The reading, written before any v4 case exists:**
  - **Primary:** on arm A's answered runs, the paired difference in mean Brier score per case, levels minus `p`, with a bootstrap 95% interval over cases.
  - **Guard:** `p`'s calibration error (5 bins of equal count; the size-weighted mean of |mean `p` − hit rate|) is at most 0.10.

    | result | reading |
    |---|---|
    | interval above 0 and guard met | "The number beats the levels." It is shown. |
    | interval above 0, guard failed | "The number ranks better but is not calibrated." Not shown; logged as tried. |
    | interval holds 0 | "The number ties the levels." Not shown; logged as tried. |
    | interval below 0 | "The levels beat the number." Published first; not shown. |

  - **If both are kept** (`p` wins and D-087 passes its rule): `p` is shown only if arm B's runs also meet the primary and the guard, since arm B is the code that ships.
  - **Reported, not targeted:**
    - the reliability table;
    - accuracy at 100%, 80% and 60% coverage;
    - the share under 0.5;
    - per family;
    - arm B;
    - the false-alarm rate of the agent and of B1+ on the 20 quiet weeks, each with its interval.
  - **D-087 is judged by its own rule** (written in D-087, unchanged).
- **Budget:** about $1.55; hard stop $2.00. The fit is ≤ $0.45 (dev from the cache ≤ $0.10, `v2_shakeout` ≤ $0.35); arm A ≤ $1.45; arm B ≤ $0.10.
- **Alternatives:**
  - Re-derive the three levels on dev and test that high beats medium: smaller, but a weaker claim, and v2's levels already separate on cause type.
  - A lookup table of binned features: simplest, but the bins go empty at about 126 cases and it gives no smooth number.
- **Revisit if:** `p` ranks well on v4 but is overconfident; then refit on more open cases, never on v4.
- **The fit (2026-12-04, `evals/results/calibration_fit_olist.md`, frozen in `semantic/olist/calibration.yaml` with `shown: false`):**
  - **Data:** 125 open cases, 374 answered agent runs (263 right). Dev was replayed from the reply cache ($0.00); `v2_shakeout` cost $0.24.
  - **Penalty:** 1.0, chosen by cross-validation.
  - **Out-of-fold:** the number's Brier score is 0.122 and its calibration error 0.058. The levels (medium 0.36, high 0.75 on the same runs) score 0.193 and 0.047, in-sample. **Gate: pass.**
  - **Coefficients:**

    | feature | coefficient |
    |---|---|
    | `own_test` | +0.63 |
    | `rivals` | −1.30 |
    | `rules_agree` | +0.57 |
    | `note_backed` | +2.85 |
    | `strength` | +2.08 |
    | `level_high` | +1.33 |
    | intercept | −3.06 |

  - **Error analysis (the one round): no change.**
    - Every sign has a plain reason: rival explanations lower it; agreement, a cited note, strength and D-036's "high" raise it.
    - `own_test` is off its usual value in only 3% of runs, so the rule allows dropping it. It is kept because its rare value, a named segment whose own put-it-back fails, is the decoy failure v4 tests, and the penalty shrinks its weight. The cost, if that is wrong, is one poorly estimated weight.
    - **The worst misses (corrected after the final review):**
      - Confident false alarms: a segment named on a quiet week. dev-072 (p 0.97) has nothing planted; dev-108 is a red-herring note.
      - "No real change" said with high confidence on weeks where a change was planted but the total stayed inside its band (dev-001, dev-007).
      - One wrong top segment (dev-012).
      
      No feature sees a quiet week the agent mistook for a change, or a change the band missed. That is a limit to report, not a fault to fix here.
- **The shake-out (2026-12-04, `evals/results/v4_shakeout_olist.md`, 12 open cases, rules only, $0):**
  - Every template drew, and the run had no errors.
  - The stricter decoy check: the two decoy draws took 1 and 23 redraws. The generator does not record which check refused a draw, so how many of those were the new put-it-back refusal is not known.
  - Quiet weeks: 79 (metric, week) pairs are still unused by an open quiet case, so 20 sealed quiet weeks need no fallback.
  - The code was then tagged `v4-freeze`.
- **Result (2026-12-04, `evals/results/v4_olist.md`, 58 sealed cases, run once): the number beat the levels on arm A, but it is not shown, because the rule for "both kept" applied.** Applied by `scripts/v4_report.py`, committed before the run.
  - **Arm A (the reading):** primary +0.098 [+0.063, +0.137]; calibration error 0.078 (guard met). "The number beats the levels." The 17 of 171 answered runs under 0.5 were all wrong; the rest were right 0.89 of the time. At 80% coverage the number's answers were right 0.88 of the time; the levels' "high" answers, also 80% of runs, 0.79.
  - **D-087 passed its blind test, so arm B is the code that ships.** On arm B the number still ranks better: primary +0.082 [+0.052, +0.117]. But its calibration error is 0.113, over the 0.10 guard. The number is *less* sure than the answers turned out to be: runs it put at 0.43 were right 0.62 of the time, and runs at 0.91 were right 1.00. The coefficients were fitted on the agent before D-087, and that change made the answers right more often. Under 0.5, 10 of 171 runs, all wrong.
  - **So, as written:** "the number is shown only if arm B also meets the primary and the guard". It does not, so `semantic/olist/calibration.yaml` is removed. The `calibrate` node still records the six features in every run, and the report is unchanged.
  - **Quiet weeks (20, reported):** false alarms, the agent 0.13 [0.02, 0.28] and B1+ 0.10 [0.00, 0.25].
  - **Also seen:** on the 4 plain segment drops the agent was right in only 4 of 12 runs, and the number put them at 0.53 on average.
  - **Spent on D-092:** fit $0.24 (dev replayed for $0.00), shake-out $0, arm A $1.22, arm B $0.01, so **$1.47**. About $3.26 of the $5 cap is now spent.
  - **Next, not done here:** refit the number on open cases at the shipped (D-087) code. Showing it would then need another sealed test, because v4 has now been run.

## D-093 Validity is reported with its counts (2026-12-04; from an outside review)

- **What:** `scripts/validity_counts.py` reads a saved run's per-run scores, and its run records where they were kept, and writes `evals/results/validity_counts.md`: how many agent runs cited evidence under a supported cause, how many evidence items were re-run and how many matched, and what the runs that cited nothing answered. Wherever "validity 1.00" is quoted, its count goes with it.
- **Why:** 1.00 alone reads as "every run was checked". It is the mean over the runs that cited something; a run with nothing to re-run has no score and is left out (`evals/runner.py`), and nothing said how many those were. The adjudicator itself gives 1.0 when nothing was cited (`agent/adjudicate.py`), which an outside reviewer rightly asked about.
- **Also said plainly from now on:** validity has never been below 1.00 in any saved run. It re-runs stored SQL on the same read-only file, so it is a guard against a report citing a number code did not compute. It is not a measure of the answer being right.
- **Alternatives:**
  - **Make the adjudicator give no score when nothing was cited:** tidier, but its confidence rule reads `validity == 1.0`, and the eval already leaves those runs out. It would move no published number.
  - **Add the counts to every run's score and every report:** the sealed runs would have to be re-run to fill them in. A script over the saved files gives the same counts for free.
- **Revisit if:** validity is ever below 1.00, or a new sealed run is published (run the script on it).

## D-094 The site shows the saved query behind each put-back test, and links to a wrong case (2026-12-04; from an outside review)

- **What:**
  - Each theory whose reason comes from a put-it-back test now carries that test in `site/data/replays.json`: every query as it ran, the rows it returned (at most 12 a query; the rest counted) and the four numbers code made of them. `scripts/export_site_data.py`, `put_back_evidence`. On the page it sits under the theory's reason in a native `<details>` ("See the queries and their rows"), closed until asked for.
  - The home page's hero has a third button, "See a case it got wrong". It opens the airline replay on the first story day whose paid investigation was scored wrong (27 December 2022, found in the saved run, not typed). The airline page reads the day from the link (`/airline/#<day>`).
- **Why:** the review's point: the page asked a reader to believe a rejected theory without showing the evidence, and named run files a visitor cannot open. And every story shown was one Sherlog got right; the wrong ones were a click away under another heading.
- **Rules kept:** no fifth animation (a `<details>` opens at once); no typed number (queries, rows, the result and the day all come from saved files); the SQL is shown as it ran, not reformatted.
- **Alternatives:**
  - **Show every piece of evidence a theory cites:** a segment-history query returns hundreds of rows. The put-back test is the one the reason quotes, and it is two short queries.
  - **Link to the run files on GitHub:** the runs are not committed; they hold the dataset's rows.
  - **Pretty-print the SQL:** it would no longer be the text that ran.
  - **A fifth story for the wrong case on the replay page:** the stories are development cases chosen for being right (D-081); the airline day is the honest wrong one and already has its page.
- **Revisit if:** a story's test saves more than a few short queries, or the airline stories change.

## D-095 A table says it scrolls sideways only while it does (2026-12-04; from the layout pass, F-037)

- **What:** one small client component, `site/components/ScrollHint.tsx`, replaces the line "Scroll sideways for every column" under each table on the scoreboard and the airline page. It measures the table's box (a `ResizeObserver`) and shows the line only while the table is wider than its box.
- **Why:** the line was shown by screen width (below 640 px only). Measured in Chrome: 5 scoreboard tables are cut off at 768 px and 3 at 1,024 px with no line, and 2 tables on phones never had one. A table's width depends on its columns and its data, so no fixed screen width is right for all nine.
- **Rules kept:** no fifth animation (the line appears or not, nothing moves); no typed number; no new dependency.
- **Alternatives:**
  - **A screen-width class per table (`md:hidden`, `lg:hidden`, `xl:hidden`):** tried first. It closed the gaps but showed the line at widths where nothing scrolls (for example 3 tables at 1,279 px), which is a false statement on the page.
  - **A container query per table:** needs each table's natural width typed in, and that moves when the data does.
  - **A shadow at the cut edge, in CSS alone:** the rows and the pinned first column have their own backgrounds and would cover it.
  - **Make every table fit:** the main table has seven columns; on a phone that means dropping columns the text refers to.
- **Before the script runs** the line shows below 640 px, as it did before, so a phone sees no jump.
- **Revisit if:** a table gets its own card layout for phones.
