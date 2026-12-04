# The model picks the columns to scan — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On a widened Olist table, compare three ways of choosing the columns Sherlog scans (the hand list, code scanning every shortlisted column, the model's per-alert picks) on a new sealed set, under a target written before the set exists, and publish the result.

**Architecture:** A separate dataset config `olist_wide` reads the same raw Olist files through wider views. Code profiles a metric's view and shortlists usable columns (`agent/profile.py`); the model picks up to 6 per alert from that shortlist (`agent/pick.py`); the chosen list replaces the metric's dimensions in a copy of the run context, so every stage and tool reads it. Two new rows run the rules pipeline (`run_b1`) with the shortlist or the picks; a sealed `v3` split built from new templates scores them once.

**Tech Stack:** Python 3.12, uv, pytest, ruff, DuckDB (read-only), Pydantic; the existing OpenAI client with its disk cache; Next.js static site for the scoreboard.

**Spec:** `docs/superpowers/specs/2026-12-04-model-picks-columns-design.md`

## Global Constraints

- D-091 in `docs/DECISIONS.md` before any code; its target is written before the `v3` split is generated and never changed after.
- The target, verbatim: primary, on the 32 cases with a planted segment, `b1plus_pick` beats `b1plus_scan` on **where top 1** by at least **+0.10**, with a 95% paired interval that excludes 0. Guards: on the 8 *hand column* cases, `b1plus_pick` is no more than 0.05 below `b1plus` on where top 1; on the 8 quiet weeks, its false alarms are no more than `b1plus_scan`'s.
- Readings, verbatim: pick beats scan (the model earns the job); pick ties scan (code alone removes the setup; the model adds nothing here); scan beats pick (published as a loss, first).
- `semantic/olist/`, `context/olist/`, `evals/datasets/olist*.yaml` do not change. Every saved Olist run and its reply cache stay comparable.
- Owner routing stays a lookup; each new column's owner is distinct from the five hand owners (`regional-ops`, `marketplace`, `category-management`, `payments`, `pricing`) and marked simulated.
- The profile's cut-offs keep the five hand columns; no city column; no case plants in `is_late` or order status.
- The pick reads the change log only; it may name only shortlisted columns; at most `MAX_PICKS = 6`.
- Budget: hard stop $0.50 for D-091 (the project cap is $5). Unit tests never call the API; real calls only in the eval runs below, with `SHERLOG_ALLOW_API=1` on that command alone.
- Sealed hygiene: `v3_shakeout` open; `v3` generated once, nothing printed but the count, never read; reads of `evals/cases/v3/**` denied (the owner adds the rule).
- No dataset names in `agent/`, `evals/` outside `evals/datasets`, `mcp_server/`, `replay/`.
- Every uv command in Git Bash: `cd` to the repo root, then `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data" PYTHONIOENCODING=utf-8`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Work on branch `model-picks`; no merge or push without the owner.

## Review Focus

1. A pick reply naming a column that is not shortlisted, a duplicate, more than 6 names, or nothing usable: code keeps only shortlisted names, dedupes, cuts to 6, and with none left falls back to the whole shortlist with `fallback=True`. Pinned in Task 3.
2. The planted week leaking into the profile: the profile reads only the weeks before the alert, so a plant cannot add or remove a column. Pinned in Task 2.
3. A column the metric itself is built from (its date column, a column in its numerator, denominator or filter, such as `is_delivered` or `is_late` for the late rate) must never be shortlisted: cutting a metric by its own numerator is meaningless. Pinned in Task 2.
4. A planted *new column* segment the scan can never see (its column dropped by the profile): every column the v3 templates plant in must be on the shortlist of the base data, or generation fails loudly. Pinned in Task 5.
5. The agent's tools rejecting a chosen column: with a swapped context, `segment_history` and the other dimension-checking tools must accept the chosen columns and reject the rest. Pinned in Task 3.

---

### Task 1: D-091, and the `olist_wide` dataset

**Files:**
- Modify: `docs/DECISIONS.md` (append D-091)
- Create: `semantic/olist_wide/dataset.yaml`, `semantic/olist_wide/metrics.yaml`, `context/olist_wide/` (copy of `context/olist/` with the new owners), `dashboards/olist_wide/` (copy), `evals/datasets/olist_wide.yaml`, `evals/datasets/olist_wide_phrases.yaml` (copy)
- Test: `tests/test_olist_wide.py`

**Interfaces:**
- Produces: dataset `olist_wide`, loadable with `load_config(paths.dataset_dir("olist_wide"))`; its base DB at `paths.base_db("olist_wide")`; new view columns `installments_band`, `review_score`, `weight_band`, `freight_band`, `order_status`, `is_late` (order_facts already has the last two), plus `order_id`, `customer_id`, `seller_id`, `customer_zip`, `product_category_pt`; owners for the four cause columns under `dimensions:` in `context/olist_wide/owners.yaml`.

- [ ] **Step 1: Write D-091** from the spec: what (the four parts of "The design"), why, alternatives (once per dataset, re-order only, existing or shared sealed sets), the four calls, the target and readings verbatim from Global Constraints, the cut-offs' starting values (`MAX_DISTINCT = 100`, `MAX_EMPTY = 0.5`, `DETERMINES = 0.99`, `MAX_PICKS = 6`) "to be fixed on the shake-out before `v3` is generated", the budget, revisit-if (the picks fall back in more than a quarter of runs; or the shake-out shows the planted new-column drops are too weak for any arm). Commit it alone: `docs: D-091 the model picks the columns to scan, before any code`.

- [ ] **Step 2: Write the failing tests** in `tests/test_olist_wide.py`

```python
def test_olist_wide_is_olist_with_wider_views():
    wide, base = load_config(dataset_dir("olist_wide")), load_config(dataset_dir("olist"))
    assert wide.tables == base.tables and wide.pipelines == base.pipelines
    assert {n: m.dimensions for n, m in wide.metrics.items()} == {
        n: m.dimensions for n, m in base.metrics.items()}  # the hand arm is today's list

def test_new_cause_columns_have_their_own_simulated_owners():
    owners = yaml.safe_load((context_src_dir("olist_wide") / "owners.yaml").read_text("utf-8"))
    hand = set(yaml.safe_load((context_src_dir("olist") / "owners.yaml").read_text("utf-8"))["dimensions"].values())
    for col in ("installments_band", "review_score", "weight_band", "freight_band"):
        assert owners["dimensions"][col] not in hand

@pytest.mark.skipif(not (base_db("olist").is_file() and base_db("olist_wide").is_file()), reason="no base DBs")
def test_wide_views_keep_every_old_column():  # values unchanged: same columns, same rows
    old = [c for c, *_ in olist_con.execute("DESCRIBE order_facts").fetchall()]
    q = f"SELECT {', '.join(old)} FROM order_facts ORDER BY order_id"
    assert olist_con.execute(q).fetchall() == wide_con.execute(q).fetchall()
```

- [ ] **Step 3: Run, see them fail** (`uv run pytest tests/test_olist_wide.py -q` → errors: no `semantic/olist_wide`).

- [ ] **Step 4: Create the config.** Copy Olist's files; widen `order_facts` (and `item_facts` where the revenue metric reads items) with: `installments_band` from `order_payments.payment_installments` of the first payment (`1`, `2-3`, `4-6`, `7-10`, `11+`), `review_score` (the order's first review, as text `1`..`5`), `weight_band` from the first item's `products.product_weight_g` (5 bands), `freight_band` from total freight (5 bands), `customer_zip` (prefix), the ids, and `product_category_pt`. Owners (simulated): e.g. `credit-risk`, `customer-experience`, `fulfilment`, `logistics-pricing`. Add `v3_cause_columns: [installments_band, review_score, weight_band, freight_band]` and placeholder `v3_shakeout_seed/plan`, `v3_seed/plan` (filled in Task 5) to `evals/datasets/olist_wide.yaml`; add the keys to `EvalConfig` in `evals/recipes.py`. Build the base DB: `uv run python -m agent.cli load --dataset olist_wide --raw "$SHERLOG_DATA_DIR/raw/olist"` (check the Olist raw path first; the raw files are never committed).

- [ ] **Step 5: Run to pass**, then `uv run pytest -q` on the config and site tests that read every dataset.

- [ ] **Step 6: Commit** `feat(data): the olist_wide dataset, Olist read through wider views (D-091)`.

### Task 2: The profile and the shortlist (code)

**Files:**
- Create: `agent/profile.py`
- Test: `tests/test_profile.py`

**Interfaces:**
- Produces:
  - `MAX_DISTINCT = 100`, `MAX_EMPTY = 0.5`, `DETERMINES = 0.99`
  - `class ColumnProfile(BaseModel)`: `name: str`, `distinct: int`, `empty: float`, `examples: list[str]` (up to 5 most common values), `dropped: str | None` (why it is off the shortlist: `"metric"`, `"constant"`, `"too many values"`, `"mostly empty"`, `"identifier"`, `"rolls up into <col>"`; None when kept)
  - `profile_columns(con, metric: MetricConfig, week: date, period: Period) -> list[ColumnProfile]` — every column of `metric.source`, measured over the `period.history` periods before `week` (never `week` itself)
  - `shortlist(con, metric: MetricConfig, week: date, period: Period) -> list[ColumnProfile]` — the kept profiles, in view order

- [ ] **Step 1: Failing tests** on a small in-memory DuckDB view built in the test (columns: `day DATE`, `order_id` unique, `state` 3 values, `city` determining `state`, `state_copy` equal to `state`, `status` constant, `note` 80% empty, `amount` numeric numerator, `flag` used in the metric filter, `band` 4 values):

```python
def test_shortlist_keeps_usable_columns_and_says_why_others_left():
    kept = [p.name for p in shortlist(con, metric, WEEK, Period("week"))]
    assert kept == ["state", "band"]
    why = {p.name: p.dropped for p in profile_columns(con, metric, WEEK, Period("week"))}
    assert why["order_id"] == "identifier" and why["status"] == "constant"
    assert why["note"] == "mostly empty" and why["city"] == "rolls up into state"
    assert why["state_copy"] == "rolls up into state"     # a near-copy: the first in view order stays
    assert why["day"] == why["amount"] == why["flag"] == "metric"   # Review Focus 3

def test_the_alert_week_is_never_profiled():  # Review Focus 2
    # rows only in WEEK carry a new value of `band`; it must not appear in examples or counts
    assert "new" not in next(p for p in profile_columns(...) if p.name == "band").examples

def test_a_column_with_too_many_values_is_dropped(): ...  # 101 distinct -> "too many values"
```

- [ ] **Step 2: Run, see them fail** (`ImportError`).
- [ ] **Step 3: Implement.** Metric columns via `sqlglot` column references in `numerator`, `denominator`, `filter`, plus `date_column`. "A determines B": over the profiled rows, the sum over A's values of the most common B's row count, divided by rows, is at least `DETERMINES`; of a pair where A determines B, drop A when A has more distinct values than B, and the later column in view order when they tie. Every query through the existing read-only connection; no f-string values (identifiers quoted).
- [ ] **Step 4: Run to pass**; then on the real base DB, print `shortlist` for each `olist_wide` metric at one week and check by eye that the five hand columns and the four cause columns are kept and ids, zip, the Portuguese name and the metric columns are dropped (ledger the output).
- [ ] **Step 5: Commit** `feat(agent): profile a metric's columns and shortlist the usable ones (D-091)`.

### Task 3: The pick, and a run on a chosen list (model)

**Files:**
- Create: `agent/pick.py`
- Modify: `agent/record.py` (new `ColumnChoice`; `Investigation.columns`)
- Test: `tests/test_pick.py`

**Interfaces:**
- Consumes: `shortlist`, `ColumnProfile` (Task 2).
- Produces:
  - in `agent/record.py`: `class ColumnChoice(BaseModel)`: `how: Literal["hand", "scan", "pick"]`, `columns: list[str]`, `fallback: bool = False`, `reasons: dict[str, str] = {}`; `Investigation.columns: ColumnChoice | None = None`
  - in `agent/pick.py`: `MAX_PICKS = 6`; `class PickedColumn(BaseModel)`: `name: str`, `category: Literal["acquisition", "audience", "product", "payment", "logistics", "geography", "data quality"]`, `reason: str`; `class PickReply(BaseModel)`: `columns: list[PickedColumn]`
  - `with_columns(ctx: RunContext, metric: str, columns: list[str]) -> RunContext` — a copy whose config's metric has `dimensions=columns`; the original untouched
  - `scan_choice(alert: Alert, ctx: RunContext) -> ColumnChoice` — `how="scan"`, every shortlisted column
  - `choose_columns(alert: Alert, ctx: RunContext, llm: LLMClient) -> ColumnChoice` — runs `baseline_stage` and `changes_stage` on a fresh record, sends one `llm.complete(PickReply, SYSTEM, user, step="pick")`, cleans the reply
  - `run_on(alert: Alert, ctx: RunContext, choice: ColumnChoice) -> Investigation` — `run_b1` on `with_columns(...)`, with `inv.columns = choice`

- [ ] **Step 1: Failing tests** with a scripted LLM (the pattern in `tests/test_free_sql.py`) on the toy dataset; `pc(name)` builds `PickedColumn(name=name, category="product", reason="r")`:

```python
def test_the_reply_is_cleaned_to_shortlisted_unique_names():  # Review Focus 1
    reply = PickReply(columns=[pc("band"), pc("band"), pc("made_up"), *[pc(c) for c in SEVEN]])
    choice = choose_columns(ALERT, ctx, scripted(reply))
    assert choice.how == "pick" and len(choice.columns) <= MAX_PICKS
    assert len(set(choice.columns)) == len(choice.columns)
    assert set(choice.columns) <= {p.name for p in shortlist(...)} and not choice.fallback

def test_nothing_usable_falls_back_to_the_whole_shortlist():
    choice = choose_columns(ALERT, ctx, scripted(PickReply(columns=[pc("made_up")])))
    assert choice.fallback and choice.columns == [p.name for p in shortlist(...)]

def test_the_pick_prompt_holds_the_change_log_and_the_shortlist_only():
    llm = scripted(...); choose_columns(ALERT, ctx, llm)
    user = llm.calls[0].user
    assert all(p.name in user for p in shortlist(...)) and "order_id" not in user

def test_a_run_on_a_choice_scans_only_those_columns_and_records_it():
    inv = run_on(ALERT, ctx, ColumnChoice(how="scan", columns=["band"]))
    assert {f.dimension for f in inv.scan.findings} == {"band"} and inv.columns.how == "scan"
    assert ctx.config.metrics[ALERT.metric].dimensions == ORIGINAL   # untouched

def test_tools_accept_the_chosen_columns_only():  # Review Focus 5
    swapped = with_columns(ctx, ALERT.metric, ["band"])
    # call the segment-history tool on "band" (accepted) and on a hand column not chosen (refused)
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** The system prompt: pick up to 6 columns that could explain the move, spread across categories, from the list only, with a one-line reason each; results of a change (late, status) are not causes. The user text: the alert line, the metric definition, the change-log entries (`inv.changes`, inside `<data>` as untrusted text), and for each shortlisted column its name, distinct count, empty share and examples. Reasons go into `ColumnChoice.reasons`; never into an answer.
- [ ] **Step 4: Run to pass**, then `uv run pytest -q` (the record gained a field: saved runs must still load).
- [ ] **Step 5: Commit** `feat(agent): the model picks the columns per alert; a run on a chosen list (D-091)`.

### Task 4: The rows

**Files:**
- Modify: `evals/runner.py` (`RULE_ROWS`, `MODEL_ROWS`, `NO_PROOF_ROWS`, `COMPARE`, `_run_one`), `evals/cli.py` (`ROWS`)
- Test: `tests/test_eval_runner.py`

**Interfaces:**
- Consumes: `scan_choice`, `choose_columns`, `run_on` (Task 3).
- Produces: rows `b1plus_scan` (rule row, once per case) and `b1plus_pick` (model row, 3 runs; no put-it-back, so in `NO_PROOF_ROWS`); `COMPARE` gains `("b1plus_pick", "b1plus_scan")`, `("b1plus_pick", "b1plus")`, `("b1plus_scan", "b1plus")`. `b1plus` stays the hand arm.

- [ ] **Step 1: Failing tests:** `b1plus_scan` on a toy case records `columns.how == "scan"`; `b1plus_pick` with a scripted model records `how == "pick"` and its usage; both appear in the report's comparison block.
- [ ] **Step 2: Run, see them fail.** **Step 3: Implement** (two branches in `_run_one`, beside `b1plus`). **Step 4: Run to pass**, then the runner and CLI test files.
- [ ] **Step 5: Commit** `feat(evals): the b1plus_scan and b1plus_pick rows (D-091)`.

### Task 5: The v3 templates and splits

**Files:**
- Create: `evals/templates/v3.py`, `evals/datasets/olist_wide_v2_phrases.yaml` (Olist's v2 phrases plus messy forms for the four cause columns' segments)
- Modify: `evals/templates/__init__.py`, `evals/templates/segment_drop.py` (`draw(env, dimensions=None)`), `evals/generate.py` (`SEALED` gains `"v3"`), `evals/cli.py` (`SPLITS`, `open_case_keys` gains `v3_shakeout`), `evals/datasets/olist_wide.yaml` (seeds and plans)
- Test: `tests/test_v3_templates.py`, `tests/test_v2_phrases.py` (cover the new phrase file)

**Interfaces:**
- Consumes: `shortlist` (Task 2); `segment_drop`, `v2._note`, `business.NOTHING_HAPPENED`.
- Produces: templates `new_column` (a drop in a `v3_cause_columns` segment, no note), `new_column_note` (the same, with a messy `reasons` note naming it), `hand_column` (`segment_drop` on the hand five), `decoy_column_note` (a drop in one cause column; a messy `cuts` note about another cause column with another owner that did not move, checked as `check_decoy` does on a context with every cause column), `quiet_week` (`quiet_loud_note`'s plant, nothing moved). Plans: `v3_shakeout` 12 cases (Step 3), `v3` 40 cases: `new_column` 8, `new_column_note` 8, `hand_column` 8, `decoy_column_note` 8, `quiet_week` 8. Seeds chosen now and written in D-091 before generation.

- [ ] **Step 1: Failing tests:** each template draws, applies and verifies on the toy-free path used by `tests/test_v2_templates.py` (follow it); `new_column` never draws a hand column; `decoy_column_note`'s decoy has a different owner; and (Review Focus 4) for every `v3_cause_columns` entry, `shortlist` on `paths.base_db("olist_wide")` at a drawn week keeps it (skip if the base DB is absent), and `draw` raises `DrawError` if a cause column is off the shortlist.
- [ ] **Step 2: Run, see them fail.** **Step 3: Implement**; `v3_shakeout_plan`: `new_column` 3, `new_column_note` 3, `hand_column` 2, `decoy_column_note` 2, `quiet_week` 2. **Step 4: Run to pass**; the phrase test proves B1+'s keyword rule reads none of the new phrases.
- [ ] **Step 5: Commit** `feat(evals): the v3 templates and splits (D-091)`.

### Task 6: The shake-out, the cut-offs fixed, and the freeze

**Files:**
- Modify: `docs/DECISIONS.md` (D-091: the fixed cut-offs and seeds), `docs/BUILD_LOG.md`
- Create: `evals/cases/v3_shakeout/*.yaml` (generated), `evals/results/v3_shakeout_olist_wide.md`

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces: tag `v3-freeze`; D-091's final cut-offs.

- [ ] **Step 1: Generate** `uv run python -m evals.cli generate --dataset olist_wide --split v3_shakeout` (open: printed and read).
- [ ] **Step 2: Run** `SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist_wide --split v3_shakeout --rows b1plus,b1plus_scan,b1plus_pick --runs 3 --max-usd 0.10` (about $0.01). Read every record.
- [ ] **Step 3: Validity rule (a check of the test, not the arms), written in D-091 before this run:** if `b1plus_scan` names the planted segment in fewer than 2 of the 6 *new column* shake-out cases, the plants are too weak for any arm: raise `FRACTION_RANGE` for the v3 templates only, regenerate the shake-out, and log it. If `b1plus` (hand) names a new-column segment, the template is wrong. Fix, ledger, re-run once at most.
- [ ] **Step 4: Fix the cut-offs** from what the shake-out shows (only to keep the five hand and four cause columns and drop the rest); write the final values and the seeds into D-091; commit; tag `v3-freeze`.
- [ ] **Step 5: Stop and ask the owner** to add the deny rule for `evals/cases/v3/**` (as for v2) before Task 8. This is a settings change: the owner's to make.

### Task 7: The v3 report

**Files:**
- Create: `scripts/v3_report.py`
- Test: `tests/test_v3_report.py`

**Interfaces:**
- Consumes: `RunScore`, `eval_report`, `paired_ci`, `per_case_means` (as `scripts/free_sql_v2.py`).
- Definitions: a *false alarm* is a quiet-week run whose cause type is not `no_real_change`; the hand guard is `b1plus_pick` minus `b1plus` mean where top 1 on the *hand column* cases (met if at least -0.05); the quiet guard is met if `b1plus_pick`'s false-alarm rate is at most `b1plus_scan`'s.
- Produces: `reading(primary: dict, hand_guard: float, quiet_guard: bool) -> str` returning `"pick beats scan" | "pick ties scan" | "scan beats pick"`; `report(scores: list[RunScore], families: dict[str, str]) -> str`; `main(argv)` writing `evals/results/v3_olist_wide.md` and `v3_olist_wide_scores.jsonl`.

- [ ] **Step 1: Failing tests** for `reading`: `{"mean": .15, "low": .02, "high": .3}` → "pick beats scan" (guards met); `{"mean": .05, "low": -.1, "high": .2}` → "pick ties scan"; `{"mean": -.15, "low": -.3, "high": -.02}` → "scan beats pick"; a primary met with a failed guard → "pick ties scan" and the report says which guard failed. `report` prints the primary, both guards, owner, cause type, scan vs hand, how often the picks held the planted column (from the records), fallbacks, cost.
- [ ] **Step 2: fail; Step 3: implement; Step 4: pass; Step 5: commit** `feat(scripts): the v3 report applies D-091's reading (D-091)`.

### Task 8: The sealed set, run once

**Files:**
- Create: `evals/cases/v3/*.yaml` (generated, never opened), `evals/results/v3_olist_wide.md`, `evals/results/v3_olist_wide_scores.jsonl`

- [ ] **Step 1: Check** the deny rule is in place and the project's spend leaves room for $0.50 (sum the spends logged in `docs/BUILD_LOG.md`).
- [ ] **Step 2: Generate** `uv run python -m evals.cli generate --dataset olist_wide --split v3` → only the count prints.
- [ ] **Step 3: Run once** `SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist_wide --split v3 --rows b1plus,b1plus_scan,b1plus_pick --runs 3 --max-usd 0.40`, output to a file in the workspace; read only its tail.
- [ ] **Step 4: Report** `uv run python -m scripts.v3_report <scores> olist_wide`; read the reading. If the main run cost less than $0.20, run the reported-only agent row once (Task 8b: an `agent_pick` row like `b1plus_pick` on the agent graph, 1 run per case, built test-first with its own commit) and add it to the report; otherwise skip it and say so.
- [ ] **Step 5: Commit** `eval: v3, the model picks the columns, run once (D-091)`.

### Task 9: Publish

**Files:**
- Modify: `scripts/export_site_data.py` (a `_v3()` block from `evals/results/v3_olist_wide.md`), `site/lib/data.ts`, `site/app/scoreboard/page.tsx`, `site/data/scoreboard.json` (re-exported; revert unrelated `replays.json` churn), `docs/DECISIONS.md` (D-091 Result), `docs/EVAL_REPORT.md`, `README.md`, `docs/GATES.md` (Gate 61), `docs/BUILD_LOG.md`, `docs/FAILURES.md` (real failures found)
- Test: `tests/test_site_export.py`, `tests/test_site_text.py`

- [ ] **Step 1: Failing test:** `scoreboard.json` has `v3` with the reading, the primary interval, both guards and the three rows' where top 1 and owner, read from the committed report.
- [ ] **Step 2: fail; Step 3: implement** the export and a scoreboard section that states the reading first (a loss first, as D-088's); no typed digits in `.tsx`. **Step 4:** tests pass; `npm run build`; browser check of `/scoreboard`.
- [ ] **Step 5: Docs:** D-091 Result, EVAL_REPORT section, README line, Gate 61 walkthrough (file by file, a worked example from a shake-out case, the calls), BUILD_LOG with the spend; FAILURES for anything that broke.
- [ ] **Step 6: Whole suite and lint** (`uv run pytest -q`; ruff excluding the untracked `_template.ipynb`), then commit `docs, site: publish v3 (D-091)`.
