# Step 5: a confidence number you can check, and a new sealed set (design)

Gameplan step 5, 2026-12-04. The owner picked approach A ("do what's best").

## Why

A report that says "high confidence" should be right most of the time. Today it isn't
always:

- **Code already computes confidence** (D-036, `agent/adjudicate.py`). The model never
  states it. There are three levels: low (the report abstains), medium (exactly one
  cause survived and every number re-ran), and high (that cause is also strong). The
  outside research doc said the model states it; that was wrong.
- **The levels are coarse and were never tested as a claim.** On v2 the agent's
  "high" got the cause type right in 0.83 of 102 runs, and its "medium" in 0.28 of 18.
  Those figures count cause type only. Where top 1 was 0.49 overall, so "high" was often
  wrong about the segment. No result has ever been stated as "when it says X, it is right
  X of the time".
- **The cascade's levels are not computed at all.** A rules answer is labelled "medium"
  by hand (`evals/cascade.py`). Its "medium 0.84 against high 0.59" says nothing about
  the adjudicator. The cascade is out of scope here.

Step 5 gives the agent's report a probability that code computes from its own evidence.
It is fitted once on open cases, frozen, and then tested on a new sealed set against the
three levels. The same sealed set also carries three things owed from earlier: D-087's
blind test, 20 quiet weeks, and a stricter decoy check.

## Goals

1. **The number.** The agent's report carries `p`, the chance its main claim is right.
   It comes from a small logistic regression over evidence that code computes. No word
   of the model's goes in.
2. **A fair test.** On the sealed set, `p` is compared with the three levels it would
   replace. The reading is written before any sealed case exists, and the result is
   published win or lose.
3. **"Inconclusive."** When `p < 0.5` the report says so: the answer is more likely
   wrong than right. The candidates are still listed, as an abstention lists them today.
4. **D-087's blind test,** run under the rule already written in D-087.
5. **20 quiet weeks,** so the false-alarm rate has an interval worth quoting.
6. **A stricter decoy check:** a decoy case is kept only if putting the decoy segment
   back alone gives neither `explains` nor `explains_part`.

## Non-goals

- A confidence for B1+, the cascade, B0 or free-SQL answers. The rules-first card stays
  as it is.
- Refitting `p` after the sealed run, or tuning it on any sealed split.
- A new dataset. The set is weekly Olist, like v2.
- F-028's segment-team lookup, judged alone on the airline replay. D-087 allows it, but
  it is left for later.
- Changing how D-036's levels decide abstention. They stay exactly as they are.

## Anti-goals (a failure even if it "works")

- A number that looks precise but rests on the model's own words or self-rating.
- A threshold or coefficient touched after the sealed set has been run.
- A headline that hides a loss behind the reliability chart.

## Approaches considered

- **A. A calibrated number** (chosen). A logistic regression over about six code-made
  features, fitted on open cases and frozen, with "inconclusive" below 0.5. It is
  tested on Brier score and calibration error against the levels. This gives the
  strongest claim. The risk is a noisy fit, since there are about 126 open cases.
- **B. Re-derive the three levels.** Keep high, medium and low but reset their rules on
  dev, then test that high beats medium on the sealed set. It is smaller and easy to
  explain, but the claim is weaker, and v2's levels already separate (0.83 against 0.28)
  on cause type.
- **C. A lookup table.** Bin one or two features and use each bin's dev hit rate. This
  is simplest, but with about 126 cases the bins go empty fast, and it gives no smooth
  number.

B's levels become the baseline A must beat. A nests them, because the level is one of
its features, so A can only add to them in-sample. The sealed test checks whether that
holds out of sample.

## What `p` touches (settled after the builder check)

- **It never changes the answer.** `Answer.cause_type`, `owners`, `pairs` and
  `confidence`, which holds the D-036 level, stay exactly as today. Routing,
  abstention and `deliver` are untouched, so no score in any arm moves because `p`
  exists.
- **Until the reading, `p` is recorded only.** `calibration.yaml` carries
  `shown: false` from the freeze. `p` is in the record and nowhere in the report.
- **After a win,** `shown` becomes `true`. The report then prints `p` beside the level
  word, plus a line "Inconclusive: this answer is more likely wrong than right" when
  `p < 0.5`. That is a wording change in `render_report` and the message, nothing else.

## What "right" means

A run's main claim is right when `cause_type_ok and where_top1` (`evals/score.py`).
`where_top1` already covers the special cases:

- data bugs: the table and the failed check;
- dashboard and definition: the object;
- no real change: the cause alone.

Owner is reported separately; it is not the target. Abstained runs, where the level is
low, have no claim. They count as not covered in coverage figures and are left out of
the Brier score and calibration error, for the number and the levels alike.

## The features (all computed by code from the record)

The features are computed by a new graph node, `calibrate`, which runs after `draft` and
before `approve`. Each feature reads "how well the evidence backs this answer", so it
points the same way whatever kind of answer it is:

| # | name | value |
|---|---|---|
| 1 | `own_test` | The answer's own code test. For a segment answer, code runs put-it-back on exactly its top segment: `explains` 1, `explains_part` 0.5, else 0. For a data bug, 1 if a data check failed on the named table. For dashboard or definition, 1 if that rule fired. For no real change, 1 if the total is inside its band. |
| 2 | `rivals` | Other segments, in a dimension other than the top segment's, whose attributed share is at least 0.5, capped at 3. For no real change: the number of flagged segments, capped at 3. |
| 3 | `rules_agree` | 1 if the rules' answer in the same record has the same cause type and the same top segment (or object). This is free, because the agent's run already holds the B1+ stages and their answer, before `draft` replaces it. |
| 4 | `note_backed` | 1 if the lead hypothesis rests on a business entry in the window (`verdicts._announced`). |
| 5 | `strength` | For a segment answer, the top segment's `max(abs(distance) / STRONG_DISTANCE, share / STRONG_SHARE)`, capped at 2. Otherwise 1. |
| 6 | `level_high` | 1 if D-036 said high, 0 if medium. |

`p = sigmoid(b0 + sum(b_i * x_i))`, with an L2 penalty. The fit is a few lines of
Newton's method in plain Python; no numpy or scikit-learn is added. The features and `p`
are saved in the record as `Calibration(features, p, inconclusive)`, an optional field,
so older runs still load. With no coefficients for the dataset, `p` is None and the
report is unchanged.

**Where the coefficients live:** `context/<dataset>/calibration.yaml`. That holds the
coefficients, the penalty, the fit's date, its cases and its out-of-fold scores. Only
Olist gets one. Nothing in `agent/` names a dataset.

## Fitting (open cases only, frozen before the sealed set exists)

- **Data:** the agent row, 3 runs each, on the 115 dev cases and the 11 `v2_shakeout`
  cases. Both are open. Dev replays from the reply cache, which should cost about
  $0.02, since the new node makes no model call. `v2_shakeout` was run by rules only,
  so it costs about $0.25 of new calls. It is included because it is the only open
  source of the "which segment" and decoy families.
- **Penalty:** chosen from {0.1, 1, 10} by 5-fold cross-validation grouped by case, so
  a case's three runs stay in one fold, on mean Brier score.
- **Reported from the fit:** out-of-fold Brier score, calibration error and a
  reliability table. Then the final fit on all open runs is written to
  `calibration.yaml` and the code is tagged `v4-freeze`.
- **Error analysis first (one round, on open runs only).** Before the final fit, read
  the out-of-fold misses and each feature's spread. A feature may be dropped or
  redefined only if:
  - it is constant or nearly so, with under 5% of runs differing; or
  - its sign has no plain reason that can be written down.

  That is one round of changes at most, and each change is logged in D-092. A feature
  that is constant within one kind of answer (for example `own_test` on data bugs) is
  fine and stays.
- **Gate before the sealed spend.** If `p`'s out-of-fold Brier on the open runs is no
  lower than the levels baseline's, `p` is logged as tried and not tested on `v4`. The
  sealed run still happens, because D-087 and the quiet weeks need it, and the report
  says `p` was stopped on open cases.
- **Baseline for the test:** each level is mapped to its hit rate on the same open runs
  (medium to m, high to h). Two numbers, fixed at the freeze.

## The sealed set: `v4` (weekly Olist, 58 cases), with an open `v4_shakeout`

| family | cases | template | why |
|---|---|---|---|
| which segment | 16 | `note_picks_segment` (v2) | D-087's blind test; the agent's hardest family |
| note explains | 6 | `note_explains` (v2) | a note that helps |
| decoy note | 8 | `decoy_note`, stricter check | a note that misleads |
| quiet, loud note | 10 | `quiet_loud_note` (v2) | quiet weeks |
| quiet | 10 | `nothing_happened` | quiet weeks |
| plain segment drop | 4 | `segment_drop` | easy cases, so `p` has highs to calibrate |
| data bug | 4 | `missing_day` 2, `duplicate_load` 2 | the other kind of answer |

That gives 20 quiet weeks.

- **Stricter decoy check:** `check_decoy` also runs put-it-back on the decoy alone and
  refuses the draw if the verdict is `explains` or `explains_part`.
- **No repeated quiet week:** a quiet case may not reuse a (metric, week) pair used by a
  quiet case in dev or `v2_shakeout`, the fitting data. Otherwise the calibrator would
  be tested on a week it was fitted on. Sharing a week with other families is allowed
  and disclosed, as in D-086.
- **`v4_shakeout`:** 12 open cases (2 per family, 1 data bug, 1 plain drop), run by rules
  only. It checks that every template draws, and counts how often the stricter decoy
  check refuses a draw. If drawing fails, the template is fixed before sealing. That is
  a check of the test, not of the agent.
- **`v4`:** sealed, and generated once after `v4-freeze`, printing only its count. The
  owner adds a deny rule for `evals/cases/v4/**`, as for v3.

## The runs

1. **Arm A:** the agent row, 3 runs, on `v4` at `v4-freeze`, with B1+ beside it. The
   estimate is 58 × 3 × $0.0073, about $1.27.
2. **Arm B (D-087):** commit `7791643`'s change is re-applied. The same cases are then
   replayed from the reply cache, which should cost about $0.05. `p` is not refitted.
3. **Budget:** about $1.55 in all (fit $0.27, arm A $1.27, arm B $0.05), with a hard
   stop at $2.00. About $3.2 of the $5 cap is left (D-086).

## The reading, written now, before any `v4` case exists

**Primary:** on arm A's answered runs, the paired difference in mean Brier score per
case, levels minus `p`, with a bootstrap 95% interval over cases (`evals/stats`).

**Guard:** `p`'s calibration error on the same runs is at most 0.10. It is measured
over 5 bins of equal count, as the mean of |mean `p` − hit rate|, weighted by bin size.

| result | reading |
|---|---|
| interval above 0 and guard met | "The number beats the levels." The report shows `p` and says "inconclusive" below 0.5. |
| interval above 0, guard failed | "The number ranks better but is not calibrated." It is not shown, and is logged as tried. |
| interval holds 0 | "The number ties the levels." It is not shown, and is logged as tried. |
| interval below 0 | "The levels beat the number." Published first, and the number is not shown. |

"Not shown" means the code stays and `context/olist/calibration.yaml` is removed. The
eval still records the features.

**Reported, not targeted:**
- a reliability table;
- accuracy at 100%, 80% and 60% coverage, for `p` and for the levels;
- the share of runs under 0.5, and the accuracy of the rest;
- each of these per family;
- the same figures on arm B.

**D-087 (its own rule, quoted from D-087 and not changed):** count owner by the report's
top segment in both arms (`scripts/v2_extra.owner_by_top_segment`). Keep the change only
if runs going from right to wrong on owner or where are no more than runs going from
wrong to right, **and** no family loses more than one run. Otherwise revert it and log
it as tried.

**If both are kept** (`p` wins on arm A and D-087 passes its rule): the code that ships
is arm B, so `p` is shown only if arm B's runs also meet the primary and the guard. If
they don't, D-087 stays, `p` is not shown, and the write-up says why. The freeze tag is
on arm A's code, and `p` is never refitted for arm B.

**Quiet weeks:** the false-alarm rate of the agent and of B1+ on the 20 quiet cases, each
with a 95% interval. This is reported, not targeted.

## Constraints

- Numbers come from code. `p` never reaches the report unless code computed it from
  features code computed.
- Unit tests never call the API. Real calls happen only on the eval commands, with
  `SHERLOG_ALLOW_API=1`.
- Never read or tune on held-out, transfer, v2, v3 or v4 cases.
- No new dependency.
- No dataset name in `agent/`, in `evals/` outside `evals/datasets`, in `mcp_server/` or
  in `replay/`.
- A decision entry, D-092, comes before the code. D-087 gets its result appended.
- Site: one static section on the scoreboard (no animation, no typed digits), drawn from
  the saved scores, and only after the run.

## What's left to the builder

- The exact `Calibration` record shape, and where `render_report` prints `p`.
- How the fit script reads saved records and scores (by run id).
- How arm B is staged: a cherry-pick on the branch, replay, score, then keep or revert.
- The report script `scripts/v4_report.py`, which follows `scripts/v3_report.py`, with
  `reading()` tested before the run.

## Risks

- **Dev is where every rule was tuned,** so dev runs are more often right than sealed
  ones will be. `p` may come out overconfident on `v4`, and that is exactly what the
  guard catches.
- **About 126 open cases is little data.** That is why there are six features, a
  penalty and grouped CV.
- **Olist's usable weeks are nearly all used** (F-022). The shake-out reports how many
  unused quiet (metric, week) pairs exist. If there are fewer than 20, the quiet split
  becomes 10 + 10 with loud-note weeks allowed to repeat, which is disclosed.
