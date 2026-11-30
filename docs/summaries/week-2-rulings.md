# Week 2: every ruling made during the build

Copied from the build's progress log (which is scratch and gets deleted). Each line is a
decision made on the owner's behalf while working without stops: what was decided, why,
and what it costs if wrong. The important ones are also in the week-2 summary page.

## Rulings

- Task 1: Ruling: weekly_series adds result["versions"] only when the metric has versions, so every Week-1 evidence result keeps its shape — cost: consumers must treat "versions" as optional.
- Task 2: Ruling: materialise/build_case/setup_digest take optional config_src and dashboards_src (default: the dataset folders) instead of a new required argument, so Week-1 callers keep working; Workspace gains the same two fields — cost: toy tests must pass config_src=TOY_DIR.
- Task 3: Ruling: the evidence function is named agent.reconcile.gap (the plan named none); dashboards/olist/README.md marks the folder simulated (CLAUDE.md honesty rule) — cost: none.
- Task 4: Ruling: time-of-day uses the total variation distance between the day's 6-hour-block shares and the usual shares (fail > TOD_MAX_TVD = 0.12) instead of "any block off by > 0.25" — on Olist a +3 h timezone shift moves single blocks by at most ~15 points (blocks 0-6/6-12/12-18/18-24 hold 5/22/38/34%), so the plan's rule would miss its own case; TVD for that shift is ~17 points — cost if wrong: threshold must survive the clean-data backtest (step 4).
- Task 5: Ruling: "flags a drop the total band misses" cannot be shown on the toy (its total band is about +/-1.6%), so the test is "flags a small-segment drop" (east, 40%); a moved segment with zero spread (distance None) sorts as infinitely distant — cost: none.
- Task 5: Ruling: the ratio test uses an exactly stratified removal (half of south's late and half of its on-time sales) and asserts no *region* segment is flagged; channel segments may move for real when south leaves them — cost: none.
- Task 5: Ruling: the backtest table now shows both rates (Week-1 B1 and B1+ with the scan) side by side — cost: none.
- Task 6: Ruling: flagged scan segments rank by impact first, then distance (DESIGN-WEEK2 10.3 said distance) — with 70% of north gone the scan also flags channel=web (it holds most of north's sales); web's steadier history puts it further out (more spreads), so distance-first routed the toy drop to the wrong team; impact (north 35% vs web 21% of the total) names the real cause — cost if wrong: a segment that matters less but moved more unusually ranks second.
- Task 6: Ruling: a row that runs no data checks (B0) is scored on the table it names alone for a data bug; an abstention scores no where and no owner even if it names candidates — cost: none.
- Task 6: Ruling: Week-1 tests updated to the new behaviour, each with a comment (stage list, attribution always runs, scorer reads the answer, scoreboard columns) — cost: none.
- Task 7: Ruling: dashboard and definition changes go live on the alert week's Monday (plan: Wednesday) — from Wednesday, items (+14%) and freight (-14%) move the week only ~10%, at the materiality bar by construction; a weekly Monday deploy is realistic — cost if wrong: these cases are a little easier than a mid-week change.
- Task 7: Ruling: the "reported number off by 10%" materiality for dashboard and definition templates lives in each template's verify() with expect=None (plan: a new "reported" expect in the generator) — one place for the rule — cost: none.
- Task 7: Ruling: for config templates, "verify fails on untouched data" is meaningless (no data changes; the patched query still reads wrong), so those tests assert verify passes and the reconcile tests cover the unpatched agreement — cost: none.
- Task 7: Ruling: order_facts gains item_count (config) so "orders v2 counts items" is one aggregate — cost: none.
- Task 9: Ruling: added test_a_retry_that_succeeds and test_spending_is_charged_to_the_budget beyond the brief; OpenAIClient takes wait_max so tests retry instantly — cost: none.
- Task 10: Ruling: Evidence gains `rows` (raw rows of each query, JSON-safe) and call_tool returns (record, call log, summary) — the adjudicator compares re-run rows with stored rows, independent of each tool's summary — cost: evidence files are larger.
- Task 10: Ruling: the guard treats any non-identifier table (read_csv and other table functions) as file access and refuses it; a CTE may shadow a real table's name, but every table inside the CTE is still checked — cost: none.
- Task 10: Ruling: the segment filter used by `timing` lives in agent/tools.py (agent may not import evals' copy) — cost: two copies of one line of SQL.
- Task 11: Ruling: evals/causes.yaml moved to semantic/causes.yaml — the agent must list valid cause ids in its prompts and may not read the evaluation side; the file is a vocabulary, not labels — cost: none.
- Task 11: Ruling: NextStep carries `args_json: str`, not `args: dict` — strict structured outputs allow no free-form objects — cost: the model writes JSON inside JSON; a bad string is refused like bad arguments.
- Task 11: Ruling: the model returns `ProposedHypothesis` (every field required); `Hypothesis` subclasses it with label, cites and rule_note — the SDK's strict schema keeps non-None defaults, which the API may refuse — cost: two classes for one idea.
- Task 11: Ruling: `apply_rules(h, inv, ctx)` takes the context — the definition rule needs the metric's versions — cost: none.
- Task 11: Ruling: the timing rule is not applied — a hypothesis carries no claimed date to check — cost: a wrongly dated timing claim can stay supported; revisit in error analysis.
- Task 11: Ruling: a business claim passes on a flagged scan finding or a 30% attribution share without citing them (both are B1+ facts shown in the summary); a cited segment_history must have status "moved" — cost: a claim can pass on B1+ facts alone, which the adjudicator's coverage and re-run still check.
- Task 11: Ruling: the tool-call limit ends the loop; the run_sql limit refuses that call and the loop goes on; label cites to unknown evidence ids are dropped and the model is told — cost: none.
- Task 11: Ruling: test_rules_downgrade uses region = south, not channel = app as first drafted — on the toy north drop, app carries 40% of the change, so the rule rightly keeps it — cost: none.
- Task 12: Ruling: re-run calls the same tool with the same arguments and compares both its summary (what drafts cite) and its raw rows; evidence with no tool call compares rows; no cited evidence gives validity 1.0 — cost: a re-run costs as much as the first call.
- Task 12: Ruling: coverage counts a segment named by any hypothesis, whatever its label (the design's "dismissed by name"); the hypothesize prompt asks the model to name every flagged segment, because echoes are flagged too (on the toy north drop, channel web and app) — cost: a throwaway hypothesis can cover a segment.
- Task 12: Ruling: on abstain, classify_agent makes no model call; the two candidates come from hypotheses not ruled out, then B1+'s owners, then the metric's owner — cost: none.
- Task 12: Ruling: an override falls back to B1+'s whole classification (type and object), with cause id "unknown" ("none" for no change); `Classification` gains `cause_id` — cost: none.
- Task 12: Ruling: the agent routes a business change to the owner of its surviving hypothesis's first dimension, else by Week 1's rule; an external event routes like a business change — cost: none (still a lookup).
- Task 12: Ruling: placeholders may name `baseline.<field>` and `alert.<field>` besides evidence ids (code-computed B1+ facts, not re-run) and are formatted by the last key of the path — cost: none.
- Task 12: Ruling: a digit in a segment name would count as a typed digit — cost: such a draft goes to the fallback sentence; revisit if a dataset has digits in segment names.
- Task 12: Ruling: the answer's pairs come from supported business hypotheses; with none (the ablation), from the not-ruled-out hypotheses of the chosen type — cost: none.
- Task 12: Ruling: added test_model_proposal_kept_when_the_facts_allow_it and test_unknown_placeholder_is_rejected beyond the brief — cost: none.
- Task 13: Ruling: the graph's nodes are B1+'s nine stages by their function names, then the agent's; classify_agent and draft overwrite B1+'s classification and answer in the record — B1+'s answer is scored from its own run — cost: the agent's record no longer shows B1+'s classification except through override rules.
- Task 13: Ruling: the review is stored on the record (`Review`); an edit replaces the delivered answer (its text starts "Corrected by the reviewer (reason)"); a reject sends nothing to the outbox; the run JSON is saved every time — cost: none.
- Task 13: Ruling: the outbox and correction folders are parameters of investigate (tests write to tmp); the defaults are the plan's paths — cost: none.
- Task 13: Ruling: model outages end each model step cleanly — hypothesize sets stop_reason and the loop skips, classify keeps B1+'s classification (rule `b1+:<error>`), draft writes the fallback sentence; added test_budget_out_at_the_start_still_delivers — cost: none.
- Task 13: Ruling: agent/env.py reads .env in 20 lines instead of adding python-dotenv (no new dependency); added tests for it, for the terminal prompt and for the API gate (beyond the brief) — cost: no support for multi-line values.
- Task 13: Ruling: run ids are `<metric>_<week>_<mode>_r<run index>` — cost: none.
- Task 14: Ruling: B0's table adds a "change against the 4-week median" column, so a typed percent change can match something it was shown — cost: B0 sees one derived number per row that the plan did not list.
- Task 14: Ruling: typed_validity ignores signs and ISO dates, and matches within half a unit of the last decimal the text shows (percent: two more decimals) — cost: a number with the wrong sign still counts as valid.
- Task 14: Ruling: a segment's 5% share is its share of the total's weight (rows for a count or sum, the denominator for a ratio) over the five weeks — cost: none.
- Task 14: Ruling: added test_b0_reply_allows_at_most_three_pairs beyond the brief — cost: none.
- Task 15: Ruling: `evaluate(jobs, rows, runs, make_llm, budget, runs_dir)` is the tested core with an injected client factory; `run_eval` takes built jobs from the CLI (which builds each case) rather than a dataset and split — cost: none.
- Task 15: Ruling: each investigation gets its own `Budget(MAX_USD_PER_RUN)` whose parent is the eval's total; `Budget` gains `parent` and `exhausted` — CLAUDE.md asks for the per-run cap as well as the total — cost: none.
- Task 15: Ruling: the run order is repeat → case → row, so a budget stop leaves every row on the same cases; the run cut short is left out and named in the report — cost: none.
- Task 15: Ruling: a B0 outage (it has no fallback) scores as an abstention — cost: none.
- Task 15: Ruling: `eval_report` takes the whole `EvalResult` (scores, the stop note, the spend), not bare scores — cost: none.
- Task 15: Ruling: the code was committed (c753732) and one real investigation was run as a smoke test ($0.004, 44 s, orders week of 2018-05-21) before the full eval; the report is committed separately — cost: none.
- Final: Ruling: the guard blocks functions by name prefix (read_, parquet_, glob, sniff_, duckdb_, pragma_, getenv, current_setting, query, iceberg_, delta_) rather than allow-listing every function — an allow-list would refuse ordinary SQL the model needs — cost: a file-reading function with another prefix would pass the name check (the read-only connection still holds).
- Final: Ruling: WITH is allowed only at the top of a query, and each CTE sees only configured tables and earlier CTEs — simpler than sqlglot scope resolution and closes the hole — cost: a nested WITH the model writes is refused with a reason.
- Final: Ruling: extra hypotheses (over 5) and B0 pairs (over 3) are dropped, not refused; test_hypothesize_caps_at_five and test_b0_reply_allows_at_most_three_pairs changed to assert truncation — a sixth idea must not cost the run — cost: the plan's validator behaviour changed.
- Final: Ruling: numbers_in now reads "points" as percentage points (÷100); test_numbers_in_parses_formats updated — cost: none.
- Final: Ruling: confidence counts supported causes by (cause type, object), so two segments of one business change stay one cause — cost: two competing business explanations also count as one; their pairs are both reported.
- Final: Ruling: the first full eval was started before the review, on the pre-fix code; it is kept as the unchanged first report (plan Step 4) and a second eval runs on the fixed code — cost: about $1 more, inside the same $10.

## Deferred minors from the final review

- the <data> fence breaks only the exact "</data>"; segment names and claims sit outside it
- cache entries and run files are written non-atomically
- the 15-tool-call limit cannot bind under 12 steps; the 120-second limit is checked only between model calls
- the guard's timeout timer can fire just after a query ends and interrupt the next one
- an edit to a non-business type clears pairs but not mechanism
- the checkpoint is in memory only; Ctrl-C at the approval prompt loses the run
- a data bug called external_event is not counted as a costly error
- spelled-out numbers pass the draft's digit rule
- an infinite reconcile gap is saved as null
- agent.cli run (B1+) opens the context without the dashboards folder, so reconcile is skipped there
