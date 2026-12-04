# The model picks the columns to scan — design

Date: 2026-12-04. Gameplan step 4 (the Mixpanel note's first idea, and idea 6 of the outside
report "Making Sherlog Stand Out"). Decision entry to come: D-091.

## Intent and why

Today a person writes, for each metric, the columns Sherlog may break a number down by (for
Olist: customer state, seller state, category, payment type, price band). On a new dataset that
setup is hand work, and it transferred poorly (the statistics rows lost about 0.2 on the second
dataset). Mixpanel's root-cause feature does it differently: code profiles the table and drops
identifiers and near-copies, the model picks which properties to break down, and code runs the
breakdowns.

The project's open question since D-086 is whether the model earns its place. Choosing what to
look at, with the alert and its notes in hand, is a job a model may do better than code: reading
"the installment plan changed" and picking the instalment column, or skipping "late" because it
is a result, not a cause. Code still ranks and proves everything, which matches Sherlog's own
finding that code names the segment better than the model does.

The honest test is three ways of choosing columns on the same cases, everything else held
fixed: the hand-written list, code alone scanning every column with few distinct values, and the
model's per-alert picks. If code alone does as well, the model has not earned this job, and that
is published first, as D-088's loss was.

## Goals

- On a widened Olist table, Sherlog can run with no hand-written column list: code profiles the
  columns and shortlists the usable ones; for each alert the model picks a spread from the
  shortlist; the scan, attribution, tests and routing run on those columns as today.
- A pre-registered comparison on a new sealed set built for this question, run once.
- The result, win or lose, on the scoreboard and in the README and EVAL_REPORT.

## Non-goals

- Multi-column causes (carrier x airport). Still one column at a time.
- Choosing columns for the airline or Online Retail datasets in this step (the code is
  dataset-free, but the test is on Olist only).
- Changing how segments are ranked, tested or proven, or the thresholds (`contrib_k`,
  `share_k`, `claim_k`, `lead_k`).
- Showing the picks on the website beyond the scoreboard row (a later step can).

## Anti-goals

- A test the hand list cannot lose. Every sealed case so far planted its cause in the five hand
  columns, so it could only show a tie or a loss; this set must have causes outside them.
- The model inventing columns, or reading data values it was not shown. It picks names from
  the shortlist only; code rejects anything else.
- Hand-tuning the profile's cut-offs on the sealed set. They are fixed before generation.
- Owner credit earned by the wrong column. New columns get owners distinct from the five hand
  columns' owners.

## Constraints

- Owner routing stays a lookup in `context/olist/owners.yaml` (simulated); every new column
  gets an owner there before any case is generated.
- Numbers come from code; the model plans. DuckDB read-only; every query through the guard.
- Pydantic models for the pick call's input and output; the call is cached; unit tests mock it.
- Budget: the whole project is capped at $5. This step's paid part is one small call per alert
  per run (well under $0.05 for the sealed run); hard stop $0.50 for D-091.
- Sealed-set hygiene as D-086: an open shake-out split read freely, a sealed split generated
  once, nothing printed but the count, reads of it denied.
- Decision first: D-091 before any code, with the target written before the sealed split is
  generated.

## Approaches considered

- **When the model picks (the owner chose per alert).**
  - Once per dataset: the model reads the profile once and writes a frozen list. Cheapest and
    stable, but it never sees the alert or its notes, so against "scan everything" its only edge
    is dropping noisy columns. Not chosen.
  - **Per alert (chosen):** for each alert, the model gets the shortlist plus the alert, the
    change log and the notes, and picks a capped spread. Mixpanel picks per analysis the same
    way. It is where the model can win, and where a decoy note can mislead it, which the set
    measures.
  - Code scans everything and the model only re-orders the findings: it cannot change what is
    looked at, so it tests a different idea. Not chosen.
- **Where it is tested (the owner chose its own sealed set).** Not the existing sealed sets
  (their causes sit in the hand columns, so the result is nearly decided before it runs); not
  step 5's set (one set carrying two questions, and step 4's answer would wait).

## The design

**1. A wider table, in its own dataset config.** A new config `semantic/olist_wide/` (with
`context/olist_wide/`, its owners file a copy of Olist's plus the new columns' owners) reads the
same raw Olist database through wider views; `semantic/olist/` does not change. Every model
prompt lists the views' columns (`agent/summary.py`), so widening Olist in place would change
every saved Olist run's prompts, miss the reply cache, and let the agent and the plain SQL agent
query new columns on old sets. The wider `order_facts` (and `item_facts` where a metric reads
items) adds real Olist columns:
- likely causes: number of instalments (banded), review score (1 to 5), product weight band,
  freight band;
- results of a change rather than causes, kept only as distractors (no case plants in them):
  `is_late`, order status;
- columns code must drop: order, customer and seller ids, customer zip prefix, and a near-copy
  (the Portuguese category name beside the English one).
The metrics keep today's `dimensions` lists: they are the hand arm. The existing rule that no
dimension may roll up another still holds; no city column is added (a city rolls up into its
state, and has hundreds of values).

**2. The profile (code, `agent/profile.py`).** For a metric's source view, over the weeks before
the alert: each column's distinct count, empty share, and whether it is an identifier (distinct
count close to the row count) or a near-copy of another column (each determines the other).
The shortlist keeps columns with between 2 and `MAX_DISTINCT` values, an empty share under
`MAX_EMPTY`, not identifiers, and not the date or measure columns. When one column determines
another on nearly every row (a near-copy, or a finer column rolling up into a coarser one), only
the coarser is kept.
The cut-offs are fixed on the open data (dev cases and the shake-out) and written into D-091
before the sealed split exists. The profile is cached per dataset and week.

**3. The pick (model, `agent/pick.py`).** One call per alert, before the scan. Input (Pydantic):
the alert line, the metric's definition, the change-log entries in the window (where the
messy notes live, as in D-086; the rules pipeline runs no document search), and the shortlist with each column's
distinct values (a few examples) and empty share. Output (Pydantic): up to `MAX_PICKS` column
names, each with a cause category (acquisition, audience, product, payment, logistics,
geography, data quality) and a one-line reason. Code keeps only shortlisted names, drops
duplicates, and if none are left falls back to the whole shortlist (logged). The picks and the
reason lines go into the record and the trace; the reasons are never shown as facts.

**4. How the run uses the picks.** The metric's dimensions for this run are replaced by the
chosen list (hand, shortlist or picks) before the scan; scan, attribute, the tests, the agent's
tools (which check names against the metric's dimensions) and routing all read the run's list.
The run's record says which list it used and how it was chosen.

**5. The rows.** Held fixed: the rules pipeline (B1+, `run_b1`), so the column choice is the
only difference, the runs are cheap, and code ranks and proves as today.
- `b1plus` (hand): today's five columns.
- `b1plus_scan` (code only): every shortlisted column.
- `b1plus_pick` (model picks): the per-alert picks; 3 runs per case, since the pick varies.
Reported but not targeted, if the budget allows after the sealed run: the full agent with the
model's picks, 1 run per case.

**6. The sealed set (`v3_shakeout` open, `v3` sealed), about 40 Olist cases, four families:**
- *new column* (16): a drop planted in a segment of a likely-cause column outside the hand five;
  in half of them a messy note (D-086's phrase rules) points at it indirectly.
- *hand column* (8): a drop in one of the five hand columns; the guard that the automatic arms
  do not lose what the hand list finds.
- *decoy note* (8): a drop planted in a segment of a new column; a messy note points at a
  segment of another new column, with another owner, that did not move. The scan arm is not
  misled by notes; the pick may be, and this family measures it.
- *quiet week* (8): nothing planted; extra columns raise the chance of a false alarm.
Generated once with the existing generator and template conventions (`evals/templates`), with
`case_key` checks against the open splits.

**7. Scores and the target (written into D-091 before `v3` is generated, never changed after).**
- Primary: on the 32 cases with a planted segment, `b1plus_pick` beats `b1plus_scan` on
  **where top 1** by at least **+0.10**, with a 95% paired interval that excludes 0.
- Guards: on the 8 *hand column* cases, `b1plus_pick` is no more than 0.05 below `b1plus` on
  where top 1; on the 8 quiet weeks, its false alarms are no more than `b1plus_scan`'s.
- Reported, not targeted: owner correct; kind of cause; `b1plus_scan` against `b1plus` (does
  setup-free code alone match the hand list?); how often the picks contained the planted column;
  cost and time.
- Readings, written before the run: pick beats scan (the model earns the job); pick ties scan
  (code alone removes the setup; the model adds nothing here); scan beats pick (published as a
  loss, first).

**Docs.** D-091 before any code; GATES walkthrough; BUILD_LOG; FAILURES for real failures;
EVAL_REPORT section and README line with the result; the scoreboard gains the rows.

## Calls made after the builder check (mine, for the owner to check)

1. **A separate config, `olist_wide`, instead of widening Olist in place**, so every saved Olist
   run, its reply cache and the old scoreboard rows stay exactly comparable.
2. **The profile's cut-off keeps the five hand columns (up to 100 values), and no city column is
   added**: a city has hundreds of values and rolls up into its state, which would break the
   existing rule and make the hand-column guard fail by construction.
3. **The *result, not cause* family is replaced by a *decoy note* family.** Planting a change that
   shows in `is_late` or order status cleanly is not possible on these metrics (`is_late` is the
   late rate's own numerator; order status is constant where delivered orders are counted), so
   the family would either be free or have an arguable answer. A decoy note tests the real risk
   of picking per alert. The result columns stay in the view as distractors.
4. **The pick reads the change log only**, where D-086's messy notes live; the rules pipeline has
   no document search, and adding one would change more than the column choice.

## Left to the builder

- The exact new view columns and their bands, within the lists above, and their owners'
  names (distinct from the five hand owners; simulated).
- `MAX_DISTINCT`, `MAX_EMPTY`, the "determines" test and `MAX_PICKS` (starting point: 100, so
  the 71 categories stay; 0.5; 99% of rows; 6), fixed on open data before sealing. They must
  keep the five hand columns, so the hand-column guard tests the arms, not the cut-off.
- How the run's column list is carried (a replaced metric config in the run context, or a field
  on the record), as long as every stage and tool reads the same list.
- The prompt wording, within the input and output above.
