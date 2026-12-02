# The Transfer Set (UCI Online Retail) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the frozen agent on a second dataset, `online_retail`, with configuration only, on about 15 sealed cases run once, and report the scores and every forced code change.

**Architecture:** A one-off converter turns the UCI Excel file into the CSV the existing loader reads. Everything dataset-specific is new config beside Olist's (`semantic/`, `context/`, `dashboards/`, `corpus/`, `evals/datasets/`). The eval harness gains two splits: `shakeout` (open, crash-only) and `transfer` (sealed). Nothing under `agent/` changes unless the data cannot run without it.

**Tech Stack:** Python 3.12, uv, DuckDB 2.0 with its `excel` extension, Pydantic, pytest, ruff. No new Python dependency.

**Spec:** `docs/superpowers/specs/2026-12-02-transfer-set-design.md` (approved 2026-12-02, with the crash-only shake-out).

## Global Constraints

- **Frozen agent.** Nothing under `agent/`, `semantic/causes.yaml`, `semantic/models.yaml`, or any Olist config changes. If the new data cannot run without an agent change: the smallest change, test-first, an entry in `docs/FAILURES.md`, and Task 9's proof that every Olist score is unchanged.
- **Sealed folder.** Never read, list, grep or open anything under `evals/cases/transfer/`. Never read a transfer score before Task 8's commit of the unopened report.
- **Crash-only shake-out.** From the shake-out, read only: which templates drew a case, and each row's run and error counts. Never open its run files, traces or `scores.jsonl`.
- **Hygiene.** Raw schema, clean weekly totals and backtest reports may be read. Nothing is tuned after a transfer case or score is seen.
- **No hand-picked threshold.** Every `*_k` value is copied from the backtest report that chose it.
- **Simulated context says "SIMULATED"** in its file header and README; real public dates name their source.
- **Raw data is never committed.** `data/` is git-ignored; the xlsx and csv stay there.
- **Budget:** unit tests never call the real API. The one run: `--max-usd 1.5`. The shake-out run: `--max-usd 1`. `SHERLOG_ALLOW_API=1` on those two commands only.
- **Decision first:** D-076 (Task 1) before any code. Explain-back entries in `docs/GATES.md` per module; dated notes in `docs/BUILD_LOG.md`.
- **Commits** end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. No push; a merge needs the owner's go-ahead.
- **Environment (Git Bash):** `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data"`.
- **Exact values from the spec:** dataset name `online_retail`; table `invoice_lines`; 541,909 rows; 25,900 invoices; 3,836 cancellation invoices; `data_start: 2011-01-03`; `data_end: 2011-11-28`; transfer seed 20261202; shake-out seed 20261203; euro rate 1.15; mix-shift tolerance 0.5, then 1.0, then 2.0.

## Review Focus

Inputs the spec implies and no acceptance test names. Each has a test in the task that owns it.

1. **A description with a comma, a quote or a line break** must survive Excel -> CSV -> table with the row count intact (Task 1).
2. **An Excel day number just before midnight** must not round into the next day (Task 1).
3. **A cancellation invoice whose goods value is zero** must still get a basket-value band, not a missing segment (Task 2).
4. **A segment with no invoices in a week** (guests, or the rest of the world, in a thin week) must give the ratio metric "no value", not a division error (Task 3).
5. **A second generation of a sealed split, or a sealed split with no plan,** must be refused before any file is written (Task 5).

---

### Task 1: The decision, the converter, and the load

**Files:**
- Modify: `docs/DECISIONS.md` (append D-076), `LICENSE-DATA.md`
- Create: `scripts/online_retail_to_csv.py`
- Create: `semantic/online_retail/dataset.yaml` (table only in this task)
- Test: `tests/test_online_retail_convert.py`

**Interfaces:**
- Produces: `convert(xlsx: Path, csv: Path, expected_rows: int | None = 541909) -> int` in `scripts/online_retail_to_csv.py` (returns the row count; raises `ValueError` on a count mismatch). CSV columns, in order: `line_id, InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country`.
- Produces: table `invoice_lines` in the `online_retail` database.

- [ ] **Step 1: Append D-076 to `docs/DECISIONS.md`.** What: the transfer set as the spec describes it. Why, alternatives (A and C), what it costs, revisit-if. Record the owner's three rulings (approach B; download and convert; schema and clean totals; the shake-out) and the builder's calls from the spec's section 8. Commit.

- [ ] **Step 2: Write the failing tests** in `tests/test_online_retail_convert.py`. Each builds a tiny `.xlsx` in `tmp_path` with DuckDB's `excel` extension (`COPY (...) TO 'x.xlsx' WITH (FORMAT xlsx, HEADER true)`), then converts it. Skip the module if the extension cannot load.

```python
def test_rows_survive_commas_quotes_and_line_breaks(tmp_path):
    # Description values: 'PLAIN', 'A, B', 'SAY "HI"', 'TWO\nLINES'
    assert convert(xlsx, csv, expected_rows=4) == 4
    assert read_back(csv, "Description") == ["PLAIN", "A, B", 'SAY "HI"', "TWO\nLINES"]

def test_line_id_is_the_row_position(tmp_path):
    assert read_back(csv, "line_id") == [1, 2, 3, 4]

def test_a_day_number_just_before_midnight_stays_on_its_day(tmp_path):
    # 40513.999988 is 2010-12-01 23:59:59; 40513.351388888892 is 2010-12-01 08:26:00
    assert read_back(csv, "InvoiceDate") == [datetime(2010, 12, 1, 23, 59, 59), datetime(2010, 12, 1, 8, 26)]

def test_a_cancellation_number_and_a_missing_customer_are_kept(tmp_path):
    # InvoiceNo 'C536379' with Quantity -1; CustomerID empty
    assert read_back(csv, "InvoiceNo")[0] == "C536379" and read_back(csv, "Quantity")[0] == -1
    assert read_back(csv, "CustomerID")[1] is None

def test_a_wrong_row_count_is_refused(tmp_path):
    with pytest.raises(ValueError, match="expected 541909"):
        convert(xlsx, csv)
```

- [ ] **Step 3: Run them.** `uv run pytest tests/test_online_retail_convert.py -q`. Expected: FAIL, `convert` cannot be imported.

- [ ] **Step 4: Implement `convert`** and a `__main__` that takes the two paths (default: `data/raw/online_retail/Online Retail.xlsx` -> `online_retail.csv` beside it). Read with `read_xlsx(..., header = true, all_varchar = true)`. `InvoiceDate` = `TIMESTAMP '1899-12-30'` plus the day number rounded to whole seconds. `Quantity` as INTEGER, `UnitPrice` as DOUBLE, `CustomerID` as the text before any decimal point. `line_id` from the file's row order.

- [ ] **Step 5: Run the tests.** Expected: PASS (5).

- [ ] **Step 6: Convert the real file and write the table config.** Run the script; expected output names 541909 rows. `dataset.yaml`: `dataset: online_retail`, `data_start: 2011-01-03`, `data_end: 2011-11-28`, table `invoice_lines` with `file: online_retail.csv`, `expected_rows: 541909`, `primary_key: [line_id]`, and types for `InvoiceNo`, `StockCode`, `CustomerID` (VARCHAR), `InvoiceDate` (TIMESTAMP), `UnitPrice` (DOUBLE). A header comment says where the dates come from, as Olist's does.

- [ ] **Step 7: Load.** `uv run python -m agent.cli load --dataset online_retail`. Expected: 541909 rows in `invoice_lines`, exit 0.

- [ ] **Step 8: `LICENSE-DATA.md`** gains the download URL (UCI dataset 352), the convert command and the load command. Commit.

### Task 2: The two views and the four dimensions

**Files:**
- Modify: `semantic/online_retail/dataset.yaml` (views, pipeline, aliases)
- Test: `tests/test_online_retail.py` (module-level `skipif` when `base_db("online_retail")` is absent, like `tests/test_olist.py`)

**Interfaces:**
- Consumes: table `invoice_lines` (Task 1).
- Produces: view `invoice_facts`, one row per invoice: `invoice`, `invoiced_on` (DATE), `kind` (`sale`, `cancellation`, `other`), `is_cancellation` (0/1), `market`, `customer_type`, `basket_value`, `basket_size`, `goods_value`.
- Produces: view `line_facts`, one row per sale line: `line_id`, `invoice`, `invoiced_on`, `line_value`, and the same four dimensions.
- Produces: pipeline `load_invoice_lines` (table `invoice_lines`, `load_date` = the invoice date, `numeric_columns: [UnitPrice]`, `time_column: InvoiceDate`).
- Segment values: `market` in {`United Kingdom`, `Europe`, `Rest of world`}; `customer_type` in {`registered`, `guest`}; `basket_value` in {`0-100`, `100-250`, `250-500`, `500+`}; `basket_size` in {`1-5`, `6-20`, `21-50`, `51+`}.

- [ ] **Step 1: Write the failing tests.**

```python
def test_invoice_facts_is_one_row_per_invoice(ctx):
    assert count(ctx, "invoice_facts") == 25900 == distinct(ctx, "invoice_lines", "InvoiceNo")

def test_cancellations_are_the_c_invoices(ctx):
    assert scalar(ctx, "SELECT SUM(is_cancellation) FROM invoice_facts") == 3836
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE kind = 'other' AND invoice LIKE 'A%'") == 3

def test_a_sale_line_has_a_digit_invoice_a_positive_quantity_and_price(ctx):
    raw = scalar(ctx, """SELECT COUNT(*) FROM invoice_lines WHERE regexp_matches("InvoiceNo", '^[0-9]+$')
                         AND "Quantity" > 0 AND "UnitPrice" > 0""")
    assert count(ctx, "line_facts") == raw

def test_every_invoice_has_all_four_dimensions(ctx):
    for d, allowed in SEGMENTS.items():  # the four sets above
        assert set(column(ctx, f"SELECT DISTINCT {d} FROM invoice_facts")) == allowed

def test_a_cancellation_with_no_goods_value_still_has_a_band(ctx):
    assert scalar(ctx, "SELECT COUNT(*) FROM invoice_facts WHERE basket_value IS NULL OR basket_size IS NULL") == 0

def test_the_uk_is_about_nine_invoices_in_ten(ctx):
    share = scalar(ctx, "SELECT AVG(CASE WHEN market = 'United Kingdom' THEN 1.0 ELSE 0 END) FROM invoice_facts WHERE kind = 'sale'")
    assert 0.89 < share < 0.92  # measured 0.903 on 2026-12-02

def test_line_facts_carries_its_invoices_dimensions(ctx):
    assert scalar(ctx, """SELECT COUNT(*) FROM line_facts l JOIN invoice_facts f USING (invoice)
                          WHERE l.market <> f.market OR l.basket_size <> f.basket_size""") == 0

def test_the_declared_primary_key_is_unique(ctx):
    assert distinct(ctx, "invoice_lines", "line_id") == 541909

def test_every_usable_week_has_sale_invoices(ctx):
    # every Monday from 2011-01-03 to 2011-11-28 has at least 150 sale invoices
```

- [ ] **Step 2: Run them.** Expected: FAIL, the views do not exist.
- [ ] **Step 3: Write the views, pipeline and aliases.** A sale invoice has at least one sale line. `basket_value` bands the absolute value of the invoice's goods lines (every line whose stock code contains a digit), `basket_size` bands its number of lines. The "Europe" country list sits in a comment and a CASE in the view; `EIRE`, `Channel Islands` and `European Community` are Europe; `Unspecified` is rest of world. Aliases only for what a person writes: `United Kingdom: [UK, Britain]`.
- [ ] **Step 4: Reload and run.** `agent.cli load`, then the tests. Expected: PASS (9).
- [ ] **Step 5: Commit.**

### Task 3: Metrics, dashboards, and the hygiene test

**Files:**
- Create: `semantic/online_retail/metrics.yaml`, `dashboards/online_retail/{invoices,revenue,cancellation_rate}.sql`, `dashboards/online_retail/README.md`
- Modify: `tests/test_reconcile.py`, `tests/test_hygiene.py`, `tests/test_online_retail.py`

**Interfaces:**
- Produces: metrics `invoices` (count, `invoice_facts`, `filter: kind = 'sale'`), `revenue` (sum of `line_value`, `line_facts`), `cancellation_rate` (ratio, `invoice_facts`, `numerator: SUM(is_cancellation)`, `denominator: COUNT(*)`, `filter: kind <> 'other'`, `change_as: points`). All: `version: 1`, `valid_from: 2011-01-03`, `date_column: invoiced_on`, the four dimensions, `depends_on: [invoice_lines]`. The four `*_k` keys are present and `null` until Task 6.

- [ ] **Step 1: Write the failing tests.**

```python
# tests/test_reconcile.py, beside the Olist one
@pytest.mark.skipif(not base_db("online_retail").exists(), reason="Online Retail database not loaded")
def test_online_retail_dashboards_match_official_everywhere(tmp_path): ...  # same body, other dataset

# tests/test_hygiene.py: test_no_dataset_names_in_code bans both datasets' names, tables and files
#   banned gains {"online_retail", "invoice_lines", "online_retail.csv"}

# tests/test_online_retail.py
def test_segments_add_up_to_the_total(ctx):      # invoices and revenue, each dimension, every usable week
def test_ratio_denominators_add_up(ctx):          # cancellation_rate, each dimension
def test_a_segment_with_no_invoices_has_no_rate(ctx):
    # weekly_segments for cancellation_rate by market: a week where a segment has no rows
    # gives that segment no WeekValue (or value None), and no exception
```

- [ ] **Step 2: Run them.** Expected: FAIL (no metrics, no dashboards).
- [ ] **Step 3: Write `metrics.yaml` and the three dashboard queries** from the raw table, the way an analyst would, with `{start}` and `{end}`, each headed `-- SIMULATED dashboard query`. The README says everything in the folder is simulated.
- [ ] **Step 4: Run them, then the whole suite.** Expected: PASS; suite green.
- [ ] **Step 5: Commit.**

### Task 4: Simulated context, phrase bank, change log, corpus

**Files:**
- Create: `context/online_retail/{owners.yaml,events.yaml,README.md}`, `evals/datasets/online_retail_phrases.yaml`, `corpus/online_retail/*.md`
- Generate: `context/online_retail/changelog.jsonl`
- Modify: `tests/test_corpus.py`, `tests/test_traces.py`

**Interfaces:**
- Consumes: the dimensions and segment values of Task 2.
- Produces: `owners.yaml` with a team for each of: the 3 metrics, table `invoice_lines`, pipeline `load_invoice_lines`, the 4 dimensions, the dashboards.
- Produces: `events.yaml` ids `easter_2011` (2011-04-22 to 04-25), `royal_wedding_2011` (04-29), `early_may_bank_holiday_2011` (05-02), `spring_bank_holiday_2011` (05-30), `summer_bank_holiday_2011` (08-29); each with `source: public UK calendar`.
- Produces: a phrase bank with `words` for the four dimensions and at least one paraphrase for each of: `United Kingdom`, `Europe`, `registered`, `guest`, and two basket bands.

- [ ] **Step 1: Parametrize the dataset-wide tests over both datasets** (they fail for `online_retail` until its files exist):
  - `tests/test_corpus.py`: `test_every_doc_has_valid_front_matter`, `test_simulated_flag_matches_kind`, `test_one_note_per_table_and_view`, `test_one_doc_per_calendar_event_with_its_dates`. `test_incident_count` stays Olist's; add `test_online_retail_has_three_incidents`.
  - `tests/test_traces.py`: `test_b1plus_cannot_read_a_paraphrase` and `test_b1plus_reads_the_names_form` for the new bank.
  - New, in `tests/test_online_retail.py`: `test_every_metric_table_pipeline_and_dimension_has_an_owner`.
- [ ] **Step 2: Run them.** Expected: FAIL for `online_retail`; Olist still passes.
- [ ] **Step 3: Write the files.** Corpus: one `table_note` for `invoice_lines`, `invoice_facts` and `line_facts` (what a row is, the date column, the gaps: no Saturdays, the Christmas closure, cancellations as separate invoices); one `event` note per calendar entry; three `incident` notes, each saying in its first line that it is simulated. Then `uv run python -m evals.cli changelog --dataset online_retail --seed 20261202`.
- [ ] **Step 4: Run them, then the whole suite.** Expected: PASS.
- [ ] **Step 5: Commit.**

### Task 5: Eval config, the two new splits, the crash-only summary, the seal

**Files:**
- Modify: `evals/recipes.py`, `evals/generate.py`, `evals/cli.py`, `evals/runner.py`, `.claude/settings.json`, `evals/datasets/online_retail.yaml`
- Test: `tests/test_generate.py`, `tests/test_eval_runner.py`

**Interfaces:**
- `evals/recipes.py`: `Case.split: Literal["dev", "heldout", "shakeout", "transfer"]`; `EvalConfig` gains `shakeout_seed`, `shakeout_plan`, `transfer_seed`, `transfer_plan` (same types as the held-out pair).
- `evals/generate.py`: `SEALED = ("heldout", "transfer")`; `split_cases(split: str, ws: Workspace, avoid: set[tuple], templates=TEMPLATES) -> list[Case]` reads `<split>_seed` and `<split>_plan` and raises `GenerationError` naming the missing keys. `heldout_cases` is removed; its callers and tests use `split_cases("heldout", ...)`.
- `evals/cli.py`: `generate --split {dev,heldout,shakeout,transfer}`. A sealed split refuses if its folder holds a case and prints only the count; `shakeout` prints one line per case like `dev`. `eval --split` takes the same four, plus `--crash-only`.
- `evals/runner.py`: `crash_summary(result: EvalResult) -> str`: a table `| row | runs | errors |`, then each distinct error message once. With `--crash-only` the eval command prints this and nothing else, writes no report, and exits 1 if any error.
- `.claude/settings.json`: `permissions.deny` gains `"Read(./evals/cases/transfer/**)"`.
- `evals/datasets/online_retail.yaml` (created here): `dataset`, `context_seed: 20261202`, excluded weeks, facts, periods, targets, seeds and plans, exactly as the spec's 6.5 and 6.7 say. The shake-out plan is one case per template in the transfer plan (10 templates).

- [ ] **Step 1: Write the failing tests.**

```python
# tests/test_generate.py
def test_a_split_reads_its_own_seed_and_plan(toy_config, toy_db, tmp_path):
    ws = split_ws(toy_config, toy_db, tmp_path, "transfer", seed=5, count=2)   # sets transfer_seed/plan
    cases = split_cases("transfer", ws, set(), {"stub": stub(0)})
    assert [c.id for c in cases] == ["transfer-001", "transfer-002"]
    assert all(c.split == "transfer" and c.seed.startswith("5:transfer:") for c in cases)

def test_a_split_with_no_seed_or_plan_is_refused(toy_config, toy_db, tmp_path):
    with pytest.raises(GenerationError, match="shakeout_seed"):
        split_cases("shakeout", workspace(toy_config, toy_db, tmp_path), set(), {"stub": stub(0)})

@pytest.mark.parametrize("split", ["heldout", "transfer"])
def test_a_sealed_split_is_generated_only_once(split, capsys, monkeypatch, tmp_path):
    # a .yaml already in tmp/evals/cases/<split>/ -> exit 2, "already" on stderr, nothing written

def test_the_shakeout_split_is_not_sealed(...):   # a second generate over an existing shakeout folder is allowed

# tests/test_eval_runner.py
def test_crash_summary_shows_counts_and_errors_and_no_score():
    scores = [kind_score("c1", "agent", B, B), kind_score("c2", "agent", B, None, error="KeyError: 'x'")]
    text = crash_summary(EvalResult(scores=scores, stopped=None, rows=["agent"], runs=1, spent=0))
    assert "| agent | 2 | 1 |" in text and "KeyError: 'x'" in text
    assert "0.50" not in text and "cause" not in text
```

- [ ] **Step 2: Run them.** Expected: FAIL (`split_cases`, `crash_summary` missing).
- [ ] **Step 3: Implement** the interfaces above. Existing held-out tests keep passing after the rename.
- [ ] **Step 4: Run them, then the whole suite and the smoke gate.** `CI=1 uv run pytest tests/test_smoke_gate.py -q`. Expected: PASS.
- [ ] **Step 5: Add the deny rule and check it on a canary** (`evals/cases/transfer/_canary.txt`): Read and Grep must both be refused. Remove the canary with `rm`.
- [ ] **Step 6: Write the rest of `evals/datasets/online_retail.yaml`.** Then `uv run python -c "from evals.recipes import load_eval_config; ..."` prints: transfer plan total 15, shake-out plan total 10, every template name in `TEMPLATES`.
- [ ] **Step 7: Commit.**

### Task 6: Calibration

**Files:**
- Create: `evals/results/{backtest,contribution_backtest,share_backtest,claim_backtest,lead_backtest}_online_retail.md` (written by the commands)
- Modify: `semantic/online_retail/metrics.yaml`

- [ ] **Step 1: Build the clean context.** `uv run python -m evals.cli context --dataset online_retail`. Expected: exit 0.
- [ ] **Step 2: Run the five backtests,** in this order: plain, `--contribution`, `--share`, `--claim`, `--lead`. After each of the last four, copy the chosen value for each metric into `metrics.yaml` exactly as printed (a number, or `null` for "off"), with a comment naming the report file, before running the next (the later tests read the earlier thresholds, as on Olist).
- [ ] **Step 3: If a backtest command fails on this data,** stop and treat it as a forced change: `evals/` fixes are allowed and logged in `BUILD_LOG.md`; an `agent/` fix follows the Global Constraints.
- [ ] **Step 4: Run the whole suite.** Expected: PASS.
- [ ] **Step 5: Commit** the reports and the thresholds. Note in `BUILD_LOG.md` which tests the rule switched off.

### Task 7: The shake-out

**Files:**
- Create: `evals/cases/shakeout/*.yaml` (generated; committed)
- Modify: whatever a crash forces; `docs/FAILURES.md` for each

- [ ] **Step 1: Generate.** `uv run python -m evals.cli generate --dataset online_retail --split shakeout`. Expected: 10 lines, one per template. A template that cannot draw: apply the spec's rules (mix shift: tolerance 0.5 -> 1.0 -> 2.0, then drop both mix-shift templates; any other: drop it from both plans), log it, regenerate.
- [ ] **Step 2: Run the rule rows, crash-only.** `uv run python -m evals.cli eval --dataset online_retail --split shakeout --rows b1plus,b1plus_lead,adtributor --runs 1 --max-usd 0 --crash-only`. Expected: 0 errors in every row.
- [ ] **Step 3: Run the model rows, crash-only.** `SHERLOG_ALLOW_API=1 ... --rows b0,agent,cascade --runs 1 --max-usd 1 --workers 5 --crash-only`. Expected: 0 errors.
- [ ] **Step 4: For each error:** reproduce it in a unit test on toy or shake-out data, fix it (an `agent/` fix is a forced change: `FAILURES.md` entry with what broke, how it was found, the fix), rerun steps 2-3 until both show 0 errors.
- [ ] **Step 5: Commit.** `BUILD_LOG.md` records the counts, the drops and the forced changes. No score is recorded because none was read.

### Task 8: The sealed set and the one run

**Files:**
- Create: `evals/cases/transfer/*.yaml` (never opened), `evals/results/transfer_online_retail.md`

- [ ] **Step 1: Generate.** `uv run python -m evals.cli generate --dataset online_retail --split transfer`. Expected: one line, "N transfer cases written", N = 15 minus any drops. Commit the cases without listing the folder (`git add evals/cases` and print only a count).
- [ ] **Step 2: The one run.** `SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset online_retail --split transfer --rows b0,b1plus,b1plus_lead,adtributor,agent,cascade --runs 3 --max-usd 1.5 --workers 10 --out evals/results/transfer_online_retail.md > "$LOCALAPPDATA/sherlog/transfer_eval.log" 2>&1` in the background. Do not read the log or the report.
- [ ] **Step 3: When it exits 0, commit the report unopened** (`git add` the file; the commit message says "unopened"). If it crashed or was interrupted, fix as in Task 7 and run it again; that is allowed only because no score was read.
- [ ] **Step 4: Open the report.**

### Task 9: Proof that Olist is unchanged, the report, the logs

**Files:**
- Modify: `docs/EVAL_REPORT.md`, `docs/FAILURES.md`, `docs/BUILD_LOG.md`, `docs/GATES.md`, `docs/DECISIONS.md` (D-076's outcome), `README.md` (the "second dataset is planned" line)

- [ ] **Step 1: If anything under `agent/` changed,** re-run Olist held-out and dev over the saved replies (`--max-usd 0.5` each; expected $0.00) and compare every main-table score, per-case row and paired difference with `heldout_olist_columns.md` and `week4_push_final.md`. Expected: identical. If nothing under `agent/` changed, `git diff --stat freeze-week4 -- agent` is empty: say so.
- [ ] **Step 2: Write the transfer section of `docs/EVAL_REPORT.md`** with everything the spec's section 9 lists: the main table, paired differences, error kinds and triage, by family, the Olist held-out side-by-side, the forced-changes list, the chosen thresholds and switched-off tests, dropped templates, the note that `line_id` was added and that the cause list was written for Olist, and the plain statement that about 15 cases support no significance claim.
- [ ] **Step 3: Logs.** `FAILURES.md` for every forced change and real failure; `GATES.md` entries for the converter, the config and the new splits; `BUILD_LOG.md`; D-076's outcome.
- [ ] **Step 4: Whole suite, smoke gate, ruff.** Expected: all pass.
- [ ] **Step 5: Commit.** Then the whole-branch review, and the owner decides about merging.
