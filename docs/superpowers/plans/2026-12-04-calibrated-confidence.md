# Calibrated confidence and the v4 sealed set: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The agent's record carries `p`, a probability that code computes. `p` is fitted
on open cases and frozen, then tested once on a new sealed set `v4` against D-036's three
levels. The same set also carries D-087's blind test, 20 quiet weeks and a stricter decoy
check.

**Architecture:**
- A new graph node `calibrate` runs after `draft`. It computes six features from the
  record and, when the dataset has frozen coefficients, `p`.
- The fit maths lives in `evals/calibration_fit.py`, driven by
  `scripts/fit_calibration.py`.
- `scripts/v4_report.py` applies the reading written in the spec.
- The v4 split reuses the v2 templates plus two old ones.

**Tech stack:** Python 3.12, pydantic, DuckDB, pytest, uv. No new dependency; the
logistic regression is plain Python.

**Spec:** `docs/superpowers/specs/2026-12-04-calibrated-confidence-design.md` (approved
2026-12-04).

## Global Constraints

- `p` never changes `Answer` (cause, owners, pairs, confidence), routing, abstention or
  `deliver`. It is printed only when `Calibration.shown` is true.
- Inconclusive means `p < 0.5` (`INCONCLUSIVE = 0.5`).
- The features are `own_test`, `rivals`, `rules_agree`, `note_backed`, `strength` and
  `level_high`, exactly as the spec's table defines them. The caps are `rivals` ≤ 3 and
  `strength` ≤ 2.
- The penalty grid is {0.1, 1, 10}. CV is 5 folds grouped by case. The calibration error
  uses 5 bins of equal count, and the guard is ≤ 0.10.
- "Right" means `cause_type_ok and where_top1`. Abstained runs have no claim.
- Fitting data is the agent row, 3 runs, on `dev` (115) and `v2_shakeout` (11), and
  nothing else.
- Never read or tune on held-out, transfer, v2, v3 or v4 cases. `v4` prints only its
  count when generated.
- Unit tests never call the API. Eval commands that may call it carry
  `SHERLOG_ALLOW_API=1` on that command alone.
- Budget, with a hard stop at $2.00 for the whole step:
  - dev ≤ $0.10
  - v2_shakeout ≤ $0.35
  - v4 arm A ≤ $1.45
  - v4 arm B ≤ $0.10
- No dataset name in `agent/`, in `evals/` outside `evals/datasets`, in `mcp_server/` or
  in `replay/`.
- Ruff line length is 100. Exclude `_template.ipynb` from ruff. `evals/free_sql.py:111`
  already fails the format check; leave it alone.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Site: one static section, no animation, no typed digits in `.tsx`.
- Ruling on the spec: the coefficients live in `semantic/<dataset>/calibration.yaml`, not
  `context/<dataset>/`. In an eval run, `ctx.context_dir` is the case's own built folder,
  while `semantic/<dataset>` (`paths.dataset_dir`) is the one place every run reads. Only
  the location changes.

**The environment** (Git Bash). Every uv command starts with:

```bash
cd /c/Users/adity/OneDrive/Desktop/Projects/sherlog && export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data" PYTHONIOENCODING=utf-8
```

In the steps below this prefix is written as `ENV &&`.

## Review Focus

1. **A segment answer whose dimension put-it-back refuses** (an unknown or unscannable
   dimension): `own_test` is 0 and the run does not crash. Test in Task 2.
2. **Ablation mode, or a run with no adjudication or an abstained answer:**
   `calibration` is None, and the report and score are unchanged. Test in Task 2.
3. **Saved runs from before this change** (no `calibration`, no `rules_answer`) still
   load and score with `p` None. Test in Task 1.
4. **`shown: false`:** the rendered report is byte-for-byte what it was without a
   calibration file. Test in Task 2.
5. **A CV fold whose runs are all right, or all wrong:** the fit stays finite, because L2
   keeps the coefficients bounded. Test in Task 3.

---

### Task 1: Decision D-092 and the record fields

**Files:**
- Modify:
  - `docs/DECISIONS.md` (append D-092)
  - `agent/record.py` (`Calibration`, `Investigation.rules_answer`,
    `Investigation.calibration`)
  - `evals/score.py` (`CaseScore.p`, set in `score_case`)
- Test: `tests/test_calibrate.py` (new)

**Interfaces:**
- Produces:
  - `agent.record.Calibration(features: dict[str, float], p: float | None, inconclusive: bool | None, shown: bool = False)`
  - `Investigation.rules_answer: Answer | None = None`
  - `Investigation.calibration: Calibration | None = None`
  - `CaseScore.p: float | None = None`

- [ ] **Step 1: Write D-092 in `docs/DECISIONS.md`.** Title: "A confidence number code
  computes, and the v4 sealed set (2026-12-04; gameplan step 5)". It carries:
  - the context (v2 levels, and why);
  - the decision (features, fit, freeze, inconclusive at 0.5, what `p` never touches);
  - the v4 plan table;
  - the reading, copied verbatim from the spec's "The reading" section, including the
    "if both are kept" rule;
  - the error-analysis rule and the gate before the sealed spend;
  - the budget;
  - the alternatives (B and C);
  - revisit if: `p` is overconfident on v4 while it ranks well, in which case refit on
    more open cases;
  - the ruling on the file location.

  Commit it on its own:
  `docs: D-092, a code-computed confidence number and the v4 set`.

- [ ] **Step 2: Write the failing tests**

```python
def test_old_records_load_without_calibration_or_rules_answer():
    inv = Investigation(dataset="toy", alert=ALERT)
    again = Investigation.model_validate_json(
        inv.model_dump_json(exclude={"calibration", "rules_answer"})
    )
    assert again.calibration is None and again.rules_answer is None


def test_score_carries_p_when_the_record_has_one(case_with_answer, inv_with_answer):
    inv = inv_with_answer.model_copy(update={"calibration": Calibration(
        features={}, p=0.7, inconclusive=False)})
    assert score_case(case_with_answer, inv).p == 0.7
    assert score_case(case_with_answer, inv_with_answer).p is None
```

  The fixtures build a minimal `Case` and an `Investigation` with an `Answer`. Reuse
  helpers from `tests/test_score.py` if they exist.

- [ ] **Step 3: Run the tests.** `ENV && uv run pytest tests/test_calibrate.py -q`.
  Expected: they FAIL, because `Calibration` is not defined.
- [ ] **Step 4: Add the model, the two fields and `CaseScore.p`.**
  `score_case` sets `p=inv.calibration.p if inv.calibration else None`.
- [ ] **Step 5: Run the tests.** `ENV && uv run pytest tests/test_calibrate.py tests/test_score.py -q`.
  Expected: PASS.
- [ ] **Step 6: Commit:** `feat(record): Calibration, rules_answer and a score's p (D-092)`.

### Task 2: `agent/calibrate.py`, the graph node and the report line

**Files:**
- Create: `agent/calibrate.py`
- Modify:
  - `agent/graph.py`: `AGENT_NODES` gains `"calibrate"` after `"draft"`. The
    `hypothesize` step saves `rules_answer`.
  - `agent/report.py`: the gated line.
- Test: `tests/test_calibrate.py`

**Interfaces:**
- Consumes: `Calibration`, `Investigation.rules_answer` (Task 1);
  `agent.restore.restore(ctx, inv, pairs) -> (RestoreResult, Evidence)`;
  `agent.verdicts._announced(h, inv)`; `agent.adjudicate.STRONG_DISTANCE`,
  `STRONG_SHARE`.
- Produces:
  - `FEATURES: tuple[str, ...] = ("own_test", "rivals", "rules_agree", "note_backed", "strength", "level_high")`
  - `INCONCLUSIVE = 0.5`, `MAX_RIVALS = 3`, `MAX_STRENGTH = 2.0`
  - `class Calibrator(BaseModel)`: `intercept: float`, `coefs: dict[str, float]`,
    `l2: float`, `level_rates: dict[str, float]` (keys "medium" and "high"),
    `shown: bool = False`, `fitted_on: list[str]`, `cases: int`, `runs: int`
  - `features(inv: Investigation, ctx: RunContext) -> dict[str, float] | None`
  - `probability(cal: Calibrator, x: dict[str, float]) -> float`
  - `load_calibration(dataset: str, folder: Path | None = None) -> Calibrator | None`.
    It reads `<folder or paths.dataset_dir(dataset)>/calibration.yaml` and returns None
    if the file is missing.
  - `calibrate(inv: Investigation, ctx: RunContext, cal: Calibrator | None) -> Investigation`

**Feature rules** (the spec's table, made exact):
- `features` returns **None** when `inv.adjudication is None` (ablation) or
  `inv.answer.cause_type is None` (abstained).
- **Answer kinds:**
  - *segment:* `internal_business_change` or `external_event` with `answer.pairs`;
  - *data:* `pipeline_data_bug`;
  - *dashboard:* `dashboard_logic_bug`;
  - *definition:* `definition_change`;
  - *none:* `no_real_change`;
  - anything else (a broad external event with no pair): `own_test = 0`, `rivals = 0`,
    `strength = 1`.
- **`own_test`:**
  - *segment:* `restore(ctx, inv, [answer.pairs[0]])[0].verdict` maps
    `explains` → 1, `explains_part` → 0.5, anything else (including a refusal) → 0.
  - *data:* 1 if some `inv.checks` entry has `not passed and table == answer.object`.
  - *dashboard:* 1 if `inv.reconcile` and `inv.reconcile.mismatch`.
  - *definition:* 1 if `inv.rules_answer` has cause type `definition_change`.
  - *none:* 1 if `inv.baseline.status == "no_real_change"`.
- **`rivals`:**
  - *segment:* the count of `attribution.ranked` items with `explained_share >= 0.5` and
    `dimension != pairs[0].dimension`.
  - *none:* the count of `scan.findings` with `flagged`.
  - Both are capped at 3.
- **`rules_agree`:** 1 if `rules_answer` has the same `cause_type` and the same first
  pair (both have none), or the same `object` for data, dashboard and definition.
- **`note_backed`:** 1 if some supported hypothesis has
  `pairs[:1] == answer.pairs[:1]` and `_announced(h, inv)`.
- **`strength`:**
  - *segment:* `min(2, max(abs(distance) / STRONG_DISTANCE, share / STRONG_SHARE))` from
    the scan finding and the ranked item of `pairs[0]`, each 0 if missing;
  - otherwise 1.
- **`level_high`:** 1 if `adjudication.confidence == "high"`.
- **`calibrate`:**
  - With features None, it returns `inv` unchanged.
  - Otherwise it sets `Calibration(features=x, p=None, inconclusive=None)` when `cal` is
    None.
  - Otherwise it sets `p = probability(cal, x)`, `inconclusive = p < INCONCLUSIVE`,
    `shown = cal.shown`.
- **Graph:**
  - `steps["calibrate"] = lambda inv: calibrate(inv, ctx, load_calibration(ctx.config.dataset))`.
  - `steps["hypothesize"]` first copies `inv.answer` into `rules_answer`.
- **Report:** in `render_report`, right after the `confidence:` line, and only when
  `inv.calibration and inv.calibration.shown and inv.calibration.p is not None`:
  - `   chance this is right: {p:.2f} (computed by code from its own checks, D-092)`;
  - when inconclusive, also
    `   inconclusive: this answer is more likely wrong than right`.

  `graph._message` already includes `render_report`, so it needs nothing else.

- [ ] **Step 1: Write the failing tests** (toy context; hand-built records where a
  stage's output is needed):

```python
def test_probability_is_the_logistic_of_the_weighted_sum():
    cal = Calibrator(intercept=0.0, coefs={f: 0.0 for f in FEATURES} | {"own_test": 2.0},
                     l2=1.0, level_rates={"medium": 0.3, "high": 0.8},
                     fitted_on=["t"], cases=1, runs=1)
    assert probability(cal, {f: 0.0 for f in FEATURES}) == 0.5
    assert abs(probability(cal, {f: 0.0 for f in FEATURES} | {"own_test": 1.0})
               - 1 / (1 + math.exp(-2.0))) < 1e-12

def test_a_put_back_that_explains_scores_own_test_one(toy_ctx): ...      # restore says explains
def test_a_refused_put_back_scores_own_test_zero(toy_ctx): ...           # Review Focus 1
def test_rivals_count_other_dimensions_at_half_share_capped_at_three(): ...
def test_no_real_change_inside_its_band_has_own_test_one(): ...
def test_rules_agree_needs_the_same_cause_and_first_pair(): ...
def test_no_adjudication_or_an_abstention_gives_no_calibration(toy_ctx): # Review Focus 2
    ...
    assert calibrate(inv, toy_ctx, cal) is inv
def test_without_coefficients_the_features_are_kept_and_p_is_none(toy_ctx): ...
def test_shown_false_leaves_the_report_unchanged(toy_ctx): ...           # Review Focus 4
    assert render_report(with_cal) == render_report(without_cal)
def test_shown_true_prints_p_and_inconclusive_below_half(toy_ctx): ...
    assert "chance this is right: 0.40" in text and "inconclusive:" in text
def test_the_answer_is_untouched_by_calibrate(toy_ctx): ...
    assert out.answer == inv.answer
def test_load_calibration_is_none_without_a_file(tmp_path):
    assert load_calibration("toy", tmp_path) is None
def test_the_agent_graph_runs_calibrate_after_draft():
    assert AGENT_NODES[AGENT_NODES.index("draft") + 1] == "calibrate"
```

- [ ] **Step 2: Run the tests.** `ENV && uv run pytest tests/test_calibrate.py -q`.
  Expected: FAIL (import error).
- [ ] **Step 3: Implement `agent/calibrate.py`, the graph wiring and the report line.**
- [ ] **Step 4: Run the whole suite.**
  `ENV && uv run pytest -q > .superpowers/t2.log 2>&1; tail -3 .superpowers/t2.log`.
  Expected: all pass. Tests that list graph node names or trace stages need `calibrate`
  added; update them, and ledger it.
- [ ] **Step 5: Commit:**
  `feat(agent): the calibrate node, six code-made features and p (D-092)`.

### Task 3: The fit maths and the fit script

**Files:**
- Create: `evals/calibration_fit.py`, `scripts/fit_calibration.py`
- Test: `tests/test_calibration_fit.py`

**Interfaces:**
- Consumes: `FEATURES`, `Calibrator` (Task 2); `RunScore` (`evals.runner`);
  `evals.stats.SEED`.
- Produces:
  - `right(s: CaseScore) -> bool` (`cause_type_ok and where_top1`)
  - `fit_logistic(X: list[list[float]], y: list[int], l2: float, iters: int = 50) -> list[float]`.
    The intercept comes first and is not penalised. Newton's method with a hand-written
    solver for the 7×7 system.
  - `predict(w: list[float], x: list[float]) -> float`
  - `brier(ps: list[float], ys: list[int]) -> float`
  - `calibration_error(ps, ys, bins: int = 5) -> float`: sort by p, cut into `bins`
    groups of equal count (the last group takes the remainder), then the size-weighted
    mean of |mean p − hit rate|.
  - `reliability(ps, ys, bins: int = 5) -> list[tuple[float, float, int]]`, giving
    (mean p, hit rate, n) per bin.
  - `grouped_folds(case_ids: list[str], k: int = 5, seed: int = SEED) -> list[int]`:
    the cases are shuffled once with `random.Random(seed)` and dealt round-robin; every
    run of a case gets its case's fold.
  - `choose_l2(X, y, case_ids, grid=(0.1, 1.0, 10.0)) -> tuple[float, list[float]]`,
    returning the chosen L2 and the out-of-fold p per run. Ties go to the larger L2.
  - `accuracy_at(ps: list[float | None], ys: list[int], coverage: float) -> float | None`.
    `None` in `ps` means abstained and is never covered. It takes the top
    `round(coverage × len(ps))` runs by p, and returns None if fewer answered runs exist.
  - `scripts/fit_calibration.py main(argv)`. The arguments are `--dataset`, one or more
    `--runs FOLDER` (each holding `scores.jsonl` and `<dataset>/<case>_agent_r<i>.json`),
    `--out-md`, and `--write` (write the yaml).
    - It prints each feature's spread (the share of runs off the mode), the
      coefficients and the out-of-fold Brier, calibration error and reliability for `p`.
    - It prints the levels baseline: each level's hit rate on the same runs and its
      Brier.
    - It ends with the gate line: `GATE: pass` or `GATE: stop (p's out-of-fold Brier X is not below the levels' Y)`.
    - With `--write`, it writes `semantic/<dataset>/calibration.yaml` with `shown: false`.

- [ ] **Step 1: Write the failing tests**

```python
def test_brier_of_certain_right_answers_is_zero_and_of_coin_flips_a_quarter():
    assert brier([1.0, 0.0], [1, 0]) == 0.0 and brier([0.5, 0.5], [1, 0]) == 0.25

def test_calibration_error_is_zero_when_p_matches_the_hit_rate():
    assert calibration_error([0.5] * 10, [1, 0] * 5) == 0.0

def test_calibration_error_of_overconfidence():
    assert abs(calibration_error([0.9] * 10, [1, 0] * 5) - 0.4) < 1e-12

def test_the_fit_finds_a_positive_weight_for_a_feature_that_predicts_right():
    X = [[1.0], [1.0], [1.0], [0.0], [0.0], [0.0]]; y = [1, 1, 0, 0, 0, 1]
    w = fit_logistic(X, y, l2=0.1)
    assert w[1] > 0

def test_a_fold_that_is_all_right_still_gives_finite_weights():     # Review Focus 5
    w = fit_logistic([[1.0], [0.0], [1.0]], [1, 1, 1], l2=1.0)
    assert all(math.isfinite(v) for v in w)

def test_folds_keep_a_cases_runs_together():
    folds = grouped_folds(["a", "a", "a", "b", "b", "c"], k=2)
    assert folds[0] == folds[1] == folds[2] and folds[3] == folds[4]

def test_accuracy_at_coverage_never_covers_an_abstention():
    assert accuracy_at([0.9, 0.8, None, 0.1], [1, 0, 0, 0], 0.5) == 0.5
    assert accuracy_at([0.9, None, None, None], [1, 0, 0, 0], 0.5) is None

def test_the_fit_script_writes_a_frozen_unshown_file(tmp_path): ...   # two fake folders
    assert cal.shown is False and set(cal.coefs) == set(FEATURES)
```

- [ ] **Step 2: Run the tests.** `ENV && uv run pytest tests/test_calibration_fit.py -q`.
  Expected: FAIL (import error).
- [ ] **Step 3: Implement both files.**
- [ ] **Step 4: Run the tests.** `ENV && uv run pytest tests/test_calibration_fit.py -q`.
  Expected: PASS.
- [ ] **Step 5: Commit:**
  `feat(evals): fit, Brier, calibration error and the fit script (D-092)`.

### Task 4: v4 plumbing (splits, the quiet-week key, the stricter decoy check)

**Files:**
- Modify:
  - `evals/recipes.py`: the `Case.split` Literal gains `v4_shakeout` and `v4`;
    `EvalConfig` gains `v4_shakeout_seed`, `v4_shakeout_plan`, `v4_seed` and `v4_plan`,
    as the v3 fields are declared.
  - `evals/generate.py`: `SEALED` gains `"v4"`; `case_key` handles quiet templates.
  - `evals/cli.py`: `SPLITS` gains `v4_shakeout` and `v4`; `open_case_keys` reads
    `v4_shakeout` too.
  - `evals/templates/v2.py`: `check_decoy`.
  - `evals/datasets/olist.yaml`: the seeds and plans.
- Test: `tests/test_generate.py` and the v2 template tests (add to the existing files).

**Interfaces:**
- Produces:
  - `QUIET_TEMPLATES = ("nothing_happened", "quiet_loud_note", "quiet_week")` in
    `evals/generate.py`.
  - `case_key` returns `("quiet", metric, week, "")` for any template in
    `QUIET_TEMPLATES`. Two quiet cases on one (metric, week) are then the same case,
    whatever their note.
- `olist.yaml`, with the comment "D-092: seeds chosen 2026-12-04, before any v4 case was
  drawn":
  - `v4_shakeout_seed: 20261206`, with plan `note_picks_segment` 2, `note_explains` 2,
    `decoy_note` 2, `quiet_loud_note` 2, `nothing_happened` 2, `segment_drop` 1,
    `missing_day` 1.
  - `v4_seed: 20261207`, with plan `note_picks_segment` 16, `note_explains` 6,
    `decoy_note` 8, `quiet_loud_note` 10, `nothing_happened` 10, `segment_drop` 4,
    `missing_day` 2, `duplicate_load` 2.
- `check_decoy`: after the existing scan test, `restore(ctx, scanned_inv, [decoy pair])`.
  A verdict in `("explains", "explains_part")` returns False.

- [ ] **Step 1: Write the failing tests**

```python
def test_two_quiet_templates_on_one_metric_week_are_the_same_case():
    a = case_key("nothing_happened", ALERT, {})
    b = case_key("quiet_loud_note", ALERT, {"note": "big launch"})
    assert a == b == ("quiet", ALERT.metric, ALERT.week_start, "")

def test_other_templates_keep_their_params_in_the_key():
    assert case_key("segment_drop", ALERT, {"x": 1}) != case_key("segment_drop", ALERT, {"x": 2})

def test_a_decoy_whose_put_back_explains_is_refused(toy_ctx): ...  # decoy = the dropped segment
    assert check_decoy(toy_ctx, alert, params) is False

def test_v4_is_sealed_and_v4_shakeout_is_open():
    assert "v4" in SEALED and "v4_shakeout" not in SEALED and "v4_shakeout" in SPLITS
```

- [ ] **Step 2: Run the tests.** `ENV && uv run pytest tests/test_generate.py -q -k "quiet or sealed"`
  and the decoy test. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the whole suite.** Expected: all pass.
- [ ] **Step 5: Commit:**
  `feat(evals): the v4 splits, one key per quiet week, a stricter decoy check (D-092)`.

### Task 5: `scripts/v4_report.py`, with the reading tested before any v4 case exists

**Files:**
- Create: `scripts/v4_report.py`
- Test: `tests/test_v4_report.py`

**Interfaces:**
- Consumes: `brier`, `calibration_error`, `reliability`, `accuracy_at`, `right`
  (Task 3); `paired_ci`, `bootstrap_ci`, `per_case_means` (`evals.stats`);
  `owner_by_top_segment` (`scripts/v2_extra.py`); `load_calibration` (Task 2).
- Produces:
  - `GUARD = 0.10`
  - `reading(primary: tuple[float, float, float], ece: float) -> str` returns one of:
    - `"The number beats the levels."` when low > 0 and ece ≤ 0.10;
    - `"The number ranks better but is not calibrated."` when low > 0 and ece > 0.10;
    - `"The number ties the levels."` when low ≤ 0 ≤ high;
    - `"The levels beat the number."` when high < 0.
  - `primary(scores, level_rates) -> tuple[float, float, float]`: per case, over the
    answered runs that have `p`, mean (level rate − y)² minus mean (p − y)². Then
    `bootstrap_ci` over cases.
  - `d087_reading(a: list[RunScore], b: list[RunScore], owners: dict[str, str]) -> tuple[str, dict]`:
    - It applies `owner_by_top_segment` to both arms and pairs runs by (case, run).
    - A run is "right" when `owner_ok and where_top1`.
    - It counts right→wrong and wrong→right, and the runs each family lost.
    - It returns `"keep D-087"` or `"revert D-087"` plus the counts.
  - `quiet_rates(scores, row) -> tuple[float, float, float]`: the false-alarm rate over
    the quiet templates, with its interval.
  - `report(arm_a, arm_b, level_rates, owners) -> str`. In order:
    - the reading line;
    - the primary and guard figures;
    - the "if both kept" line;
    - the reliability table;
    - accuracy at coverage 1.0, 0.8 and 0.6 for `p`, and the levels' accuracy at "high
      only" and "high or medium";
    - the share under 0.5 and the accuracy of the rest;
    - per family;
    - quiet weeks for agent and b1plus;
    - D-087's counts and verdict;
    - spend.
  - `main(argv)`: `scores_a.jsonl scores_b.jsonl dataset`. Families come from
    `RunScore.template`, never from case files.

- [ ] **Step 1: Write the failing tests**

```python
def test_reading_four_ways():
    assert reading((0.05, 0.01, 0.09), 0.08) == "The number beats the levels."
    assert reading((0.05, 0.01, 0.09), 0.12) == "The number ranks better but is not calibrated."
    assert reading((0.01, -0.02, 0.04), 0.05) == "The number ties the levels."
    assert reading((-0.05, -0.09, -0.01), 0.05) == "The levels beat the number."

def test_the_guard_bar_is_inclusive():
    assert reading((0.05, 0.01, 0.09), 0.10) == "The number beats the levels."

def test_primary_ignores_abstained_runs_and_runs_without_p(): ...

def test_d087_keeps_only_if_gains_cover_losses_and_no_family_loses_two(): ...
    # 3 wrong->right in family x, 2 right->wrong in family y -> "revert D-087" (y lost 2)

def test_quiet_rates_count_any_named_cause_as_a_false_alarm(): ...
```

- [ ] **Step 2: Run the tests.** `ENV && uv run pytest tests/test_v4_report.py -q`.
  Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the tests.** `ENV && uv run pytest tests/test_v4_report.py -q`.
  Expected: PASS.
- [ ] **Step 5: Commit:**
  `feat(scripts): the v4 report applies D-092's reading and D-087's rule`.

### Task 6: The fit run on open cases, error analysis and the frozen file

**Files:**
- Create:
  - `semantic/olist/calibration.yaml`
  - `evals/results/calibration_fit_olist.md`
- Modify: `docs/DECISIONS.md` (the D-092 fit notes)

- [ ] **Step 1: Run the dev agent runs, replayed from the cache.**
  `ENV && SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split dev --rows agent --runs 3 --max-usd 0.10 > .superpowers/fit_dev.log 2>&1; tail -5 .superpowers/fit_dev.log`.
  Expected: 345 runs, spent ≤ $0.10. Then copy the folder aside:
  `cp -r "$SHERLOG_DATA_DIR/runs/eval" "$SHERLOG_DATA_DIR/runs/step5_fit_dev"`.
- [ ] **Step 2: Run the v2_shakeout agent runs.**
  `ENV && SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split v2_shakeout --rows agent --runs 3 --max-usd 0.35 > .superpowers/fit_v2s.log 2>&1; tail -5 .superpowers/fit_v2s.log`.
  Expected: 33 runs, spent ≤ $0.35. Copy aside to `runs/step5_fit_v2s`.
- [ ] **Step 3: Error analysis, one round.**
  `ENV && uv run python -m scripts.fit_calibration --dataset olist --runs "$SHERLOG_DATA_DIR/runs/step5_fit_dev" --runs "$SHERLOG_DATA_DIR/runs/step5_fit_v2s" --out-md evals/results/calibration_fit_olist.md`.
  Read the spreads, the signs and 10 out-of-fold misses. Apply the spec's rule:
  - drop or redefine a feature only if it is constant or nearly so (under 5% of runs
    off the mode), or if its sign has no plain reason that can be written down;
  - make at most one change round;
  - log each change under D-092 and in the ledger as a `Ruling:`.

  Any code change goes test-first in Task 2's test file.
- [ ] **Step 4: Fit and write the file.** Re-run the Step 3 command with `--write`.
  Expected: the file is written with `shown: false`, and the last line is `GATE: pass` or
  `GATE: stop ...`. Either result is recorded in D-092 and goes on to Task 7.
- [ ] **Step 5: Run the whole suite, then commit.** Commit the file, the fit report and
  the D-092 notes:
  `eval: the calibration fit on open cases, frozen unshown (D-092)`.

### Task 7: Shake-out, freeze and seal

- [ ] **Step 1: Generate the shake-out.**
  `ENV && uv run python -m evals.cli generate --dataset olist --split v4_shakeout`.
  Expected: 12 cases. A template that cannot draw is fixed test-first, as a check of the
  test only.
- [ ] **Step 2: Run the shake-out with rules only.**
  `ENV && uv run python -m evals.cli eval --dataset olist --split v4_shakeout --rows b1plus --runs 1 --max-usd 0 --out evals/results/v4_shakeout_olist.md`.
  Record two things in D-092: how many decoy draws the stricter check refused (from the
  generator's redraw count), and how many unused quiet (metric, week) pairs are left
  (count the eligible weeks × metrics minus the open quiet keys). If fewer than 20
  remain, apply the spec's fallback and disclose it.
- [ ] **Step 3: Run the whole suite, then commit.** Commit the shake-out cases and
  results (`eval: the v4 shake-out, rules only (D-092)`), then
  `git tag v4-freeze`.
- [ ] **Step 4: Check the deny rule.** Confirm the owner's deny rule for
  `evals/cases/v4/**` is in `.claude/settings.json`. If it is missing, stop and ask; this
  is the one planned stop.
- [ ] **Step 5: Seal the set.**
  `ENV && uv run python -m evals.cli generate --dataset olist --split v4`.
  Expected: only the count, 58. Commit the cases without opening them:
  `eval: the sealed v4 set, generated once (D-092)`.

### Task 8: Arm A, the sealed run

- [ ] **Step 1: Run arm A.**
  `ENV && SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split v4 --rows b1plus,agent --runs 3 --max-usd 1.45 --out evals/results/v4_olist_armA.md > .superpowers/v4a.log 2>&1; tail -5 .superpowers/v4a.log`.
  Expected: 58 b1plus runs and 174 agent runs, spent ≤ $1.45.
- [ ] **Step 2: Keep the results.** Copy `runs/eval` aside to `runs/step5_v4_armA`, and
  `scores.jsonl` to `evals/results/v4_olist_scores_armA.jsonl`. Commit:
  `eval: v4 arm A, run once (D-092)`.

### Task 9: Arm B (D-087), and both readings

- [ ] **Step 1: Re-apply D-087's change.**
  `git cherry-pick -n 7791643`, then restore `docs/DECISIONS.md` from HEAD, dropping that
  commit's docs hunk. Its five tests are in `tests/test_lead_cause.py`.
- [ ] **Step 2: Run the whole suite.** Expected: all pass. Fix any conflict with Task 2's
  graph change and ledger it.
- [ ] **Step 3: Replay arm B.**
  `ENV && SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split v4 --rows agent --runs 3 --max-usd 0.10 > .superpowers/v4b.log 2>&1`.
  Copy aside to `runs/step5_v4_armB`, with the scores at
  `evals/results/v4_olist_scores_armB.jsonl`.
- [ ] **Step 4: Write the report.**
  `ENV && uv run python -m scripts.v4_report evals/results/v4_olist_scores_armA.jsonl evals/results/v4_olist_scores_armB.jsonl olist > evals/results/v4_olist.md`.
- [ ] **Step 5: Act on the D-087 verdict.**
  - "keep": commit the re-applied change as
    `fix: one lead cause for the report and its owner (D-087, kept on v4)`.
  - "revert": `git checkout -- .` and commit nothing.
- [ ] **Step 6: Act on the `p` reading.** If it is "beats" (and, with D-087 kept, arm B
  also meets the primary and the guard), set `shown: true` in `calibration.yaml`.
  Otherwise `git rm semantic/olist/calibration.yaml`. Then run the whole suite and
  commit: `eval: v4 readings applied (D-092, D-087)`.

### Task 10: Publish

**Files:**
- Modify:
  - `docs/DECISIONS.md`: a D-092 Result, and a D-087 "Blind test" result.
  - `EVAL_REPORT.md`: a v4 section.
  - `README.md`: a v4 subsection, with the loss first if it is one.
  - `docs/GATES.md`: Gate 63, the explain-back for `calibrate.py`, the fit and the
    report.
  - `docs/BUILD_LOG.md`.
  - `docs/FAILURES.md`: every real failure met.
  - `scripts/export_site_data.py`: `_v4()` and `"v4"` in `_scoreboard()`.
  - `site/lib/data.ts`: a `V4` type.
  - `site/app/scoreboard/page.tsx`: one static section, "When Sherlog says how sure it
    is". It shows the reading, the reliability table and the quiet-week rate, and
    states a loss first.
- Test: `tests/test_site_export.py`, for the `v4` keys, with every number drawn from
  the saved scores.

- [ ] **Step 1: Write the failing export test, then implement `_v4()`.** Run the export
  and the site build: `cd site && npm run build`. Expected: the build succeeds.
- [ ] **Step 2: Write the docs.** Every figure is copied from `evals/results/v4_olist.md`.
- [ ] **Step 3: Run the whole suite, ruff check and format, then commit:**
  `docs, site: publish v4 (D-092, D-087)`.
