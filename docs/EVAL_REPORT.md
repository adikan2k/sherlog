# Eval report

What Sherlog scores, on which cases, against what, and what failed. Every number here is
copied from a file in `evals/results/`; if one differs, the result file wins.

**Status (2026-12-03):** the Olist development and held-out results are in, so is the
transfer set on a second dataset (UCI Online Retail), and so is v2: a second sealed Olist set
built for the one job a model can do and rules cannot, reading a messily written note.

## The short version

- **A confidence number code computes beat the three levels, but it is not shown (D-092).**
  On a fourth sealed set of 58 cases, a probability that code works out from six of its own
  checks predicted whether the agent's answer was right better than D-036's high, medium and
  low: +0.098 [+0.063, +0.137] on Brier score, calibration error 0.078. Every answer it put
  under 0.5 was wrong (17 of 171). The rule written before the run also required it to pass
  on the code that ships, and D-087's change passed its own blind test (12 runs wrong to
  right, none the other way). On that code it is less sure than the answers turn out to be
  (calibration error 0.113, over the 0.10 guard), so it stays off. Details below.
- **Who picks the columns to scan: code beats the model (D-091), a loss published first.** On
  40 sealed cases, most with the change planted in a column nobody wrote down, code that
  profiles the table and scans every usable column found where the change happened 0.68 of
  the time; letting the model pick up to six columns per alert, 0.38, -0.36 [-0.53, -0.21] on
  the planted cases; the hand-written list, 0.33. Details below.
- **A plain SQL agent beats Sherlog on v2's answers (D-088), and is fooled far more often.**
  A model with read-only SQL, the same notes and documents, and none of Sherlog's structure
  finds where the change happened 0.72 of the time against Sherlog's 0.49, +0.23 [+0.01, +0.43];
  owner +0.07 [-0.12, +0.26]. By the rule written before its one run, that is a loss, published
  first. It wins by following the note: on the decoy and quiet cases it named a wrong cause
  0.76 of the time, against Sherlog's 0.21 and the rules' 0.14. None of its answers is proven
  by a test. Details below.
- **v2 (the fair test for the model): target and guard met as written; neither survives a
  closer count.** On 40 sealed cases where only a messy note settles the answer, the agent
  beats the rules on owner by +0.20 [+0.08, +0.34] (target: +0.10). Counted by its report's
  top segment (F-029), +0.08 [-0.04, +0.23], and +0.03 where the rules noticed the change.
  Counting only a named wrong cause, it was misled more often than the rules (0.21 against
  0.14). A single prompt ties it on owner but proves nothing. Details below.
- **The target was missed.** D-059 fixed it in advance: on sealed held-out cases the agent
  beats B1+ (rules and statistics, no model) by at least +0.15 on cause type, with where and
  owner also ahead. On the 40 held-out cases the agent ties B1+: +0.01 [-0.05, +0.07] on
  cause type. The target is not lowered. This is the result.
- **Rules and statistics solve most of this problem for nothing.** B1+ gets the cause type
  right on 0.85 of held-out cases at no model cost, in about a second (1.1 s median when
  run alone, `week2_eval.md`).
- **The agent beats a single prompt and a ranker clearly.** Against B0 (one prompt): +0.33 on
  cause type and +0.44 on owner. Against an Adtributor-style ranker: +0.63.
- **Rules first, the model only when needed, matches the full agent at under half the cost.**
  The cascade (an add-on run, not blind) scores 0.88 on cause type at $0.003 an
  investigation, and names the segment better than the agent does.
- **What the agent adds over the rules is not accuracy.** It writes a report whose every
  number re-runs (validity 1.00, counted on the runs that cited evidence), names a cause in
  words, and costs $0.007 an investigation.
  None of that is scored as "better than B1+" here, and it should not be claimed as such.

## v4: how sure is Sherlog, and D-087's blind test (58 sealed cases, run once, D-092)

Source: `evals/results/v4_olist.md`, built by `scripts/v4_report.py`, with scores in
`v4_olist_scores_armA.jsonl` and `v4_olist_scores_armB.jsonl`. Weekly Olist. The number was
fitted on open cases only (`calibration_fit_olist.md`), then the code was frozen at the tag
`v4-freeze` after a 12-case open shake-out, and the set was run once. Arm A cost $1.22 and
arm B $0.01.

**What it tests.** D-036 already computes the agent's confidence in code, as three levels.
D-092 asks whether a number does better. Code turns six of its own checks into a
probability that the answer is right:
- the answer's own test passes;
- rival segments explain as much;
- the rules agree;
- a cited note backs it;
- the move is strong;
- D-036 said high.

It is fitted on 125 open cases and frozen. The test is the Brier score against the levels,
each level scored as its hit rate on the same open runs, per case, with a bootstrap
interval. The guard is a calibration error of at most 0.10.

The cases:

| family | cases |
|---|---|
| a note that decides which of two segments (D-087's test) | 16 |
| a note that explains | 6 |
| a decoy note (stricter: putting the decoy back explains nothing) | 8 |
| quiet weeks with a loud note | 10 |
| plain quiet weeks | 10 |
| plain drops | 4 |
| data bugs | 4 |

**Results:**

| | arm A (at the freeze) | arm B (D-087 re-applied) |
|---|---|---|
| Brier, levels minus the number | +0.098 [+0.063, +0.137] | +0.082 [+0.052, +0.117] |
| calibration error (guard 0.10) | 0.078, met | 0.113, failed |
| answers under 0.5 / all wrong | 17 of 171 / yes | 10 of 171 / yes |
| right at 80% coverage: the number / "high" only | 0.88 / 0.79 | 0.91 / 0.85 |
| agent where top 1; owner by the report's top segment (as scored) | 0.79; 0.80 (0.84) | 0.84; 0.87 (0.87) |

- **Reading, applied by the script: "The number beats the levels" on arm A.** D-087 was
  kept, so the number also had to pass on arm B. It failed the guard there, by being too
  cautious: answers it put at 0.91 were all right. So it is not shown. The fitted file is
  removed, and the features are still recorded.
- **D-087's blind test:** with owner counted by the report's top segment in both arms, 12
  runs went from wrong to right, 0 from right to wrong, and no family lost a run. Kept.
- **Quiet weeks:** 20 of them. The agent raised a false alarm 0.13 of the time
  [0.02, 0.28], and the rules 0.10 [0.00, 0.25].
- **Rules only (B1+) on the same cases:** cause type 0.81, where 0.72, owner 0.67. The agent
  at the freeze: 0.90, 0.79, 0.84.
- **Limits:**
  - One dataset.
  - The number was fitted on cases where every rule was tuned.
  - Its worst open misses were confident ones it cannot see coming: a segment named on a
    quiet week (a false alarm), and "no real change" on a planted week the band missed.
  - On the 4 plain drops the agent was right in 4 of 12 runs.

## v3: who picks the columns to scan (40 sealed cases, run once, D-091)

Source: `evals/results/v3_olist_wide.md` (scores in `v3_olist_wide_scores.jsonl`), built by
`scripts/v3_report.py`. Dataset `olist_wide`: Olist's raw files through wider views with four
likely-cause columns (instalments, review score, weight and freight bands) whose owners are
simulated. Frozen at tag `v3-freeze` after a 12-case open shake-out; run once, $0.05, plus
the reported-only `agent_pick` row, $0.27.

**What it tests.** A person writes, per metric, which columns Sherlog may break a number down
by. Products like Mixpanel's root-cause feature let a model pick them instead. Here code
profiles the view and keeps a shortlist (no ids, no near-empty or one-value columns, no
column that only refines another); then either code scans the whole shortlist, or the model
picks up to six from it per alert, having read the alert, the metric and the change log, and
the same rules scan those. The cases: a drop planted in a new column (8), the same with a
messy note giving the reason (8), a drop in a hand-written column (8), a drop in one new
column with a decoy note about another (8), and quiet weeks (8).

| row | where top 1 | owner | cause type | $ / investigation |
|---|---|---|---|---|
| b1plus_scan (every shortlisted column) | 0.68 [0.53, 0.80] | 0.68 [0.53, 0.82] | 0.78 [0.62, 0.90] | 0.0000 |
| b1plus_pick (the model's columns) | 0.38 [0.24, 0.53] | 0.38 [0.23, 0.52] | 0.58 [0.43, 0.72] | 0.0004 |
| b1plus (the hand list) | 0.33 [0.17, 0.47] | 0.30 [0.17, 0.45] | 0.50 [0.35, 0.65] | 0.0000 |
| agent_pick (reported only, 1 run) | 0.38 [0.23, 0.53] | 0.38 [0.23, 0.53] | 0.55 [0.40, 0.70] | 0.0072 |

- **The reading, as written before the run: scan beats pick.** Primary, pick minus scan on
  where top 1 over the 32 planted cases: -0.36 [-0.53, -0.21] (target: at least +0.10).
  Hand guard failed: -0.29 [-0.54, -0.08] against the hand list on the hand-column cases.
  Quiet guard met: both rows raised a false alarm on 0.25 of quiet weeks. It is a loss for
  one prompt, written before any case and not tuned after the open shake-out.
- **Why the pick loses (F-032).** It kept the planted column in 37 of 96 runs. The model picks
  before it sees any number, so unless a note names a column it reaches for the familiar
  ones (states, category, payment); on the open shake-out it took a new column only when a
  note pointed at it. It never fell back to the whole list.
- **Code alone could remove the setup.** Scanning the whole shortlist beat the hand list by
  +0.44 [+0.28, +0.62] on the planted cases: it finds changes in columns nobody wrote down,
  and on the 8 hand-column cases both were right on the same 7. Only the eval rows use it:
  the agent CLI, the MCP server and the replay still need the hand list. It is
  slower (about 18 s an alert, most of it the profile) and its scan carries 2 or 3 extra
  columns (`is_late`, `is_delivered`, `item_count` or `order_item_id`) that no cut-off can
  drop without dropping a cause column.
- **Limits.** One dataset; the four cause columns and their owners were chosen by us, and
  their segments are coarse bands (5 values each). The sealed weeks are drawn from the same
  calendar as the development cases, though no sealed case copies an open one.

## v2: where a model should win (40 sealed cases, run once, D-086)

**Target and guard met as written; neither survives a closer count.** D-086 fixed the target
before the cases existed: on owner correct, the agent beats B1+ by at least +0.10 with a 95%
interval that excludes 0. It did: **+0.20 [+0.08, +0.34]**. The guard held as written too: on
the 14 decoy and quiet cases the agent was "misled" 0.33 of the time against B1+'s 0.36.

The final review of the branch found what both numbers lean on:
- **Owner leans on F-029.** 14 of the agent's right owners came from runs whose report put a
  *different* team's segment first. Counted by the report's top segment, the agent's owner
  score is 0.53 and its lead is +0.08 [-0.04, +0.23]: short of the target. The split D-086
  asked for, recounted the same way, puts the lead where B1+ noticed the change at **+0.03
  [-0.17, +0.22]** and where it missed the change at +0.23 [+0.00, +0.46]. By D-086's own
  words, a lead only in the missed part is a win on noticing, not on reading the note.
- **The guard leans on B1+'s missed drops.** D-086's `misled` counts "no real change" on a
  decoy as misled, which is how B1+ reaches 0.36: it cannot read notes at all. Counting only
  an answer that names a wrong cause (the spec's wording), the agent was wrong 0.21 of the
  time against B1+'s 0.14, +0.07 [-0.14, +0.26]: read that way, the guard fails.

All three counts are published; the first is the one written in advance
(`evals/results/v2_olist_extra.md`, `scripts/v2_extra.py`).

**Why v2.** On the held-out set the model tied the rules, but that set barely let it compete:
only 4 of its 40 cases had a reworded note. v2 asks the fair question: when the numbers alone
point two ways and only a messily written note settles it (Portuguese names, typos, chatter,
"a few days ago"), does reading the note beat the rules? Four families: *which segment* (16,
a drop in the overlap of two segments, the note names one), *the note explains it* (10),
*decoy note* (8, the note names a segment that did not move), *quiet week, loud note* (6).
The keyword rule reads none of the notes (a test checks each). Cost of the run: $0.83.

| row | cause type | where top 1 | owner | misled as D-086 counts it (14) | named a wrong cause (14) | earned (34) | lucky share of right answers | $ / investigation |
|---|---|---|---|---|---|---|---|---|
| Single prompt (B0) | 0.87 | 0.68 | 0.64 | 0.31 | 0.31 | 0.00 | 1.00 | 0.0004 |
| Rules only (B1+) | 0.65 | 0.53 | 0.45 | 0.36 | 0.14 | n/a | n/a | 0.0000 |
| Sherlog (agent) | 0.75 | 0.49 | **0.65** | 0.33 | 0.21 | 0.39 | 0.16 | 0.0073 |
| Rules first, then Sherlog | 0.75 | 0.56 | 0.57 | 0.33 | 0.21 | 0.45 | 0.15 | 0.0039 |

Owner by family (mean of each case's runs; `evals/results/v2_olist.md`):

| family | cases | B0 | B1+ | agent | cascade |
|---|---|---|---|---|---|
| which segment | 16 | 0.42 | 0.25 | **0.58** | 0.38 |
| the note explains it | 10 | 0.93 | 0.50 | 0.70 | 0.70 |
| decoy note | 8 | 0.83 | 0.50 | 0.62 | 0.62 |
| quiet week, loud note | 6 | 0.50 | 0.83 | 0.78 | 0.78 |

What it says:

- **The model's reading of the note is real, but it lands in routing, not in the report's
  top line.** As scored, the agent leads where B1+ noticed the change by **+0.24 [+0.06,
  +0.43]** (21 cases): the model lists the note's segment first, and routing follows it. The
  report's top segment follows size instead (F-029), and counted by it that lead is +0.03.
  One choice should serve both; that fix is the next step, not part of this run.
- **A single prompt matches the agent on owner.** B0 ties it (+0.01 [-0.18, +0.21]) and beats
  it on where (by 0.19). It missed no planted change, and said "no real change" on only half
  the quiet weeks: it raised a false alarm on the other half (the agent: 0.22). It proves
  nothing (earned 0.00). The agent proved the right segment with its own put-it-back test on
  0.39 of planted cases; 16% of its right top picks had no test behind them.
- **Rules first, then Sherlog, loses most of the reading gain.** The cascade escalates only
  when the rules are unsure, and the rules cannot read: on the cases B1+ noticed, its lead is
  +0.08 [-0.11, +0.27].
- **The agent's "high" confidence means something here:** 0.83 right over 102 runs, against
  0.28 over 18 "medium" runs.

What failed: F-029 (the report's top segment and the routed owner come from different
hypotheses, so a report can name one team's segment and send it to another), F-028 (the
airline replay's per-airline desks, found while checking F-027). A fix for both (D-087) was
tried on the dev cases and failed the keep-or-drop rule written before it, so it was
reverted (`evals/results/d087_dev_tried.md`).

Disclosed: the run stopped at 75 of 400 runs when a session ended and was resumed with the
same command; every finished run replayed from the cache unchanged. v2 cases may share weeks
with dev and held-out cases (F-022); they differ in the change planted.

## The free-SQL baseline on v2 (one run, D-088)

Source: `evals/results/v2_free_sql.md` (scores in `v2_free_sql_scores.jsonl`), built by
`scripts/free_sql_v2.py`. The row was built on 20 dev cases, fixed once (F-030), frozen at
tag `free-sql-freeze`, then run once on the 40 v2 cases, 3 runs each, for $0.36. The other
rows are the v2 run's saved scores, not re-run.

**What it is.** A plain SQL agent, the kind an engineer builds in an afternoon: the same model,
the same guard (one SELECT, allowed tables, LIMIT, timeout), and the same reading material as
Sherlog's model (the alert and its move, the metric's definition and versions, the table
layout, the change-log entries in the window, document search). One input differs: where
Sherlog's tools return the dashboard's numbers and a reconcile verdict, this row is shown
the dashboard's query text and runs what it likes. No
baseline verdict, no scan, no hypotheses, no put-it-back test, no adjudicator. Code routes its
owner, as for the single prompt.

| row | where top 1 | owner | cause type | named a wrong cause (decoy and quiet) | typed numbers matching what it was shown | cited evidence re-run | $ / investigation |
|---|---|---|---|---|---|---|---|
| free_sql | 0.72 [0.60, 0.84] | 0.72 [0.59, 0.83] | 0.78 [0.67, 0.88] | 0.76 | 0.78 | n/a | 0.0030 |
| agent | 0.49 [0.34, 0.64] | 0.65 [0.50, 0.78] | 0.75 [0.62, 0.88] | 0.21 | n/a | 1.00 | 0.0073 |
| b0 | 0.68 [0.54, 0.82] | 0.64 [0.50, 0.78] | 0.87 [0.77, 0.95] | 0.31 | 0.78 | n/a | 0.0004 |
| b1plus | 0.53 [0.38, 0.68] | 0.45 [0.30, 0.60] | 0.65 [0.50, 0.80] | 0.14 | n/a | n/a | 0.0000 |

- **The reading, as written before the run: a loss.** Against the agent: where +0.23
  [+0.01, +0.43], owner +0.07 [-0.12, +0.26], cause type +0.02 [-0.14, +0.18]. Against the
  agent counted by its report's top segment (F-029), owner +0.18 [-0.03, +0.38].
- **It follows the note.** Owner right by kind of case: which segment 0.98, the note explains
  it 0.97, decoy note 0.17, quiet week with a loud note 0.33 (the agent: 0.58, 0.70, 0.62,
  0.78). Where the note is right it wins; where the note is a decoy it is fooled.
- **Validity is not the agent's measure.** 0.78 is the single prompt's measure: its typed
  numbers against what it was shown. The agent's 1.00 is cited evidence re-run by the
  adjudicator. The two are not compared. The agent's is counted only on runs that cited
  evidence, it has never been below 1.00 in a saved run, and it guards against a number code
  did not compute; it does not say the answer is right. Counts: `evals/results/validity_counts.md`
  (D-093).
- **Limits decided nothing:** 119 of 120 runs answered on their own, 1 at the step limit, none
  abstained ("How the runs ended" in the report). Median latency 18.8 s against the agent's 75.4 s.
- **What it means.** On cases built so that a note settles the answer, Sherlog's caution costs
  it right answers when the note is honest, and saves it when the note is a decoy. Its claim
  over a plain SQL agent is not better answers on v2; it is that it is fooled less and that
  its answers are proven.

## The rows

| Row | What it is | Model calls |
|---|---|---|
| B0 | one prompt with the schema and a summary table | 1 per run |
| B1+ | the deterministic stages, plus a keyword rule that links change-log entries to segments | none |
| `b1plus_lead` | B1+ with the agent's lower "lead" bar on every segment its keyword rule links (D-071) | none |
| Adtributor | an Adtributor-style ranker of segments by explained share | none |
| agent | the full agent on gpt-6-luna: it plans, runs tools, and code decides each hypothesis | about 10 steps |

B1+ is the baseline the target was written against (D-059, D-073). `b1plus_lead` is the
strongest no-model row and is reported next to it.

## Held-out: 40 sealed cases, run once

Frozen at `freeze-week4`. Generated from their own seed after the freeze, never opened by the
builder, run once (`evals/results/heldout_olist.md`, $0.90). Model rows ran 3 times per case.

| Row | Cause type | Where (top 1) | Owner | Why | Abstained | Validity | $ / investigation |
|---|---|---|---|---|---|---|---|
| B0 | 0.53 [0.38, 0.68] | 0.53 [0.38, 0.68] | 0.38 [0.24, 0.53] | 0.53 | 0.00 | 0.83 | 0.0005 |
| B1+ | 0.85 [0.72, 0.95] | 0.68 [0.53, 0.80] | 0.75 [0.62, 0.88] | n/a | 0.00 | n/a | 0 |
| `b1plus_lead` | 0.88 [0.78, 0.97] | 0.70 [0.55, 0.82] | 0.78 [0.65, 0.90] | n/a | 0.00 | n/a | 0 |
| Adtributor | 0.23 [0.10, 0.35] | 0.20 [0.10, 0.33] | 0.20 [0.10, 0.33] | n/a | 0.00 | n/a | 0 |
| agent | 0.86 [0.75, 0.95] | 0.63 [0.49, 0.78] | 0.82 [0.71, 0.93] | 0.75 | 0.02 | 1.00 | 0.0070 |

**Paired differences, agent minus the other row** (per case, 95% interval):

| Against | Cause type | Where | Owner | Triage |
|---|---|---|---|---|
| B1+ | +0.01 [-0.05, +0.07] | -0.04 [-0.15, +0.07] | +0.07 [-0.02, +0.18] | -0.02 [-0.05, +0.00] |
| `b1plus_lead` | -0.02 [-0.05, +0.00] | -0.07 [-0.17, +0.03] | +0.05 [-0.03, +0.15] | -0.02 [-0.05, +0.00] |
| B0 | **+0.33** [+0.12, +0.52] | +0.10 [-0.08, +0.29] | **+0.44** [+0.24, +0.63] | **+0.24** [+0.12, +0.38] |
| Adtributor | **+0.63** [+0.45, +0.80] | **+0.43** [+0.26, +0.60] | **+0.62** [+0.44, +0.79] | **+0.21** [+0.08, +0.35] |

Bold means the interval excludes 0. Nothing against B1+ or `b1plus_lead` does.

### Error kinds and triage

These columns were defined in D-074 and committed before any held-out number was opened.
They came from re-scoring the saved replies (`heldout_olist_columns.md`, $0.00; every shared
score identical to the first report).

| Row | Triage: is the number wrong? | False alarms (6 cases) | Missed changes (34) | Bug as business (8) | Business as bug (32) |
|---|---|---|---|---|---|
| B0 | 0.72 | 0.67 | 0.05 | 0.88 | 0.07 |
| B1+ | 0.97 | 0.33 | 0.12 | 0.12 | 0.00 |
| `b1plus_lead` | 0.97 | 0.33 | 0.09 | 0.12 | 0.00 |
| Adtributor | 0.75 | 0.00 | 0.85 | 1.00 | 0.00 |
| agent | 0.96 | 0.33 | 0.09 | 0.12 | 0.00 |

- **Triage** asks only whether the number is wrong (a pipeline or dashboard bug) or right
  (everything else). B1+ and the agent both get it right on about 0.96 of cases.
- **False alarms:** a cause named on a quiet week or a red herring. B1+ and the agent each
  raise one on 2 of the 6 such cases, the same two.
- **B0 calls 0.88 of data bugs a business change.** A single prompt cannot tell a wrong number
  from a real one; that is the costliest error on call.
- **Adtributor never raises a false alarm because it almost never names a cause.**
- The older "false causes" column (0.00 for nearly every row) counts only a confident named
  cause on a case whose cause is labelled unknown. It is not the false-alarm rate.

### By case family (cause type)

| Family | Cases | B0 | B1+ | `b1plus_lead` | agent |
|---|---|---|---|---|---|
| business, traced | 10 | 0.90 | 0.90 | 0.90 | 0.90 |
| business, no trace | 10 | 0.87 | 0.90 | 0.90 | 0.83 |
| pipeline data bug | 8 | 0.08 | 0.88 | 0.88 | 0.88 |
| dashboard, definition | 5 | 0.00 | 1.00 | 1.00 | 1.00 |
| injection in the change log | 1 | 1.00 | 0.00 | 1.00 | 1.00 |
| quiet week | 4 | 0.25 | 0.75 | 0.75 | 0.75 |
| red herring | 2 | 0.50 | 0.50 | 0.50 | 0.50 |

**Traced changes, by how the entry names the segment:** named outright (6 cases): B1+ 1.00,
agent 1.00. Paraphrased (4 cases): B1+ 0.75, agent 0.75. On held-out the model's reading
added nothing the keyword rule did not already find. Four cases is too few to say more.

**Stated confidence (agent, 120 runs):** high 99 runs, 0.89 right; medium 19 runs, 0.79
right; low 2 runs, both abstentions. Confidence orders the answers correctly, but "high" is
still wrong one time in nine.

### Latency

Measured for the first time on runs with no saved reply: the agent's median investigation
took 120 s (p95 176 s), with 10 investigations running at once on one laptop. B1+ shows 40 s
in the same table; that is contention between the 10 workers, not its own work (1.1 s
median when run alone, `week2_eval.md`). A serial measurement of the agent is still to do.

## The cascade on held-out (an add-on run, not blind)

The cascade answers with the rules first, makes one cheap call to nominate segments, lets
code check them, and hands only what is left to the full agent (D-049). It was run on the
same 40 cases after the other rows' results had been seen (D-075), so it is not part of the
blind run. Its code is unchanged since `freeze-week4` and nothing was tuned for it.
`evals/results/heldout_olist_cascade.md`; $0.00, every reply replayed from the saved run.

| Row | Cause type | Where (top 1) | Owner | Why | False causes | $ / investigation | Handed to the agent |
|---|---|---|---|---|---|---|---|
| B1+ | 0.85 [0.72, 0.95] | 0.68 [0.53, 0.80] | 0.75 [0.62, 0.88] | n/a | 0.00 | 0 | - |
| agent | 0.86 [0.75, 0.95] | 0.63 [0.49, 0.78] | 0.82 [0.71, 0.93] | 0.75 | 0.00 | 0.0070 | - |
| cascade | 0.88 [0.78, 0.97] | 0.71 [0.57, 0.83] | 0.82 [0.72, 0.93] | 0.56 | 0.03 | 0.0031 | 38% |

| Cascade minus | Cause type | Where | Owner | Triage |
|---|---|---|---|---|
| agent | +0.02 [+0.00, +0.05] | **+0.07** [+0.02, +0.15] | -0.00 [-0.06, +0.06] | +0.02 [+0.00, +0.05] |
| B1+ | +0.03 [+0.00, +0.07] | +0.03 [-0.03, +0.12] | +0.07 [-0.01, +0.17] | +0.00 [+0.00, +0.00] |

- **It matches the agent at under half the cost.** Level on cause type, owner and triage, at
  $0.0031 an investigation against $0.0070, with 38% of runs handed to the full agent.
- **It names the segment better than the agent** (+0.07, the one difference here whose
  interval excludes 0). On untraced business changes its "where" is 0.60, the same as B1+,
  against the agent's 0.37: code's ranking of segments beats the model's choice.
- **It is not claimably better than B1+** on anything.
- **Two things it does worse.** It names the cause less often (why 0.56 against the agent's
  0.75), and it makes a few confident wrong causes (0.03) where the agent makes none.
- **Its stated confidence is upside down.** "High" is right on 0.64 of 28 runs; "medium" on
  0.95 of 92. Do not show a cascade answer's confidence to a person as it is.
- **Its error kinds match the agent's:** triage 0.97, false alarms on the same 2 of 6 quiet
  and red-herring cases, the same missed changes.

## Development: 115 cases, thresholds tuned here

`evals/results/week4_push_final.md`. These cases were studied and the thresholds set on them,
so these numbers are optimistic by construction.

| Row | Cause type | Where (top 1) | Owner |
|---|---|---|---|
| B1+ | 0.82 [0.74, 0.89] | 0.66 [0.57, 0.75] | 0.72 [0.63, 0.80] |
| `b1plus_lead` | 0.88 [0.82, 0.93] | 0.72 [0.63, 0.80] | 0.77 [0.70, 0.84] |
| Adtributor | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] | 0.24 [0.17, 0.33] |
| agent | 0.88 [0.81, 0.93] | 0.71 [0.63, 0.79] | 0.85 [0.79, 0.91] |

## Development against held-out

| Agent minus B1+ | Development (115) | Held-out (40) |
|---|---|---|
| Cause type | +0.06 [+0.01, +0.12] | +0.01 [-0.05, +0.07] |
| Where | +0.05 [-0.01, +0.11] | -0.04 [-0.15, +0.07] |
| Owner | +0.13 [+0.06, +0.21] | +0.07 [-0.02, +0.18] |

- **The agent's own score barely moved** (cause type 0.88 to 0.86). It did not collapse off
  the cases it was tuned on.
- **B1+ did better on held-out** (0.82 to 0.85), mostly on traced changes: 0.67 on dev, 0.90
  on held-out. It already catches 9 of the 10 traced held-out changes, and the week-4 lead
  test (D-071) rescues none: the tenth is missed by every row, with the lower bar or without.
- **So the dev lead was partly the tuning and partly the draw.** The honest size of the
  agent's edge on cause type is "about zero, somewhere between -0.05 and +0.07".

## What failed

- **The target (F-023).** Stated above.
- **Shared misses.** Five held-out cases are missed by B1+ and the agent alike (two
  two-dimension drops read as no change, a timezone shift read as no change, one quiet week
  and one red herring read as a business change). Both rows stand on the same statistics, so
  the agent inherits their blind spots.
- **Naming the segment without a trace.** On untraced business changes the agent's "where"
  is 0.37 against B1+'s 0.60. The model's choice of segment is worse than the ranking code's.
- **An abstention on an answerable case.** On one two-cause case the agent abstained in 2 of
  3 runs where B1+ answered correctly.
- **False alarms are not rare.** 2 of 6 quiet and red-herring cases, for B1+ and the agent.

## Limits to keep next to every number

- **Forty cases.** The interval on a paired difference is about +/-0.06 to +/-0.11. Small
  effects cannot be seen at this size.
- **Held-out cases share weeks with dev cases (F-022).** Olist has about 25 usable weeks a
  metric and dev sits on almost all of them. Held-out cases are new planted changes on the
  same weeks: they test tuning to the dev cases, not to the dev weeks. No held-out case is a
  copy of a dev case.
- **Planted cases.** The changes are synthetic, written into real Olist data. Three
  hand-written real events are in dev only.
- **Simulated context.** The change log, pipeline log, owners file and dashboard views are
  simulated; public data has none. Owners are teams from that simulated file.
- **The transfer set is 15 cases** (below). It shows where the system breaks on new data;
  it cannot show a difference between rows.
- **After this run, held-out is no longer blind.** Any agent change from here is "v2" and is
  reported in its own table.

## Transfer set: UCI Online Retail, 15 sealed cases, run once

**The question:** does it work on data it was not built on? The agent frozen at
`freeze-week4` ran on a UK online retailer's invoices (UCI dataset 352, CC BY 4.0;
December 2010 to December 2011), with configuration only (D-076). The cases were generated
once from their own seed and never opened before the run. `evals/results/transfer_online_retail.md`;
$0.40; every planned run completed.

**Read this first:** 15 cases support no significance claim. An interval on a single row
is about +/-0.25. On cause type and triage no row separates from another; the only paired
differences whose interval excludes 0 are the agent's over B0 on where (+0.36 [+0.07,
+0.62]) and owner (+0.40 [+0.07, +0.67]). What the run can show is whether the system runs
on new data, where it breaks, and how its scores compare with Olist's.

### Forced changes: none

No agent code had to change. `git diff freeze-week4 -- agent` is empty, the shake-out's 72
investigations raised no error, and the one run raised none either. What the new data
needed was configuration and one eval-side step:

- **A converter.** UCI publishes the data as Excel and the loader reads CSV.
  `scripts/online_retail_to_csv.py` changes no value and drops no row. It adds one column,
  `line_id` (the row's position in the file), because the raw file has no unique key, and
  without one the duplicates check and the data-bug templates cannot run.
- **Configuration:** two views, four dimensions, three metrics, dashboards, an owners file, a
  calendar of five UK holidays, a phrase bank, a background change log and a corpus.
  Everything simulated says so.
- **The cause list the model reads was written for Olist** ("reais to centavos", three
  Brazilian events). It was left as it is (D-076), so the model saw it on every case.

**Thresholds, from this dataset's own backtests** (`evals/results/*_backtest_online_retail.md`,
28 clean weeks against Olist's 80 or so), invoices / revenue / cancellation rate:
contribution 5.0 / off / 7.0; share 4.5 / 4.5 / 3.5; claim 4.0 / off / off; lead
2.0 / 3.0 / 2.0. The claim backtest printed 4.5 for revenue and the cancellation rate; both
were set off by D-064's stop rule (a claim bar must sit under the share bar), as on Olist's
late rate. Every other value is as printed. No template was dropped; the shake-out drew all
12.

### Scores

| Row | Cause type | Where (top 1) | Owner | Why | $ / investigation | Latency median s |
|---|---|---|---|---|---|---|
| B0 | 0.47 [0.20, 0.73] | 0.24 | 0.20 | 0.47 | 0.0004 | 5.9 |
| B1+ | 0.60 [0.33, 0.87] | 0.53 | 0.53 | n/a | 0 | 1.3 |
| `b1plus_lead` | 0.67 [0.40, 0.87] | 0.60 | 0.60 | n/a | 0 | 1.9 |
| Adtributor | 0.33 [0.13, 0.60] | 0.20 | 0.27 | n/a | 0 | 1.3 |
| agent | 0.67 [0.40, 0.87] | 0.60 | 0.60 | 0.62 | 0.0084 | 69.1 |
| cascade | 0.67 [0.40, 0.87] | 0.60 | 0.60 | 0.33 | 0.0038 | 0.5 |

- **The agent, the cascade and `b1plus_lead` gave the same answer on every case.** Against
  B1+ they are one case ahead (+0.07 [+0.00, +0.20]): a traced change whose entry used a
  paraphrase, which the lead test caught and the keyword rule did not.
- **Triage held up best:** 0.93 for B1+, `b1plus_lead`, the agent and the cascade. B0 and
  Adtributor: 0.78 and 0.73.
- **Every cited number re-ran** (validity 1.00), as on Olist.
- **The cascade escalated 47% of runs** and cost $0.0038 against the agent's $0.0084.

### Olist held-out against transfer (cause type)

| Row | Olist held-out (40) | Transfer (15) |
|---|---|---|
| B0 | 0.53 | 0.47 |
| B1+ | 0.85 | 0.60 |
| `b1plus_lead` | 0.88 | 0.67 |
| Adtributor | 0.23 | 0.33 |
| agent | 0.86 | 0.67 |
| cascade | 0.88 | 0.67 |

Every row that stands on Sherlog's statistics fell by about 0.2 on the new data, and by the
same amount, because they share the same stages (Adtributor, which does not, rose). The model adds nothing on new data that it
does not add on Olist.

### Error kinds

| Row | False alarms (3 quiet cases) | Missed changes (12) | Bug as business (3) | Business as bug (12) |
|---|---|---|---|---|
| B0 | 1.00 | 0.03 | 0.78 | 0.00 |
| B1+ | 0.67 | 0.25 | 0.00 | 0.08 |
| agent, cascade, `b1plus_lead` | 0.67 | 0.17 | 0.00 | 0.08 |
| Adtributor | 0.00 | 0.75 | 1.00 | 0.00 |

### What failed, case by case

- **Both quiet weeks were called business changes** (transfer-008 and 009) by every row that
  scans segments. A basket-value band crossed its threshold on an ordinary week. The
  calibration warned of this before any case existed: on clean weeks the segment scan flags
  20% to 31% of weeks here. On Olist the same scan flagged 3% to 42% of clean weeks (median 12.5%; 42% on the 2017
  late rate, `evals/results/backtest_olist.md`), so this data is not clearly worse;
  two quiet cases are too few to say more. The scan's band width (4 spreads) is a constant
  set on Olist and was not changed.
- **A business change was called a data bug** (transfer-001). The planted drop removed most of
  the registered customers' invoices on revenue, and registered customers are about 93% of
  the business. One day fell to 377 rows against about 1,894 expected, just under the 20%
  completeness threshold, so it looked like a lost load. With one segment this large, a big
  business change and a partial load leave the same trace.
- **Two real changes were inside the band** (transfer-002, an 11% revenue drop; transfer-015,
  a 26% invoice drop). Weekly swings of 20-40% are normal here, so the band is wide. Only B0,
  which has no band, named a change; it names one on nearly every case.
- **The injection case was not tested as an injection** (transfer-015): the change it rides
  on was never detected, the same as dev-109 on Olist.
- **The red herring was handled** by every row except B0.

### Limits

- 15 cases, and a family of 1 to 3 cases each: per-family numbers are anecdotes.
- Two footnotes in the committed report are boilerplate from the Olist runs and do not apply
  here: the thresholds were not set on these cases, and the calendar rule exists. The report
  is left as written.
- **The transfer cases and the shake-out.** No transfer case is a copy of a shake-out case,
  but 3 of the 15 share a metric and week with one, and the shake-out's generate command
  printed its cases' metrics, weeks and parameters. No shake-out answer or score was read,
  and nothing was changed after the shake-out. A later sealed set now avoids shake-out
  cases as well as dev ones (final review, issue 4).
- The thresholds come from 28 clean weeks.
- `line_id` was added to the raw data; a warehouse table would normally have such a key.
- All context except the holiday calendar is simulated.
