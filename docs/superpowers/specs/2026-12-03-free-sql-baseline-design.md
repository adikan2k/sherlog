# The free-SQL baseline — design

Date: 2026-12-03. Gameplan step 2 (after D-087). Decision entry to come: D-088.

## Intent and why

An interviewer's hardest question about Sherlog is whether its structure is worth it: code
tools, put-it-back tests, an adjudicator that re-runs every number. The obvious rival is a
plain agent: a model with read-only SQL that investigates however it likes. Sherlog has never
been tested against one. After v2 the question is sharper: a single prompt (B0) already tied
Sherlog on owner (0.64 against 0.65) and beat it on where top 1 (0.68 against 0.49). If a
free-SQL agent ties too, Sherlog's claim has to rest on proof alone. Better to find that out
ourselves and publish it, win or lose, than to be told in an interview.

## Goals

- A new eval row, `free_sql`: a model with the guarded SQL tool and the same reading material
  as Sherlog's model, and no other structure.
- Run it once on the 40 sealed v2 cases (3 runs each), scored against the saved scores of
  B1+, B0, the agent and the cascade from the v2 run, with paired 95% intervals.
- Measure what separates "right" from "proven": the share of its typed numbers that match
  the rows its own queries returned.
- Publish the result under a reading written before the run.

## Non-goals

- Changing Sherlog. Nothing in `agent/` changes; the agent's v2 scores are reused, not
  re-run.
- A strong commercial-grade SQL agent. This is the plain version an engineer would build in an
  afternoon with the same model and the same guard; the write-up says so.
- New sealed cases, or the held-out and transfer sets.

## Anti-goals

- A strawman. The row sees the same notes and documents as Sherlog's model (the owner's
  choice), uses the same model, and gets at least as many queries as Sherlog gets tool calls.
- Tuning on v2. The row is built on a dev slice, frozen with a git tag, then run on v2 once.
- A model guessing owners. Code routes from its answer, as for B0.

## Constraints

- Budget: about $0.86 of the $5 project cap is spent. This step: about $1.50 (build slice
  about $0.25, the v2 run about $1.20 at roughly $0.01 per investigation), with
  `--max-usd 2.00` as the hard stop. Real calls only with `SHERLOG_ALLOW_API=1` on that
  command; unit tests mock the model.
- Read-only data and the sqlglot guard on every query (one SELECT, allowed tables, LIMIT at
  most 1,000, 5-second timeout).
- Sealed data: never read the v2 cases or their per-case results while building; the deny
  rule on `evals/cases/v2/**` stays.
- No dataset names in `evals/` outside `evals/datasets`.
- No new dependency: it uses the existing cached, budgeted `LLMClient` and Pydantic replies.

## Approaches considered

- **A. A new mode of Sherlog's pipeline** (hide every tool but `run_sql` and `search_docs`,
  skip the adjudicator). Less new code, but the pipeline would still run Sherlog's baseline,
  segment scan, hypothesis step and code verdicts around the model, so the row would carry
  the structure it is meant to lack. Not chosen.
- **B. A separate row beside B0 (chosen by the owner).** A plain loop in `evals/free_sql.py`
  that reuses the guard, the model client, B0's routing and the typed-number check, and
  touches nothing in `agent/`.

## The design

**What the model sees** (the same reading material as Sherlog's model):

- the alert line Sherlog's model gets: metric, kind, source view, the tables it is built
  from, its dimensions, the week or day (`summarize`'s head line), and the calendar events in
  force (real config, D-048);
- the move, as an alert would state it: this period's value, the median of the 4 before, and
  the change (B0's numbers). Not the baseline's status, band or distance, and no scan
  findings: those are Sherlog's code verdicts;
- the metric's configured definition (date column, numerator, denominator, filter) and its
  definition versions with their dates, which Sherlog gets from its definition-versions tool.
  Without these a model cannot rebuild the metric in SQL;
- the table layout (`schema_text`, the same text Sherlog's model gets for `run_sql`);
- the change-log entries in the window, found by the same code (`changes_stage`);
- the valid cause types and cause ids (as B0 gets them);
- one tool for documents: `search_docs`, at most 2 searches, as Sherlog has.

The prompt says pairs must use the metric's dimension names, so routing can look them up.

**The loop.** Each step the model replies with one structured action:

- `run_sql`: one query through the existing guard (`agent/guard.py` via the tools module's
  SQL path). A refused query comes back as its reason. The model sees at most the first 50
  rows of a result and the row count.
- `search_docs`: a query; it gets the hits Sherlog's tool returns.
- `answer`: its final answer, in B0's shape: cause type (or none: abstain), object, up to 3
  (dimension, segment) pairs in order, cause id, mechanism, and a short report text.

Limits: 12 steps, 12 SQL queries, 2 searches, the per-run cap `MAX_USD_PER_RUN` ($0.15), and
300 seconds for the whole run (Sherlog's whole run took 75 s median, 105 s p95 on v2; each
step here resends the growing transcript). At a step or time limit the model gets one last
call that must answer, as Sherlog still reports after its limits; it abstains only if that
call fails or the money runs out. A repeated identical query is refused.

**After the loop (code, no model):**

- Owner: B0's routing (`_owners`): the first pair's dimension owner, else the object's, else
  the metric's.
- Confidence fixed at medium, as for B0.
- Validity: `typed_validity` of its report text against what it was shown: the rows shown
  (at most 50 per query), the row counts, and the move numbers in its prompt. This is the
  B0 and ablation convention, so it compares with B0's 0.78; it is not the agent's validity
  (cited evidence re-run, 1.00 by construction), and the write-up must not set the two side by
  side as one measure.
- Every query and its rows are stored as evidence on the record, so the run can be audited.

**Scoring.** The existing scorer, unchanged: cause type, where top 1, owner, why, false
causes, abstained, validity, cost, latency. `earned` and `lucky` are n/a: it has no
put-it-back test (as for the rule rows). `misled` and "named a wrong cause" are computed as for
every row.

**The v2 report.** `free_sql` runs alone on v2 (`--rows free_sql --runs 3`). A small script
joins its scores with the saved `evals/results/v2_olist_scores.jsonl` and writes
`evals/results/v2_free_sql.md`: the headline table with all rows, the paired comparisons
`free_sql` against `agent`, `b0` and `b1plus` (owner, where top 1, cause type), owner counted
by the report's top segment for the agent (F-029), validity, named a wrong cause on decoy and
quiet cases, cost and latency.

**Build and freeze.**

1. Unit tests with a mocked model: the loop, the guard refusal path, the limits, abstaining at
   the limit, routing, the validity sources, the row's wiring into the runner.
2. A build slice of 20 dev cases, one run each (about $0.25), to find crashes and prompt
   faults. The slice is fixed before the first run, by rule: the lowest-numbered case of each
   of these families: segment_drop, two_dim_drop, mix_shift, two_causes, segment_drop_traced,
   two_dim_traced, mix_shift_traced, two_causes_traced, red_herring_trace, injection_changelog,
   duplicate_load, missing_day, partial_day, unit_change, wrong_date_column,
   counting_rule_changed, currency_changed; plus the three lowest-numbered nothing_happened
   cases (20 in all). It covers notes, decoys, quiet weeks and data and definition faults.
   Not the v2 shake-out cases: Sherlog was never run or tuned on them, so neither is this row.
   Fixes after the slice are logged; at most one more slice run.
3. Freeze: git tag `free-sql-freeze`. The v2 run uses that commit.

**The reading, written before the v2 run** (goes into D-088):

- The comparison that answers the question: `free_sql` against `agent` on owner and on where
  top 1, paired 95% interval over the 40 cases.
- If the agent's lead on both excludes 0: "Sherlog's structure wins answers over a plain SQL
  agent on v2."
- If neither interval excludes 0 in the agent's favour: "On v2, a plain SQL agent answers as
  well as Sherlog; Sherlog's claim rests on proof." Then the validity gap and named-wrong
  rate are the story.
- If `free_sql` leads with an interval excluding 0 on either: published as a loss, first on
  the scoreboard.
- Mixed results are reported score by score, with no headline beyond the intervals.
- The agent is also shown counted by the report's top segment (F-029); the reading uses the
  score as written in D-086, with the other count beside it.

**Publishing.** EVAL_REPORT and README sections, a FAILURES entry for any real fault found,
BUILD_LOG, a GATES walkthrough, and the site's scoreboard (a `free_sql` line in the v2 section,
every number from the data files).

## Calls made after the builder check (mine, for the owner to check)

1. **What the model sees about the metric:** the alert line, the move (value, 4-period
   median, change), the configured definition and its versions; not the baseline's verdict,
   band or the scan. Reason: a plain agent needs the formula to write SQL, and an alert states
   the move; the verdicts are Sherlog's structure.
2. **Limits:** a forced last answer at a limit, and 300 s for the whole run. Reason: abstaining
   at the limit would turn slowness into wrong answers, the strawman the anti-goals rule out.
3. **Build slice:** one case per dev family that v2 resembles or that tests data faults, plus
   three quiet weeks, chosen by rule; no v2 shake-out cases. Reason: the first 20 dev cases by
   id have no notes, decoys or quiet weeks.
4. **Validity:** against what it was shown, as for B0; never presented as the agent's measure.

## Left to the builder

- The exact prompt wording (plain, same tone as B0's; it must say the data is read-only and
  that the answer's numbers should come from query results).
- Where the shared pieces live (import B0's routing and prompt helpers, or move them to a
  small shared module in `evals/`).
- How the runner lists the row: model row, runs 3, not a rule row.
