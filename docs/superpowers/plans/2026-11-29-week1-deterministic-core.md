# Sherlog Week 1: Deterministic Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the no-model pipeline (baseline B1) that takes an alert, decides whether the number moved, checks the data, finds where it moved, names the cause type and the owner, and is scored on 15 seeded planted cases.

**Architecture:** Each stage is a plain function `stage(inv: Investigation, ctx: RunContext) -> Investigation`. A short runner chains them. Everything dataset-specific (tables, joins, date columns, metrics, pipelines) lives in YAML under `semantic/<dataset>/`; unit tests run the same code on a toy dataset with a different schema, which proves that from day 1. Cases are seeded recipes that rebuild a copy of the base database on demand.

**Tech Stack:** Python 3.12, uv, DuckDB (read-only for stages), Pydantic, PyYAML, pytest, ruff. Standard-library `argparse`, `random`, `math`, `hashlib`. No pandas, no numpy, no LLM, no network.

**Spec:** `docs/DESIGN.md` (sections 5 and 6), with `docs/GAMEPLAN.md` section 12 for scope and `CLAUDE.md` for working rules. Read all three before Task 1.

## Global Constraints

- **Week 1 only.** No LangGraph, sqlglot, OpenAI, retrieval, dashboards, reconcile, adjudicator or held-out cases. Do not generate anything into `evals/cases/heldout/`.
- **Approved dependencies, and no others:** `duckdb`, `pydantic`, `pyyaml` (runtime); `pytest`, `ruff` (dev). Anything else: stop and ask the owner.
- **No dataset names in code.** No Olist table, column or file name may appear in any `.py` file under `agent/` or `evals/`. They live in YAML only. Task 3 adds a test that enforces this.
- **Label isolation.** Nothing under `agent/` imports `evals`. Stages receive the alert, a read-only connection and the context folder, never a case file. Task 10 adds a test that enforces this.
- **Stages only read.** Every stage uses `ctx.con`, opened with `duckdb.connect(path, read_only=True)`. Only `agent/load.py` and `evals/build.py` open a writable connection.
- **Every reported number carries its evidence:** the SQL text (dates inlined as ISO literals so it can be re-run as is) and, where Python does arithmetic on the result, the dotted name of the pure function.
- **Decision first.** Each task that creates a module starts by adding the named entry to `docs/DECISIONS.md` (Decision, Why, Alternatives, Revisit if).
- **Test first.** Write the failing test, watch it fail, then implement. Unit tests use the toy dataset from Task 1 and never need Olist files.
- **Explain-back gates.** Nine gates are marked **GATE**. At each one, stop, walk the owner through the named files in plain English, and do not start the next task until he says he has it.
- **Simulated context says so.** `owners.yaml`, the change log and the pipeline log carry a "simulated" marker in the file and in the printed report.
- **Raw data is never committed.** Olist files sit in `data/raw/olist/` (ignored). The owner places them by hand.
- **Windows and PowerShell.** Every shell in this plan first runs `. .\scripts\dev-env.ps1`, which sets `UV_PROJECT_ENVIRONMENT` and `SHERLOG_DATA_DIR` for that session only. Close every DuckDB connection (use `with`); Windows locks open files.
- **Thresholds.** The band constants and the validation thresholds may change only from the clean-data backtest (Task 11). Other B1 constants may be tuned on development cases, but only after the first score is recorded (Task 15), and every change goes in `docs/FAILURES.md` with before and after numbers.
- **Commits** go on branch `week-1-core`, one per task, each message ending with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
- **Log as you go.** A dated line in `docs/BUILD_LOG.md` per working session.

## Review Focus

Inputs the spec implies but does not spell out. Each has a test in the task that owns the code.

1. **An alert date that is not a Monday** (the gameplan's own "May 20, 2018" is a Sunday). Expected: rejected with a message naming the Monday of that week; never silently shifted. → Task 4.
2. **An unknown metric, or a week outside the data.** Expected: a one-line error listing the valid metrics or the data range, and exit code 2; no stack trace and no verdict. → Task 9.
3. **A segment missing from the baseline or from the alert week, or a NULL dimension value.** Expected: no division by zero; NULL shows as `(missing)`; shares still add up. → Tasks 7 and 12.
4. **A raw file missing, renamed or short.** Expected: the loader names the file and the expected row count, and leaves any existing database untouched. → Task 2.
5. **No variation at all** (history with zero spread, or an alert week equal to its baseline). Expected: a defined verdict and an empty ranking, not a crash. → Tasks 4 and 7.

## Pace and cuts (from DESIGN 6.5)

| Day | Tasks | Ends with |
|---|---|---|
| 1 (Nov 30) | 1–3 | Olist loaded; Gate 1 |
| 2 | 4–7 | Gates 2–5 |
| 3 | 8–10 | **Day-3 target:** one planted case end to end |
| 4 | 11–13 | Backtest recorded; all templates |
| 5 | 14–16 | 15 cases; B1 scoreboard; Gates 8–9 |

Protected, in order: the day-3 run, the three data-bug cases, the band backtest, the B1 scoreboard. Cut first if the week runs over: the two-dimension template (its two cases become single-segment drops), then validation inside the backtest, then the fourth metric. Minimum for "done": B1 scored on ten cases including the three data bugs, and the backtest recorded.

## File map

```
pyproject.toml, scripts/dev-env.ps1
semantic/olist/dataset.yaml      tables, raw files, views, pipelines, data range
semantic/olist/metrics.yaml      the four metrics
context/olist/owners.yaml        SIMULATED ownership map
context/olist/changelog.jsonl    SIMULATED, 80 seeded background entries
agent/paths.py     where files live          agent/config.py    YAML -> Pydantic
agent/load.py      raw CSV -> DuckDB         agent/context.py   RunContext
agent/record.py    the investigation record  agent/metrics.py   metric SQL
agent/stats.py     pure band maths           agent/baseline.py  stage: did it move
agent/changes.py   stage: change log         agent/validate.py  stage: data checks
agent/adtributor.py pure ranking maths       agent/attribute.py stage: where
agent/classify.py  stage: cause type         agent/route.py     stage: owner
agent/runner.py    chains the stages         agent/report.py    print and save
agent/cli.py       load, run
evals/datasets/olist.yaml        exclusions, periods, template targets, events
evals/recipes.py   Case, Labels, EvalConfig  evals/simulate.py  simulated context
evals/templates/   one file per template     evals/build.py     recipe -> database
evals/generate.py  seeds -> case files       evals/backtest.py, evals/events.py
evals/score.py     scorers and scoreboard    evals/cli.py
evals/cases/dev/*.yaml           the 15 cases
evals/results/                   backtest, events, B1 scoreboard
tests/toy.py, tests/fixtures/toy/  the toy dataset
```

One deviation from gameplan section 14: config sits in a folder per dataset (`semantic/olist/`, `context/olist/`) so the second dataset is a sibling folder in week 4.

---

### Task 1: Scaffold, dev environment and the toy dataset

**Files:**
- Create: `pyproject.toml`, `scripts/dev-env.ps1`, `agent/__init__.py`, `agent/paths.py`, `evals/__init__.py`, `tests/__init__.py`, `tests/toy.py`, `tests/fixtures/toy/dataset.yaml`, `tests/fixtures/toy/metrics.yaml`, `tests/test_paths.py`
- Modify: `.env.example`, `.gitignore`, `docs/DECISIONS.md`

**Interfaces:**
- Produces: `agent.paths.repo_root() -> Path`; `data_dir() -> Path` (reads `SHERLOG_DATA_DIR`, falls back to `<repo>/data`); `base_db(dataset: str) -> Path` (= `data_dir()/dataset/base.duckdb`); `dataset_dir(dataset) -> Path` (= `<repo>/semantic/<dataset>`); `context_src_dir(dataset) -> Path` (= `<repo>/context/<dataset>`).
- Produces: `tests.toy.write_toy_raw(raw_dir: Path, weeks: int = 30) -> None`, `tests.toy.TOY_START = date(2024, 1, 1)` (a Monday), `tests.toy.TOY_DIR` (the fixture folder).

**The toy dataset (fixed here; later tests depend on it).** One CSV, `sales.csv`, columns `sale_id, sold_at, region, channel, amount, late`. For day index `i` from 0 over `weeks × 7` days starting `TOY_START`, rows per (region, channel): north/web 6, north/app 4, south/web 4, south/app 2, east/web 3, east/app 1; plus one extra north/web row when `i % 3 == 0`. `sold_at` is noon that day. `amount` is `10.0`. `late` is true for every 5th north row and every 20th south or east row, counted by a running counter per region across the whole file. `sale_id` runs from 1. The toy config (written in Task 2's format) names table `sales` with primary key `sale_id`, view `sale_facts`, pipeline `load_sales`, and metrics `sales` (count), `takings` (sum of amount) and `late_share` (ratio, in points), each cut by `region` and `channel`.

- [ ] **Step 1:** Create branch `week-1-core`. Add **D-015** to `docs/DECISIONS.md`: no build backend, modules run with `python -m`; tests run on a toy dataset with a different schema so they need no Olist files and prove the code is config-driven; the virtual environment and DuckDB files live outside OneDrive through two session-only environment variables.
- [ ] **Step 2:** Write `scripts/dev-env.ps1`: sets `$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\sherlog\venv"` and `$env:SHERLOG_DATA_DIR = "$env:LOCALAPPDATA\sherlog\data"`, and creates both folders. Session-only on purpose: `UV_PROJECT_ENVIRONMENT` set for the whole user account would hijack every other uv project.
- [ ] **Step 3:** Write `pyproject.toml`: name `sherlog`, `requires-python = ">=3.12"`, dependencies `duckdb`, `pydantic`, `pyyaml`; dependency group `dev` with `pytest`, `ruff`; `[tool.pytest.ini_options]` with `pythonpath = ["."]`, `testpaths = ["tests"]`, marker `olist: needs the real Olist database`; ruff line length 100. Run `uv python pin 3.12; uv sync`.
- [ ] **Step 4:** Write the failing tests in `tests/test_paths.py`:

```python
def test_data_dir_reads_env(monkeypatch, tmp_path):
    monkeypatch.setenv("SHERLOG_DATA_DIR", str(tmp_path))
    assert paths.data_dir() == tmp_path
    assert paths.base_db("toy") == tmp_path / "toy" / "base.duckdb"

def test_data_dir_falls_back_to_repo(monkeypatch):
    monkeypatch.delenv("SHERLOG_DATA_DIR", raising=False)
    assert paths.data_dir() == paths.repo_root() / "data"

def test_toy_raw_is_deterministic(tmp_path):
    toy.write_toy_raw(tmp_path / "a"); toy.write_toy_raw(tmp_path / "b")
    assert (tmp_path / "a" / "sales.csv").read_bytes() == (tmp_path / "b" / "sales.csv").read_bytes()
    rows = (tmp_path / "a" / "sales.csv").read_text().splitlines()
    assert len(rows) - 1 == 30 * 7 * 20 + 70   # 20 a day, plus one on each of the 70 days where i % 3 == 0
```

- [ ] **Step 5:** Run `. .\scripts\dev-env.ps1; uv run pytest tests/test_paths.py -v`. Expected: FAIL, modules missing.
- [ ] **Step 6:** Implement `agent/paths.py` and `tests/toy.py`. Leave the two toy YAML files as stubs until Task 2 fixes the schema.
- [ ] **Step 7:** Run the same command. Expected: 3 passed. Run `uv run ruff check .`. Expected: no errors.
- [ ] **Step 8:** Add both variables to `.env.example` with a one-line comment each; add `data/` and `runs/` to `.gitignore`. Commit: `chore: scaffold project, dev environment and toy dataset`.

---

### Task 2: Dataset config and the loader

**Files:**
- Create: `agent/config.py`, `agent/load.py`, `semantic/olist/dataset.yaml`, `tests/test_config.py`, `tests/test_load.py`, `tests/conftest.py`
- Modify: `tests/fixtures/toy/dataset.yaml`, `LICENSE-DATA.md`, `docs/DECISIONS.md`

**Interfaces:**
- Produces (`agent/config.py`, all Pydantic):

```python
class TableConfig(BaseModel):
    file: str; expected_rows: int | None = None
    primary_key: list[str] | None = None; types: dict[str, str] = {}
class PipelineConfig(BaseModel):
    table: str
    rows_sql: str            # SELECT returning the table's rows plus a load_date DATE column
    numeric_columns: list[str] = []
class MetricConfig(BaseModel):
    name: str; version: int; valid_from: date
    kind: Literal["count", "sum", "ratio"]
    source: str              # a view name
    date_column: str         # a DATE column of that view
    numerator: str           # an aggregate expression, e.g. "COUNT(*)"
    denominator: str | None = None
    filter: str | None = None
    change_as: Literal["relative", "points"] = "relative"
    dimensions: list[str]; depends_on: list[str]     # table names
class DatasetConfig(BaseModel):
    dataset: str; data_start: date; data_end: date   # first and last full Monday-start weeks
    tables: dict[str, TableConfig]; views: dict[str, str]
    pipelines: dict[str, PipelineConfig]; metrics: dict[str, MetricConfig]
def load_config(dataset_dir: Path) -> DatasetConfig   # merges dataset.yaml and metrics.yaml
```

- Produces (`agent/load.py`): `load_dataset(config: DatasetConfig, raw_dir: Path, db_path: Path) -> LoadReport` where `LoadReport(rows: dict[str, int], fingerprint: str)`; raises `LoadError` (a `ValueError`) with a one-line message.
- Produces (`tests/conftest.py`): fixtures `toy_config -> DatasetConfig` and `toy_db(tmp_path) -> Path` (writes the toy raw file and loads it).

**Rules the validators enforce:** a ratio has a denominator; `change_as: points` only on a ratio; `dimensions` non-empty; every `depends_on` and every `pipeline.table` names a configured table; `metric.source` names a configured view; `data_start` and `data_end` are Mondays.

**Loader behaviour:** check every configured file exists before touching anything; build into `db_path` with a `.tmp` suffix, then replace the real file only on success; create each table with `CREATE TABLE t AS SELECT * FROM read_csv(?, header = true, types = {...})`; verify `expected_rows` and that each declared `primary_key` is unique; create each configured view; write table `_meta(key, value)` holding `fingerprint` (SHA-256 over the raw files' bytes, in table-name order).

- [ ] **Step 1:** Add **D-016**: a dataset is described by `dataset.yaml` (tables, views, pipelines, data range) and `metrics.yaml`; a metric is a numerator and optional denominator aggregate over a configured view. Alternative: per-metric hand-written SQL files (repeats the joins; segments would not be guaranteed to add up).
- [ ] **Step 2:** Write failing tests.

`tests/test_config.py`: `test_toy_config_loads` (three metrics, `late_share.change_as == "points"`); `test_ratio_needs_denominator`, `test_points_only_for_ratio`, `test_depends_on_must_be_a_table`, `test_data_start_must_be_monday` (each builds a dict, breaks one thing, expects `pydantic.ValidationError`).

`tests/test_load.py`:

```python
def test_loads_toy(toy_config, tmp_path):
    toy.write_toy_raw(tmp_path / "raw")
    report = load_dataset(toy_config, tmp_path / "raw", tmp_path / "t.duckdb")
    assert report.rows == {"sales": 4270}
    with duckdb.connect(str(tmp_path / "t.duckdb"), read_only=True) as con:
        assert con.execute("SELECT COUNT(*) FROM sale_facts").fetchone()[0] == 4270

def test_missing_file_names_it_and_keeps_old_db(toy_config, tmp_path):   # Review Focus 4
    db = tmp_path / "t.duckdb"; db.write_bytes(b"old")
    with pytest.raises(LoadError, match="sales.csv"):
        load_dataset(toy_config, tmp_path / "empty", db)
    assert db.read_bytes() == b"old"

def test_short_file_reports_expected_rows(toy_config, tmp_path):          # Review Focus 4
    toy.write_toy_raw(tmp_path / "raw", weeks=2)
    cfg = toy_config.model_copy(deep=True); cfg.tables["sales"].expected_rows = 4270
    with pytest.raises(LoadError, match="expected 4270"):
        load_dataset(cfg, tmp_path / "raw", tmp_path / "t.duckdb")

def test_duplicate_primary_key_is_rejected(toy_config, tmp_path): ...     # append a repeated sale_id row; match="primary key"
def test_fingerprint_changes_with_data(toy_config, tmp_path): ...
```

- [ ] **Step 3:** Run `uv run pytest tests/test_config.py tests/test_load.py -v`. Expected: FAIL.
- [ ] **Step 4:** Implement `agent/config.py`, then the toy `dataset.yaml`, then `agent/load.py` and `tests/conftest.py`. Run again. Expected: all pass.
- [ ] **Step 5:** Write `semantic/olist/dataset.yaml`. Tables and files: `orders` ← `olist_orders_dataset.csv`, `order_items` ← `olist_order_items_dataset.csv`, `order_payments` ← `olist_order_payments_dataset.csv`, `order_reviews` ← `olist_order_reviews_dataset.csv`, `customers` ← `olist_customers_dataset.csv`, `products` ← `olist_products_dataset.csv`, `sellers` ← `olist_sellers_dataset.csv`, `category_names` ← `product_category_name_translation.csv`. Skip the geolocation file (1M rows, unused). Pipelines `load_orders`, `load_order_items`, `load_order_payments`; the last two take `load_date` from the order's purchase date by a join; `load_order_items` lists `price` and `freight_value` as numeric columns. Leave `expected_rows`, `data_start`, `data_end` and `views` for Task 3, when the data has been looked at.
- [ ] **Step 6:** Correct `LICENSE-DATA.md`: the owner places the raw files in `data/raw/olist/`; `python -m agent.cli load` checks and loads them. Commit: `feat: dataset config and loader`.

---

### Task 3: Metric queries, the Olist metrics, and the first real load

**Files:**
- Create: `agent/metrics.py`, `agent/record.py`, `agent/context.py`, `agent/cli.py`, `semantic/olist/metrics.yaml`, `tests/test_metrics.py`, `tests/test_hygiene.py`, `tests/test_olist.py`
- Modify: `semantic/olist/dataset.yaml`, `tests/fixtures/toy/metrics.yaml`, `tests/conftest.py`

**Interfaces:**
- Produces (`agent/record.py`): `Evidence(label: str, queries: list[str], function: str | None = None, result: Any = None)`. The rest of the record arrives in Task 4.
- Produces (`agent/context.py`): `RunContext(con, config: DatasetConfig, context_dir: Path)` (frozen dataclass); `open_context(db_path: Path, config: DatasetConfig, context_dir: Path)` is a context manager yielding a `RunContext` whose `con` is read-only.
- Produces (`agent/metrics.py`):

```python
MISSING = "(missing)"
class WeekValue(BaseModel): num: float; den: float | None; value: float | None
def week_of(d: date) -> date                       # the Monday on or before d
def weekly_series(con, m: MetricConfig, first_week: date, last_week: date
                  ) -> tuple[dict[date, WeekValue], Evidence]
def segment_totals(con, m: MetricConfig, dimension: str, start: date, end: date
                   ) -> tuple[dict[str, tuple[float, float | None]], Evidence]   # segment -> (num, den)
```

`weekly_series` returns an entry for every Monday from `first_week` to `last_week`: a week with no rows is `num 0, value 0` for a count or sum, and `value None` for a ratio. `end` in `segment_totals` is exclusive. A NULL dimension value is returned under `MISSING`.
- Produces (`agent/cli.py`): `main(argv: list[str] | None = None) -> int` with subcommand `load --dataset NAME [--raw DIR]` (default raw dir `<repo>/data/raw/<dataset>`); prints the row count per table and the fingerprint; exit 2 with the `LoadError` message on failure.
- Produces (`tests/conftest.py`): fixture `toy_ctx(toy_db, toy_config, tmp_path) -> RunContext`.

- [ ] **Step 1:** Write failing tests in `tests/test_metrics.py`:

```python
def test_week_of(): assert week_of(date(2018, 5, 20)) == date(2018, 5, 14)   # a Sunday belongs to the week before
def test_weekly_counts(toy_ctx):
    s, ev = weekly_series(toy_ctx.con, toy_ctx.config.metrics["sales"], TOY_START, TOY_START + timedelta(weeks=2))
    assert [s[w].value for w in sorted(s)] == [143, 142, 142]   # days 0,3,6 / 9,12 / 15,18 carry the extra row
    assert "2024-01-01" in ev.queries[0]                         # dates are inlined so the query re-runs as is
def test_empty_week_is_zero_for_counts_none_for_ratios(toy_ctx): ...          # a week past the data
def test_segments_add_up_to_the_total(toy_ctx):                               # DESIGN 6.1 rule
    for name in ("sales", "takings"):
        m = toy_ctx.config.metrics[name]
        for dim in m.dimensions:
            seg, _ = segment_totals(toy_ctx.con, m, dim, TOY_START, TOY_START + timedelta(days=7))
            total, _ = weekly_series(toy_ctx.con, m, TOY_START, TOY_START)
            assert sum(n for n, _ in seg.values()) == pytest.approx(total[TOY_START].num)
def test_null_dimension_is_reported_as_missing(tmp_path, toy_config): ...     # Review Focus 3: blank region in one row
def test_context_is_read_only(toy_ctx):
    with pytest.raises(duckdb.Error): toy_ctx.con.execute("CREATE TABLE x (i INTEGER)")
```

`tests/test_hygiene.py`:

```python
def test_no_dataset_names_in_code():
    cfg = yaml.safe_load((repo_root() / "semantic/olist/dataset.yaml").read_text())
    banned = {"olist"} | set(cfg["tables"]) | {t["file"] for t in cfg["tables"].values()}
    for py in [*Path("agent").rglob("*.py"), *Path("evals").rglob("*.py")]:
        words = set(re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", py.read_text()))
        assert not (banned & words), f"{py} names {banned & words}"
```

- [ ] **Step 2:** Run `uv run pytest tests/test_metrics.py tests/test_hygiene.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `agent/record.py` (Evidence only), `agent/context.py`, `agent/metrics.py`, `agent/cli.py`, and finish the toy `metrics.yaml`. Build SQL with `date_trunc('week', col)`; the `test_weekly_counts` test pins that this is Monday-start. Run again. Expected: all pass.
- [ ] **Step 4 (needs the owner):** Ask the owner to unzip the Kaggle download into `data/raw/olist/`. Run `uv run python -m agent.cli load --dataset olist`. Record the printed row counts as `expected_rows` in `dataset.yaml`. For reference, the counts I recall from the dataset page are orders 99,441; order_items 112,650; order_payments 103,886; order_reviews 99,224; customers 99,441; products 32,951; sellers 3,095; category names 71. If a loaded count differs, show the owner both numbers before recording anything. If a declared primary key is not unique in the real data, remove that key from the config and note it in `BUILD_LOG.md` (the reviews table is the likely one).
- [ ] **Step 5:** Look at weekly order counts and the cardinality of each candidate dimension (ad hoc read-only queries). Then write into `dataset.yaml`: `data_start` and `data_end` (first and last weeks that are full and not part of the stray 2016 rows or the fading tail), and two views. `order_facts`: one row per order with purchase date, delivery date, estimated date, status, late flag, delivery days and the order-level dimensions; an order's category and seller come from its first item, its payment type from its first payment. `item_facts`: one row per item with price, freight and the item-level dimensions. Choose six to eight dimensions from DESIGN 6.1's candidates; no dimension may be a roll-up of another.
- [ ] **Step 6:** Write `semantic/olist/metrics.yaml` with the four metrics exactly as DESIGN 6.1's table defines them: `orders` (count, purchase date, excludes cancelled and unavailable), `revenue` (sum of price plus freight, purchase date), `late_rate` (ratio, delivery date, `change_as: points`), `avg_delivery_days` (ratio, delivery date). **Call to raise at the gate:** the design gives no status filter for revenue; use the same exclusion as orders and say so in the file.
- [ ] **Step 7:** Write `tests/test_olist.py`, every test marked `@pytest.mark.olist` and skipped when `base_db("olist")` does not exist: `test_order_facts_is_one_row_per_order`, `test_segments_add_up` (all count and sum metrics, all dimensions, one mid-2018 week), `test_declared_primary_keys_are_unique`. Reload, then run `uv run pytest -v`. Expected: all pass, none skipped on this machine.
- [ ] **Step 8:** Commit: `feat: metric queries and Olist metric definitions`.

**GATE 1 (config loading).** Walk the owner through `dataset.yaml`, `metrics.yaml`, `agent/config.py`, `agent/load.py` and `agent/metrics.py`. He should be able to say how a new metric is added without touching code, and why segments must add up.

---

### Task 4: The investigation record, the band, and the baseline stage

**Files:**
- Create: `agent/stats.py`, `agent/baseline.py`, `tests/test_stats.py`, `tests/test_baseline.py`, `tests/test_record.py`
- Modify: `agent/record.py`

**Interfaces:**
- Produces (`agent/record.py`), all Pydantic:

```python
CauseType = Literal["pipeline_data_bug", "dashboard_logic_bug", "definition_change",
                    "internal_business_change", "external_event", "no_real_change"]
class Alert(BaseModel): metric: str; week_start: date       # validator: must be a Monday
class BaselineResult(BaseModel):
    status: Literal["moved", "no_real_change", "too_little_history"]
    value: float | None; baseline: float | None; change: float | None
    change_as: Literal["relative", "points"]
    centre: float | None; spread: float | None; low: float | None; high: float | None
    distance: float | None; n_history: int; evidence: list[Evidence]
class ChangeHit(BaseModel): id: str; date: date; kind: str; object: str; summary: str; team: str
class CheckResult(BaseModel):
    check: Literal["pipeline_log", "completeness", "duplicates", "units"]
    passed: bool; table: str; pipeline: str | None; dates: list[date]; detail: str; evidence: Evidence
class RankedItem(BaseModel):
    dimension: str; segment: str; explained_share: float; surprise: float
    mechanism: Literal["within", "mix"] | None = None
class Attribution(BaseModel):
    ranked: list[RankedItem]; mechanism: Literal["within", "mix"] | None
    direction_agrees: bool; note: str | None; evidence: list[Evidence]
class Classification(BaseModel): cause_type: CauseType | None; object: str | None; rule: str
class Routing(BaseModel): owners: list[str]; reason: str
class Investigation(BaseModel):
    dataset: str; alert: Alert
    baseline: BaselineResult | None = None; changes: list[ChangeHit] = []
    checks: list[CheckResult] = []; attribution: Attribution | None = None
    classification: Classification | None = None; routing: Routing | None = None
```

- Produces (`agent/stats.py`), pure functions and the band constants:

```python
BASELINE_WEEKS = 4; HISTORY_MAX = 20; HISTORY_MIN = 12; BAND_K = 3.0; MAD_SCALE = 1.4826
class Band(BaseModel): centre: float; spread: float; low: float; high: float
def median(xs: Sequence[float]) -> float
def change(value: float, baseline: float, change_as: str) -> float   # relative: value/baseline - 1; points: value - baseline
def robust_band(changes: Sequence[float], k: float = BAND_K) -> Band
```

- Produces (`agent/baseline.py`):

```python
def judge_week(series: dict[date, float | None], week: date, change_as: str, data_start: date) -> BaselineResult
def baseline_stage(inv: Investigation, ctx: RunContext) -> Investigation
```

**The rule (DESIGN 5.3).** `baseline(w)` is the median of the values of the four weeks before `w`. `change(w)` compares `w` with `baseline(w)`. A week is *usable* when it is on or after `data_start`, its four prior weeks are too, its value is not `None`, and its baseline is not `None` and not zero (zero only matters for `relative`). History for `w` is the usable weeks among the 20 before it. Fewer than `HISTORY_MIN` usable, or `w` itself unusable → `too_little_history`. Otherwise `centre` is the median of the history changes, `spread = MAD_SCALE × median(|change − centre|)`, the band is `centre ± BAND_K × spread`, `status` is `moved` when the change is outside it, and `distance = |change − centre| / spread`. When `spread == 0`: `distance` is `None` and `status` is `moved` only if `change != centre`. `baseline_stage` fetches one series from 24 weeks before the alert week and attaches Evidence with the series query and `function="agent.stats.robust_band"`.

- [ ] **Step 1:** Write failing tests.

```python
# tests/test_record.py
def test_alert_rejects_a_sunday():                                    # Review Focus 1
    with pytest.raises(ValidationError, match="2018-05-14"):          # the message names that week's Monday
        Alert(metric="orders", week_start=date(2018, 5, 20))

# tests/test_stats.py
def test_change(): assert change(80, 100, "relative") == pytest.approx(-0.2); assert change(0.19, 0.056, "points") == pytest.approx(0.134)
def test_robust_band():
    b = robust_band([0.0, 0.1, -0.1, 0.2, -0.2])
    assert (b.centre, b.spread) == (0.0, pytest.approx(0.14826))
    assert (b.low, b.high) == (pytest.approx(-0.44478), pytest.approx(0.44478))
def test_one_wild_week_does_not_stretch_the_band():
    assert robust_band([0.0, 0.1, -0.1, 0.2, -0.2] * 3 + [5.0]).high < 0.6

# tests/test_baseline.py  (series built by hand: week k -> value)
def _series(values, start=date(2024, 1, 1)): return {start + timedelta(weeks=i): v for i, v in enumerate(values)}
WOBBLE = [100, 104, 98, 101, 97, 103, 99, 102, 100, 96, 105, 100, 98, 102, 101, 99, 103, 97, 100, 104]
def test_clean_week_is_no_real_change():
    r = judge_week(_series(WOBBLE + [101]), date(2024, 1, 1) + timedelta(weeks=20), "relative", date(2024, 1, 1))
    assert r.status == "no_real_change" and r.n_history == 16
def test_big_drop_is_moved():
    r = judge_week(_series(WOBBLE + [60]), date(2024, 1, 1) + timedelta(weeks=20), "relative", date(2024, 1, 1))
    assert r.status == "moved" and r.change == pytest.approx(60 / 101.5 - 1) and r.distance > 3   # weeks 16-19 are 103, 97, 100, 104
def test_too_little_history():
    r = judge_week(_series(WOBBLE[:15] + [60]), date(2024, 1, 1) + timedelta(weeks=15), "relative", date(2024, 1, 1))
    assert r.status == "too_little_history" and r.low is None
def test_zero_spread_is_defined():                                    # Review Focus 5
    r = judge_week(_series([100] * 21), date(2024, 1, 1) + timedelta(weeks=20), "relative", date(2024, 1, 1))
    assert r.status == "no_real_change" and r.distance is None
def test_ratio_week_with_no_data_is_too_little_history(): ...         # value None in the alert week
def test_stage_fills_the_record(toy_ctx):
    inv = baseline_stage(Investigation(dataset="toy", alert=Alert(metric="sales", week_start=TOY_START + timedelta(weeks=25))), toy_ctx)
    assert inv.baseline.status == "no_real_change" and inv.baseline.evidence[0].function == "agent.stats.robust_band"
```

- [ ] **Step 2:** Run `uv run pytest tests/test_record.py tests/test_stats.py tests/test_baseline.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Run again. Expected: all pass. (`n_history == 16` because weeks 0–3 have no baseline of their own.)
- [ ] **Step 4:** Commit: `feat: investigation record, noise band and baseline stage`.

**GATE 2 (baseline and band).** Walk through `agent/stats.py` and `agent/baseline.py` with the `WOBBLE` example on paper: baseline, change, centre, spread, band, verdict.

---

### Task 5: Simulated company context and the changes stage

**Files:**
- Create: `evals/simulate.py`, `agent/changes.py`, `context/olist/owners.yaml`, `context/olist/changelog.jsonl`, `context/olist/README.md`, `tests/fixtures/toy/context/owners.yaml`, `evals/cli.py`, `tests/test_simulate.py`, `tests/test_changes.py`
- Modify: `tests/conftest.py`, `docs/DECISIONS.md`

**Interfaces:**
- `owners.yaml` shape (first line a comment saying it is simulated): `teams: [...]`, and maps `metrics`, `tables`, `pipelines`, `dimensions`, each name → team. Pipelines must be spread over at least three teams so data-bug routing is not trivial.
- Change-log line: `{"id": "CHG-0001", "date": "2018-03-02", "kind": "pipeline_deploy" | "schema_change" | "definition_change" | "dashboard_edit", "object": "pipeline:load_orders" | "table:orders" | "metric:orders" | "dashboard:<name>", "summary": "...", "team": "...", "simulated": true}`.
- Pipeline-log line: `{"pipeline": ..., "table": ..., "run_date": ..., "status": "success" | "failed", "rows_loaded": int, "started_at": ..., "finished_at": ..., "simulated": true}`.
- Produces (`evals/simulate.py`):

```python
def background_changelog(config: DatasetConfig, owners: dict, seed: int, n: int = 80) -> list[dict]
def pipeline_log(con, config: DatasetConfig, seed: int) -> list[dict]   # one row per pipeline per calendar day, data_start..data_end+6, zero-row days included
def build_context(con, config, src_dir: Path, out_dir: Path, seed: int,
                  extra_changes: Sequence[dict] = (), pipeline_edits: Sequence[dict] = ()) -> None
```

`build_context` copies `owners.yaml`, writes `changelog.jsonl` (the committed background entries plus `extra_changes`, sorted by date) and `pipeline_runs.jsonl` (generated from `con`, then each edit `{"pipeline", "run_date", "set": {...}}` applied).
- Produces (`agent/changes.py`): `CHANGE_WINDOW_DAYS_BEFORE = 14`; `load_changelog(context_dir: Path) -> list[ChangeHit]`; `changes_stage(inv, ctx) -> Investigation`. A hit is an entry dated from 14 days before `week_start` to `week_start + 6` whose object is `metric:<the metric>`, `table:<t>` for a `t` in the metric's `depends_on`, or `pipeline:<p>` for a pipeline whose table is in `depends_on`. Hits are sorted newest first.
- Produces (`evals/cli.py`): `main(argv=None) -> int` with subcommand `context --dataset NAME`, which builds the base context into `data_dir()/<dataset>/base/context/`; and `changelog --dataset NAME --seed N`, which regenerates the committed background file.
- Modifies `toy_ctx` so its `context_dir` is a folder built by `build_context`.

- [ ] **Step 1:** Add **D-017**: the simulated context. Background change-log entries are seeded and committed; the pipeline log is generated from whichever database is being run (DESIGN 6.2), so a planted business change cannot be told from a data bug by comparing log and table.
- [ ] **Step 2:** Write failing tests. `tests/test_simulate.py`: `test_background_is_seeded` (same seed → identical list; 80 entries; every entry `simulated` and dated inside the data range; objects only name things in the config); `test_pipeline_log_matches_the_database` (for a toy day, `rows_loaded == 20` or `21`, status `success`); `test_pipeline_log_has_a_row_for_an_empty_day` (delete one day in a writable copy → that day's row exists with `rows_loaded == 0`); `test_pipeline_edit_is_applied`. `tests/test_changes.py`: `test_hit_inside_window`, `test_entry_15_days_before_is_ignored`, `test_entry_for_another_table_is_ignored`, `test_pipeline_entry_matches_through_its_table`, `test_no_changelog_file_means_no_hits`.
- [ ] **Step 3:** Run `uv run pytest tests/test_simulate.py tests/test_changes.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Write `context/olist/owners.yaml` (six or so teams) and `context/olist/README.md` (three lines: all of this is simulated, why, and how it is generated). Generate and commit the background log: `uv run python -m evals.cli changelog --dataset olist --seed 20261130`. Then `uv run python -m evals.cli context --dataset olist`.
- [ ] **Step 5:** Commit: `feat: simulated company context and changes stage`.

**GATE 3 (changes).** Walk through `owners.yaml`, a few change-log lines, `evals/simulate.py` and `agent/changes.py`. Key point: why 80 unrelated entries make "something changed nearby" worthless as proof.

---

### Task 6: The validation stage

**Files:**
- Create: `agent/validate.py`, `tests/test_validate.py`
- Modify: `tests/toy.py`, `tests/conftest.py`, `docs/DECISIONS.md`

**Interfaces:**
- Consumes: `PipelineConfig.rows_sql`, `TableConfig.primary_key`, `pipeline_runs.jsonl` in `ctx.context_dir`.
- Produces (`tests/toy.py`): `WEEK25 = date(2024, 6, 24)`, `WED = date(2024, 6, 26)`, and `DROP_NORTH_70 = "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"`.
- Produces (`tests/conftest.py`): fixture `broken`, a factory `broken(sql: str, params: Sequence = (), pipeline_edits: Sequence[dict] = ()) -> RunContext`. It copies the toy database, runs `sql` on a writable connection, closes it, rebuilds the context with `build_context`, and returns a read-only `RunContext`. Later tasks reuse it.
- Produces: `validate_stage(inv, ctx) -> Investigation`, appending `CheckResult`s in this fixed order: `pipeline_log`, `completeness`, `duplicates`, `units`; within a check, pipelines in config order. Only pipelines and tables the metric depends on are checked. Constants: `COMPLETENESS_MIN_RATIO = 0.2`, `COMPLETENESS_MIN_EXPECTED = 20`, `UNITS_RATIO = 10.0`, `VALIDATE_LOOKBACK_WEEKS = 4`.

**The four checks (DESIGN 6.3).**
1. `pipeline_log`: fails when a run in the alert week has a status other than `success`, or a day has no row.
2. `completeness`: for each day of the alert week, expected = median row count of the same weekday in the previous four weeks. Fails when expected ≥ 20 and the day's count is below 0.2 × expected. It is for whole-day gaps, not segment-sized dips.
3. `duplicates`: fails when any declared primary key value appears more than once; `dates` are the load dates of the duplicated rows.
4. `units`: for each numeric column, the median in the alert week against the median over the previous four weeks. Fails when the ratio is ≥ 10 or ≤ 0.1.

- [ ] **Step 1:** Add **D-018**: the four checks and their starting thresholds; thresholds may move only from the Task 11 backtest.
- [ ] **Step 2:** Write failing tests. Each bug test gets its database from `broken`, then runs the stage for `WEEK25`. `run(ctx)` and `failed(ctx)` are small helpers local to the test file (run the baseline and validate stages; return the failed checks).

```python
def test_clean_week_passes_everything(toy_ctx): assert all(c.passed for c in run(toy_ctx).checks)
def test_missing_day_fails_completeness(broken):     # delete all sales on the Wednesday
    c = failed(broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [WED]))
    assert {x.check for x in c} == {"completeness"} and c[0].table == "sales" and c[0].dates == [WED]
def test_failed_run_fails_pipeline_log(broken): ...  # pipeline_edits sets status "failed" on WED
def test_duplicate_load_fails_duplicates(broken): ...# INSERT INTO sales SELECT * FROM sales WHERE day = WED
def test_times_100_fails_units(broken): ...          # UPDATE sales SET amount = amount * 100 from WED on
def test_half_of_one_region_gone_passes_completeness(broken): ...   # a business-sized dip is not a data bug
def test_every_check_has_runnable_evidence(toy_ctx):
    for c in run(toy_ctx).checks:
        for q in c.evidence.queries: toy_ctx.con.execute(q).fetchall()
```

- [ ] **Step 3:** Run `uv run pytest tests/test_validate.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Commit: `feat: validation stage with four data checks`.

**GATE 4 (validate).** Walk through each check with its toy example, and why the completeness threshold is set so a business dip passes.

---

### Task 7: Attribution for counts and sums

**Files:**
- Create: `agent/adtributor.py`, `agent/attribute.py`, `tests/test_adtributor.py`, `tests/test_attribute.py`
- Modify: `docs/DECISIONS.md`

**Interfaces:**
- Produces (`agent/adtributor.py`), pure:

```python
T_EEP = 0.10     # a segment must explain at least this share of the gap to be a candidate
T_EP = 0.67      # a dimension qualifies when its candidates together explain this much
def js_surprise(p: float, q: float) -> float
def explained_shares(segments: dict[str, tuple[float, float]]) -> dict[str, float]   # every segment, before thresholds
def rank_additive(dims: dict[str, dict[str, tuple[float, float]]]) -> list[RankedItem]
#                 dimension -> segment -> (forecast, actual)
```

- Produces (`agent/attribute.py`): `attribute_stage(inv, ctx) -> Investigation`. Runs only when `inv.baseline.status == "moved"`; otherwise leaves `attribution` as `None`. Ratio metrics are handled in Task 12; until then a ratio metric gets `Attribution(ranked=[], mechanism=None, direction_agrees=True, note="ratio attribution not built yet", evidence=[])`.

**The algorithm (Adtributor, for one dimension).** With forecast `F_i`, actual `A_i`, totals `F` and `A`:

```
p_i = F_i / F        q_i = A_i / A
surprise_i = 0.5 * ( p_i * ln(2 p_i / (p_i + q_i)) + q_i * ln(2 q_i / (p_i + q_i)) )    # a term with p or q = 0 counts as 0
explained_i = (A_i - F_i) / (A - F)

walk the segments in order of surprise, largest first:
    if explained_i > T_EEP: add it to the candidates and add explained_i to the running total
    stop once the running total >= T_EP
the dimension qualifies if the running total reached T_EP
dimension_surprise = sum of the candidates' surprise
```

Dimensions are ordered qualified first, then by `dimension_surprise`, largest first. The result is one flat list: each dimension's candidates, in order of `explained_share`, largest first. If `A == F`, return `[]`.

The stage's forecast for a segment is the **mean** of its values over the four baseline weeks, so segments add up (DESIGN 6.3). `direction_agrees` is whether `A − F` has the same sign as `inv.baseline.change`. Evidence: one entry per dimension holding the two `segment_totals` queries and `function="agent.adtributor.rank_additive"`.

- [ ] **Step 1:** Add **D-019**: Adtributor-style ranking with thresholds 0.10 and 0.67 (the paper's defaults as I recall them; confirm against the paper before writing the entry), mean-of-four-weeks forecast. Alternative: Shapley attribution, as one prior project used (harder to explain line by line).
- [ ] **Step 2:** Write failing tests.

```python
def test_js_surprise_zero_when_shares_equal(): assert js_surprise(0.3, 0.3) == 0
def test_js_surprise_handles_zero(): assert js_surprise(0.0, 0.2) > 0 and js_surprise(0.2, 0.0) > 0
def test_single_segment_drop_is_ranked_first():
    dims = {"region": {"north": (100, 40), "south": (60, 60), "east": (40, 40)},
            "channel": {"web": (130, 91), "app": (70, 49)}}             # the same -60, spread evenly over channel
    r = rank_additive(dims)
    assert (r[0].dimension, r[0].segment) == ("region", "north")
    assert r[0].explained_share == pytest.approx(1.0)
def test_shares_within_a_dimension_sum_to_one():
    assert sum(explained_shares({"north": (100, 40), "south": (60, 70), "east": (40, 30)}).values()) == pytest.approx(1.0)
def test_no_change_returns_empty(): assert rank_additive({"region": {"north": (10, 10)}}) == []     # Review Focus 5
def test_segment_new_in_alert_week(): rank_additive({"region": {"north": (100, 60), "new": (0, 5)}}) # Review Focus 3: no error
def test_segment_gone_in_alert_week(): rank_additive({"region": {"north": (100, 100), "old": (20, 0)}})
def test_stage_finds_the_toy_drop(broken):          # 70% of north rows gone in week 25
    inv = run_through_attribute(broken(toy.DROP_NORTH_70), metric="sales")
    assert (inv.attribution.ranked[0].dimension, inv.attribution.ranked[0].segment) == ("region", "north")
    assert inv.attribution.direction_agrees
def test_stage_skips_when_nothing_moved(toy_ctx): assert run_through_attribute(toy_ctx, "sales").attribution is None
```

- [ ] **Step 3:** Run `uv run pytest tests/test_adtributor.py tests/test_attribute.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Commit: `feat: Adtributor-style attribution for counts and sums`.

**GATE 5, first sitting (attribute).** Work `test_single_segment_drop_is_ranked_first` by hand with the owner: shares, surprise, explained share, why region beats channel.

---

### Task 8: Classify and route

**Files:**
- Create: `agent/classify.py`, `agent/route.py`, `tests/test_classify.py`, `tests/test_route.py`
- Modify: `docs/DECISIONS.md`

**Interfaces:**
- Produces: `classify_stage(inv, ctx) -> Investigation`; `load_owners(context_dir: Path) -> dict`; `route_stage(inv, ctx) -> Investigation`; `CLOSE_RATIO = 0.8`; `UNOWNED = "unowned"`.

**Classify rules, in order (DESIGN 6.3):**

| # | Condition | Result |
|---|---|---|
| 1 | any check failed | `pipeline_data_bug`, `object` = table of the first failed check, `rule="check_failed"` |
| 2 | baseline status `too_little_history` | `cause_type=None`, `rule="too_little_history"` |
| 3 | baseline status `no_real_change` | `no_real_change`, `rule="inside_band"` |
| 4 | baseline status `moved` | `internal_business_change`, `rule="outside_band"` |

A change-log hit never decides the cause type.

**Route rules:**
- `pipeline_data_bug`: if a change hit names a pipeline whose table is `classification.object`, the owner is that pipeline's; otherwise the table's.
- `internal_business_change`: the owner of the first ranked item's dimension. If the first item of the next-ranked *different* dimension has `surprise ≥ CLOSE_RATIO ×` the first's and a different owner, name both, first one first. With no ranked items, the metric's owner.
- `no_real_change`, or no cause type: `owners=[]`.
- A name missing from `owners.yaml` routes to `UNOWNED`, and `reason` says which name was missing.

- [ ] **Step 1:** Add **D-020**: rule-based classification and lookup routing for B1; B1 cannot separate internal changes from external events until the calendar exists (week 3), and has no definition or dashboard rules until week 2. Both limits go on the scoreboard.
- [ ] **Step 2:** Write failing tests, each on a hand-built `Investigation`: `test_failed_check_wins_even_inside_the_band`, `test_inside_band_and_clean_is_no_real_change`, `test_outside_band_is_business_change`, `test_too_little_history_has_no_cause_type`, `test_changelog_hit_alone_never_makes_a_data_bug`; `test_data_bug_goes_to_pipeline_owner_when_changelog_names_it`, `test_data_bug_goes_to_table_owner_otherwise`, `test_business_change_goes_to_dimension_owner`, `test_two_owners_named_when_close`, `test_one_owner_when_not_close`, `test_no_real_change_routes_to_nobody`, `test_missing_owner_is_unowned_and_says_which`.
- [ ] **Step 3:** Run `uv run pytest tests/test_classify.py tests/test_route.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Commit: `feat: rule-based classify and owner lookup`.

**GATE 6 (classify and route).** Walk through both rule tables and the "named two" rule.

---

### Task 9: Runner, report and the `run` command

**Files:**
- Create: `agent/runner.py`, `agent/report.py`, `tests/test_runner.py`, `tests/test_report.py`, `tests/test_cli.py`
- Modify: `agent/cli.py`, `docs/DECISIONS.md`

**Interfaces:**
- Produces: `agent.runner.STAGES = [baseline_stage, changes_stage, validate_stage, attribute_stage, classify_stage, route_stage]`; `run_b1(alert: Alert, ctx: RunContext) -> Investigation`.
- Produces: `agent.report.render_report(inv: Investigation) -> str`; `save_run(inv: Investigation, path: Path) -> None` (JSON, `model_dump_json(indent=2)`).
- Extends `agent.cli`: `run --dataset NAME --metric M --week YYYY-MM-DD [--db PATH] [--context DIR] [--out FILE]`. Defaults: the base database and base context. Prints the report; saves JSON to `--out` or `data_dir()/runs/<dataset>/<metric>_<week>.json`. Exit 0 on a completed run; exit 2 with a one-line message for a bad metric, a non-Monday week, a week outside `data_start..data_end`, or a missing database.

**The printed report must show, in this order:** metric and week; the verdict line (cause type, and "the number is wrong" or "the number is right and something changed" or "no real change" or "too little history to judge"); value, baseline, change and the normal band; each check with pass or fail; the first three ranked items with their explained share; change-log hits marked "possibly related, simulated log"; owner or owners with the reason; a closing line that the company context is simulated. Wording is the builder's. The function reads only the record.

- [ ] **Step 1:** Add **D-021**: the run record is the single source for the printed report and the saved JSON; the report formats values from the record and computes nothing.
- [ ] **Step 2:** Write failing tests.

```python
def test_clean_toy_week_end_to_end(toy_ctx):
    inv = run_b1(Alert(metric="sales", week_start=WEEK25), toy_ctx)
    assert inv.classification.cause_type == "no_real_change" and inv.routing.owners == []
def test_planted_toy_drop_end_to_end(broken):        # 70% of north deleted in week 25
    inv = run_b1(Alert(metric="sales", week_start=WEEK25), broken(toy.DROP_NORTH_70))
    assert inv.classification.cause_type == "internal_business_change"
    assert inv.routing.owners == [owners["dimensions"]["region"]]
def test_report_shows_only_recorded_numbers():        # hand-built record with odd values
    text = render_report(HAND_BUILT)                  # value 1012, baseline 1640, change -0.3829
    assert "1,012" in text and "1,640" in text and "-38.3%" in text and "simulated" in text.lower()
def test_points_metric_is_printed_in_points(): ...    # change_as="points", change 0.134 -> "+13.4 points"
def test_saved_run_round_trips(tmp_path): ...         # save_run then Investigation.model_validate_json equals the original
def test_cli_rejects_unknown_metric(capsys):          # Review Focus 2
    assert main(["run", "--dataset", "toy", "--metric", "nope", "--week", "2024-06-24", ...]) == 2
    assert "sales" in capsys.readouterr().err          # lists the valid metrics
def test_cli_rejects_week_outside_data(capsys): ...   # Review Focus 2: message gives the data range
def test_cli_rejects_non_monday(capsys): ...          # Review Focus 1: message names the Monday
```

- [ ] **Step 3:** Run `uv run pytest tests/test_runner.py tests/test_report.py tests/test_cli.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Prove it on real data: `uv run python -m agent.cli run --dataset olist --metric orders --week 2018-05-21`. Expected: a printed report for the strike week. Do not judge the verdict yet; note what it says in `BUILD_LOG.md`.
- [ ] **Step 5:** Commit: `feat: B1 runner, printed report and run command`.

**GATE 7 (runner and report).** Walk through `agent/runner.py` and one printed report line by line, tracing each number back to its evidence in the saved JSON.

---

### Task 10: Recipes, the case builder and the first template (day-3 target)

**Files:**
- Create: `evals/recipes.py`, `evals/build.py`, `evals/templates/__init__.py`, `evals/templates/segment_drop.py`, `evals/datasets/olist.yaml`, `tests/fixtures/toy/eval.yaml`, `tests/test_recipes.py`, `tests/test_build.py`, `tests/test_segment_drop.py`
- Modify: `evals/cli.py`, `tests/test_hygiene.py`, `docs/DECISIONS.md`

**Interfaces:**
- Produces (`evals/recipes.py`):

```python
class WherePair(BaseModel): dimension: str; segment: str
class Labels(BaseModel):
    cause_type: CauseType; owner: list[str]            # [] means nobody
    where: list[WherePair] = []; correlated: list[WherePair] = []
    where_table: str | None = None; where_check: str | None = None
    mechanism: Literal["within", "mix"] | None = None
    why: str                                            # an id from evals/causes.yaml, or "unknown"
class Case(BaseModel):
    id: str; dataset: str; split: Literal["dev", "heldout"]; template: str
    seed: str                # the case's own seed string; random.Random(seed) is repeatable
    redraws: int = 0; alert: Alert; params: dict; labels: Labels
class FactConfig(BaseModel): key: str; cascade: list[str]   # delete these tables' rows for the chosen keys, in order
class EvalConfig(BaseModel):
    dataset: str; context_seed: int
    exclude_weeks: list[ExcludedWindow]                 # from, to, reason
    periods: list[Period]                               # name, from, to   (for the backtest)
    facts: dict[str, FactConfig]                        # view name -> how to remove whole facts
    targets: dict[str, list[dict]]                      # template name -> dataset-specific targets
    events: list[dict] = []                             # Task 11 tightens this to list[EventCheck]
def load_case(path: Path) -> Case; def save_case(case: Case, path: Path) -> None
def load_eval_config(path: Path) -> EvalConfig
```

- Produces (`evals/templates/__init__.py`): `Applied(labels: Labels, extra_changes: list[dict] = [], pipeline_edits: list[dict] = [])`, `DrawEnv(config, eval_config, owners, base_con, rng)`, and `TEMPLATES: dict[str, Template]`, where a `Template` has `name`, `expect: Literal["moved", "no_real_change"]`, `draw(env: DrawEnv) -> tuple[Alert, dict]`, `apply(con, alert: Alert, params: dict, env: DrawEnv) -> Applied`, and `verify(case_con, base_con, alert, params, env) -> bool`.
- Produces (`evals/build.py`): `BuiltCase(db_path: Path, context_dir: Path)`; `build_case(case: Case, config, eval_config, base_db: Path, context_src: Path, out_root: Path) -> BuiltCase`; `recipe_hash(case: Case, base_fingerprint: str) -> str`. Build: copy the base file to `out_root/<hash>/case.duckdb`, open it writable, call the template's `apply` with a `DrawEnv` whose `rng` is `random.Random(f"{case.seed}:apply")`, call `build_context` with the returned changes and edits, write an empty `DONE` file last. An existing folder with `DONE` is reused. The labels returned by `apply` must equal `case.labels`, or the build raises.
- Extends `evals.cli`: `build --case PATH` and `run --case PATH` (build, then `run_b1`, print the report, save JSON to `data_dir()/runs/<dataset>/<case id>.json`).

**`segment_drop`.** Params: `dimension`, `segment`, `fraction`. `draw` picks a count or sum metric, a week, a dimension of that metric, a segment holding at least 5% of that week's total, and a fraction from 0.3 to 0.8 (two decimals). `apply` takes the fact keys of that segment in that week from the metric's source view, sorted; picks `round(fraction × n)` of them with `env.rng.sample`; deletes those keys from every table in the view's `cascade` list. Labels: `internal_business_change`; owner = the dimension's owner; `where=[(dimension, segment)]`; `why="unknown"`; `correlated` = for every other dimension of the metric, the segment holding the most removed facts, if it holds at least half of them. `verify`: the segment's value in the case is lower than in the base by the removed amount, and nothing changed outside the alert week.

- [ ] **Step 1:** Add **D-022**: the template contract (`draw`, `apply`, `verify`), the build cache keyed by recipe and base fingerprint, and labels written by the template from the same parameters it applies. Dataset-specific deletion rules live in `evals/datasets/<dataset>.yaml`.
- [ ] **Step 2:** Write failing tests: `test_case_round_trips_through_yaml`; `test_recipe_hash_changes_with_params_and_with_base`; `test_build_is_cached` (second call returns without touching the file; check mtime); `test_build_twice_gives_identical_data` (two fresh builds, same row ids removed); `test_build_fails_if_labels_do_not_match`; `test_segment_drop_removes_the_right_share` (toy, north, 0.5 → north's week-25 count is half, other weeks and regions unchanged); `test_segment_drop_labels` (owner from the toy owners file, `why == "unknown"`); `test_built_case_runs_through_b1` (toy case → `where` pair is ranked first). In `tests/test_hygiene.py` add:

```python
def test_agent_never_imports_evals():
    for py in Path("agent").rglob("*.py"):
        assert not re.search(r"^\s*(from|import)\s+evals\b", py.read_text(), re.M), py
```

- [ ] **Step 3:** Run `uv run pytest tests/test_recipes.py tests/test_build.py tests/test_segment_drop.py tests/test_hygiene.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Write `evals/datasets/olist.yaml`: `context_seed`, the `facts` deletion rules for both views, and `exclude_weeks` covering Black Friday week and the week after, March 2018, the strike weeks from 2018-05-21, and anything after `data_end`. Hand-write one case, `evals/cases/dev/dev-000.yaml`: `segment_drop` on `orders`, a mid-2018 week outside every excluded window, one large customer state, fraction 0.6, `seed: "manual:0"`. Take its labels from what `apply` returns (the build prints them on a mismatch). (It is replaced by generated cases in Task 14.)
- [ ] **Step 5: the day-3 target.** Run `uv run python -m evals.cli run --case evals/cases/dev/dev-000.yaml`. Expected: a printed report whose verdict is a business change, whose first ranked item is the planted state, and whose owner is that dimension's team. If it is not, that is the first real finding: record it in `BUILD_LOG.md` and debug with superpowers:systematic-debugging before going on.
- [ ] **Step 6:** Commit: `feat: seeded case recipes, builder and first template`. Add the day-3 result to `BUILD_LOG.md`.

---

### Task 11: Backtest and the real-event check

**Files:**
- Create: `evals/backtest.py`, `evals/events.py`, `evals/results/backtest_olist.md`, `evals/results/events_olist.md`, `tests/test_backtest.py`, `tests/test_events.py`
- Modify: `evals/cli.py`, `evals/datasets/olist.yaml`, `docs/DECISIONS.md`, `docs/BUILD_LOG.md`, possibly `agent/stats.py`, `agent/validate.py`, `docs/GAMEPLAN.md`, `docs/FAILURES.md`

**Interfaces:**
- Produces: `backtest(ctx: RunContext, eval_config: EvalConfig) -> BacktestResult` with `rows: list[BacktestRow]` (`metric, week, status, failed_checks, period, excluded_reason`) and `summary() -> str` (a Markdown table: per metric and period, judgeable weeks, flagged weeks, share flagged; excluded weeks listed below with their reason and verdict). A week is *flagged* when its status is `moved` or any check fails. Weeks in `exclude_weeks` are reported separately and left out of the rate.
- Produces: `EventCheck(name, alert: Alert, figures: list[Figure])`, `Figure(label, sql, quoted: float, unit)`; `check_events(ctx, eval_config) -> list[EventResult]` with, per event, the baseline status of its alert week and, per figure, `ours`, `quoted`, and `reproduced` (within 10% of quoted, relative).
- Extends `evals.cli`: `backtest --dataset NAME` and `events --dataset NAME`, each printing its table and writing the file under `evals/results/`.

- [ ] **Step 1:** Add **D-023**: how the false-alarm rate is measured, the 10% trigger for a trend adjustment, and the real-event rule (compute once with our definitions; no fitting; within 10% counts as reproduced; D-001 is revisited only if an event week is inside the band).
- [ ] **Step 2:** Write failing tests on the toy data: `test_clean_toy_has_no_flags`; `test_planted_week_is_flagged` (a writable copy with a drop); `test_excluded_week_is_listed_not_counted`; `test_summary_splits_by_period`; `test_figure_within_ten_percent_is_reproduced` and `test_figure_outside_is_not` (figure SQL `SELECT 105` against quoted 100 and 120).
- [ ] **Step 3:** Run `uv run pytest tests/test_backtest.py tests/test_events.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Add `periods` to `evals/datasets/olist.yaml` (growth: `data_start` to 2017-12-31; plateau: 2018-01-01 to `data_end`). Run `uv run python -m evals.cli backtest --dataset olist`. Record the table in `BUILD_LOG.md`.
- [ ] **Step 5: decide from the table, with the owner.** If more than about 10% of ordinary weeks are flagged for a metric: first check whether validation or the band is doing it. A validation threshold may be moved here, once, with the reason in D-018. If the band is the cause, add the trend adjustment, log it in `docs/FAILURES.md` with before and after rates, and re-run. After this step the band constants and validation thresholds are frozen.
- [ ] **Step 6:** Add the `events` to `evals/datasets/olist.yaml`, each figure as one SQL query against our views: Black Friday (orders on 2017-11-24, quoted 1,166; the next-best day that month, quoted 498); the strike (change in orders for the week of 2018-05-21 against the median of the four weeks before, for São Paulo state, quoted −38%, and for all other states, quoted −54%); March 2018 (late rate for deliveries in March 2018, quoted 19.0%; and the same by purchase date, as a note). Run `uv run python -m evals.cli events --dataset olist` **once**.
- [ ] **Step 7:** Record the results in `BUILD_LOG.md`. For any figure not reproduced, correct the number in `docs/GAMEPLAN.md` section 7 to ours and mark it "computed by Sherlog, Dec 2026". If any event's week is inside the band, stop and raise D-001 with the owner. Do not adjust a query to make a figure match.
- [ ] **Step 8:** Commit: `feat: clean-data backtest and real-event check`.

---

### Task 12: Attribution for ratios (mix against within)

**Files:**
- Modify: `agent/adtributor.py`, `agent/attribute.py`, `tests/toy.py`, `tests/test_adtributor.py`, `tests/test_attribute.py`

**Interfaces:**
- Produces: `RatioCell(num0: float, den0: float, num1: float, den1: float)` (0 = baseline weeks pooled, 1 = alert week); `rank_ratio(dims: dict[str, dict[str, RatioCell]]) -> tuple[list[RankedItem], Literal["within", "mix"] | None]`.

**The algorithm, for one dimension.** With `R0 = Σnum0 / Σden0` and `R1 = Σnum1 / Σden1`:

```
w0_i = den0_i / Σden0        w1_i = den1_i / Σden1
r0_i = num0_i / den0_i   (use R0 when den0_i == 0)
r1_i = num1_i / den1_i   (use r0_i when den1_i == 0)
within_i = w1_i * (r1_i - r0_i)
mix_i    = (w1_i - w0_i) * (r0_i - R0)
explained_i = (within_i + mix_i) / (R1 - R0)        # these sum to 1 over the dimension
surprise_i  = js_surprise(num0_i/Σnum0, num1_i/Σnum1) + js_surprise(w0_i, w1_i)
item mechanism = "mix" if |mix_i| > |within_i| else "within"
```

Candidates, qualification and ordering are exactly as in `rank_additive`. The returned mechanism is `"mix"` if `|Σ mix_i| > |Σ within_i|` in the first-ranked dimension, else `"within"`; `None` with an empty list when `R1 == R0`. The stage pools the four baseline weeks per segment for `num0` and `den0`.

- [ ] **Step 1:** Write failing tests.

```python
def test_parts_sum_to_the_change():
    cells = {"north": RatioCell(20, 100, 30, 100), "south": RatioCell(5, 100, 5, 50)}
    # check Σ(within_i + mix_i) == R1 - R0 by recomputing from the returned shares
def test_pure_within_shift():        # north's rate doubles, shares unchanged
    items, mech = rank_ratio({"region": {"north": RatioCell(20, 100, 40, 100), "south": RatioCell(5, 100, 5, 100)}})
    assert mech == "within" and items[0].segment == "north" and items[0].mechanism == "within"
def test_pure_mix_shift():           # every rate unchanged, the low-rate segment shrinks
    items, mech = rank_ratio({"region": {"north": RatioCell(20, 100, 20, 100), "south": RatioCell(5, 100, 1, 20)}})
    assert mech == "mix"
def test_segment_absent_from_baseline(): ...     # Review Focus 3: den0 == 0, no error, shares still sum to 1
def test_segment_absent_from_alert_week(): ...   # den1 == 0
def test_no_change_returns_none(): ...           # Review Focus 5
def test_stage_calls_mix_on_the_toy(broken):     # week 25: 70% of south and east rows gone, late and on-time alike
    inv = run_through_attribute(broken(toy.MIX_SHIFT_70), metric="late_share")   # add MIX_SHIFT_70 to tests/toy.py, same shape as DROP_NORTH_70
    assert inv.attribution.mechanism == "mix" and inv.attribution.ranked[0].dimension == "region"
```

- [ ] **Step 2:** Run `uv run pytest tests/test_adtributor.py tests/test_attribute.py -v`. Expected: the new tests FAIL. Implement, removing the Task 7 placeholder. Run again. Expected: all pass.
- [ ] **Step 3:** Commit: `feat: mix against within attribution for ratio metrics`.

**GATE 5, second sitting.** Work `test_pure_mix_shift` by hand: why the overall rate rises though no segment's rate changed.

---

### Task 13: The remaining templates

**Files:**
- Create: `evals/templates/two_dim_drop.py`, `mix_shift.py`, `missing_day.py`, `duplicate_load.py`, `unit_change.py`, `nothing_happened.py`, `evals/causes.yaml`, `tests/test_templates.py`
- Modify: `evals/templates/__init__.py`, `evals/datasets/olist.yaml`, `tests/fixtures/toy/eval.yaml`

**Interfaces:** each module registers a `Template` (Task 10's contract). `evals/causes.yaml` lists the allowed `why` ids: `unknown`, `none`, `missing_load`, `duplicate_load`, `unit_change`.

| Template | `expect` | What `apply` does | Labels |
|---|---|---|---|
| `two_dim_drop` | moved | `segment_drop`, on facts matching a segment in each of two dimensions of the same view | business change; `where` has both pairs; owner list is both dimensions' owners, without repeats; `why: unknown` |
| `mix_shift` | moved | Ratio metric. In one dimension, picks segments whose baseline rate differs from the overall rate by a chosen sign, and removes a fraction of their facts in the week, taking the same fraction within each value of the target's `stratify_by` column (for the late rate, the late flag) so each segment's own rate is unchanged | business change; `where` = those pairs; `mechanism: mix`; owner = the dimension's; `why: unknown` |
| `missing_day` | moved | Deletes one weekday's rows from the target pipeline's table only (no cascade). Pipeline edit: that day's run is `failed`, 0 rows. Change-log entry the day before: a deploy on that pipeline | data bug; `where_table`; `where_check: completeness`; owner = the pipeline's; `why: missing_load` |
| `duplicate_load` | moved | Re-inserts one weekday's rows into the target table. Pipeline edit: `rows_loaded` doubled. Change-log entry that day: a re-run of that pipeline | data bug; `where_check: duplicates`; `why: duplicate_load` |
| `unit_change` | moved | Multiplies the target columns by the target factor (100) for rows loaded from a chosen weekday of the alert week onward. Change-log entry that day: a deploy on that pipeline, "amounts now in centavos" | data bug; `where_check: units`; `why: unit_change` |
| `nothing_happened` | no_real_change | Nothing | `no_real_change`; `owner: []`; `why: none` |

Targets come from `eval_config.targets`: for the three data-bug templates, which metric, pipeline, columns and factor; for `mix_shift`, which metric, its `stratify_by` column and a `rate_tolerance_points`. `verify` for each: the planted change is measurable in the case database against the base (the day is empty; the day's key count doubled; the column median is 100 times larger; each segment's rate is within the tolerance of its base while the overall rate is not; nothing differs at all).

- [ ] **Step 1:** Write failing tests in `tests/test_templates.py`, one block per template on the toy data: `apply` then `verify` is true; labels are as in the table; `verify` is false on an unmodified copy (except `nothing_happened`, which is false on a modified one); and each built case, run through `run_b1`, gives the labelled cause type for the three data bugs and `nothing_happened`. For `mix_shift`: every toy region's late share in the case is within the toy tolerance of the base (the toy sets 4.0 points, because its weekly counts are tiny; Olist sets 0.5). For `two_dim_drop`: only north-and-web rows are removed.
- [ ] **Step 2:** Run `uv run pytest tests/test_templates.py -v`. Expected: FAIL. Implement one template at a time, re-running. Expected at the end: all pass.
- [ ] **Step 3:** Add the Olist `targets` to `evals/datasets/olist.yaml`: `missing_day` and `duplicate_load` on `orders` through `load_orders`; `unit_change` on `revenue` through `load_order_items`, columns `price` and `freight_value`, factor 100; `mix_shift` on `late_rate`, stratified by the late flag, tolerance 0.5 points.
- [ ] **Step 4:** Commit: `feat: six more case templates`.

---

### Task 14: The generator and the 15 development cases

**Files:**
- Create: `evals/generate.py`, `tests/test_generate.py`, `evals/cases/dev/dev-001.yaml` … `dev-015.yaml`
- Modify: `evals/cli.py`, `evals/datasets/olist.yaml`; delete `evals/cases/dev/dev-000.yaml`

**Interfaces:**
- Produces: `MAX_REDRAWS = 20`; `eligible_weeks(base_ctx, config, eval_config, metric: str) -> list[date]`; `generate_cases(split: str, seed: int, plan: list[tuple[str, int]], env) -> list[Case]`.
- Extends `evals.cli`: `generate --dataset NAME --split dev` (reads `dev_seed` and `dev_plan` from the eval config, writes the case files, prints one line per case: id, template, metric, week, redraws). `--split heldout` exits 2 with "held-out cases are generated at the week-4 freeze".

**Rules.**
- A week is eligible for a metric when it is within `data_start..data_end`, outside every excluded window, and on the base data its baseline status is `no_real_change` with every check passing. So the planted change is the only thing wrong with the week.
- Each case gets its own seed string, `f"{seed}:{split}:{index}:{redraw}"`, stored as `case.seed`. `draw` uses `random.Random(case.seed)`; `apply` uses the `:apply` variant from Task 10.
- Self-check after building: `template.verify(...)` is true, and the baseline status on the case database equals `template.expect`. On failure, discard the build and redraw with `redraw + 1`; record the final count in `case.redraws`; after 20 redraws raise, naming the template.
- Ids are `dev-001` upward in plan order.
- `dev_plan` in the eval config: `segment_drop` 5, `two_dim_drop` 2, `mix_shift` 3, `missing_day` 1, `duplicate_load` 1, `unit_change` 1, `nothing_happened` 2.

- [ ] **Step 1:** Write failing tests on the toy data: `test_same_seed_same_cases`; `test_different_seed_different_cases`; `test_excluded_weeks_are_never_drawn` (exclude all but two weeks; every case lands on those two); `test_weeks_without_history_are_never_drawn`; `test_failed_self_check_redraws_and_records_it` (a stub template whose `verify` fails twice → `redraws == 2`); `test_gives_up_after_max_redraws`; `test_heldout_is_refused` (the command returns 2).
- [ ] **Step 2:** Run `uv run pytest tests/test_generate.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 3:** Set `dev_seed: 20261130` and `dev_plan` in `evals/datasets/olist.yaml`. Delete `dev-000.yaml`. Run `uv run python -m evals.cli generate --dataset olist --split dev`. Expected: 15 lines, 15 files. Read through the printed lines with the owner: a spread of metrics, weeks and segments; if every case landed on one metric or one dimension, widen `draw` and regenerate before anything is scored.
- [ ] **Step 4:** Commit: `feat: seeded case generator and the first 15 development cases`.

**GATE 8 (case generator and templates).** Walk through one case file end to end: seed → drawn parameters → what `apply` deletes → labels → self-check → the cached database. Then the eligibility rule, and why held-out generation is refused for now.

---

### Task 15: The scorer and the B1 scoreboard

**Files:**
- Create: `evals/score.py`, `tests/test_score.py`, `evals/results/b1_dev_first.md`
- Modify: `evals/cli.py`, `docs/DECISIONS.md`, `docs/BUILD_LOG.md`

**Interfaces:**
- Produces:

```python
class CaseScore(BaseModel):
    case_id: str; template: str
    cause_type_ok: bool
    where_top1: bool; where_top3: bool; correlated_miss: bool; mechanism_ok: bool | None
    owner_ok: bool; named_two: bool; label_was_second: bool
    costly_error: Literal["bug_as_business", "business_as_bug"] | None
def score_case(case: Case, inv: Investigation) -> CaseScore
def scoreboard(scores: list[CaseScore]) -> str
```

- Extends `evals.cli`: `score --dataset NAME --split dev [--out FILE]`: builds and runs every case once, prints the scoreboard, writes it to `--out`.

**Scoring rules (DESIGN 5.1).**
- `cause_type_ok`: exact match.
- Business cases: `where_top1` when the first ranked pair is in `labels.where`; `where_top3` when every labelled pair is among the first three. For a `mix` label both also need `attribution.mechanism == "mix"`, and `mechanism_ok` records that part alone.
- Data-bug cases: `where_top1` and `where_top3` are both true when `classification.object == labels.where_table` and a failed check has kind `labels.where_check`.
- `no_real_change` cases: both true when the cause type is right and nothing is ranked.
- `correlated_miss`: `where_top1` is false and the first ranked pair is in `labels.correlated`.
- `owner_ok`: `labels.owner == []` and no owner named; or the first-named owner is in `labels.owner`. `named_two`: two owners were named. `label_was_second`: not `owner_ok`, and the second-named owner is in `labels.owner`.
- `costly_error`: `bug_as_business` when the label is a data bug and the result is a business change or no real change; `business_as_bug` when the label is not a data bug and the result is one.

**The scoreboard** is a Markdown table with one row per template and a total row: cases; cause type correct; where top 1; where top 3; correlated misses; owner correct; named two; label was second. Counts, not percentages. Under it: the two costly-error counts, and three fixed notes: "Why is not scored for B1, by construction", "B1 cannot tell an internal change from an external event (no calendar until week 3)", "B1 has no definition-change or dashboard rules until week 2".

- [ ] **Step 1:** Add **D-024**: the scorer's exact rules above, and that Week 1 reports counts without intervals.
- [ ] **Step 2:** Write failing tests on hand-built `Case` and `Investigation` pairs, one per rule: `test_top1_hit`, `test_top3_needs_every_labelled_pair`, `test_correlated_miss_is_counted_not_credited`, `test_mix_needs_the_mechanism`, `test_data_bug_where`, `test_nothing_happened`, `test_owner_first_name_only`, `test_named_two_and_label_second_is_not_a_hit`, `test_bug_as_business`, `test_business_as_bug`, `test_scoreboard_has_a_row_per_template_and_the_three_notes`.
- [ ] **Step 3:** Run `uv run pytest tests/test_score.py -v`. Expected: FAIL. Implement. Run again. Expected: all pass.
- [ ] **Step 4:** Run `uv run python -m evals.cli score --dataset olist --split dev --out evals/results/b1_dev_first.md`. This is the **first score**. Copy the table into `docs/BUILD_LOG.md` as it is, good or bad. Change nothing in B1 before it is recorded and committed.
- [ ] **Step 5:** Commit: `feat: structured scorer and first B1 scoreboard`.

**GATE 9 (scorer).** Walk through the scoreboard row by row with the owner: what each column means, where B1 fails and why, and which misses are findings (two-dimension cases, correlated segments) and which are bugs to fix next.

---

### Task 16: Close the week

**Files:**
- Create: `README.md`
- Modify: `docs/BUILD_LOG.md`, `docs/FAILURES.md`

- [ ] **Step 1:** For each real failure met this week (a wrong verdict on a development case, a threshold moved in Task 11, a figure that did not reproduce), add an entry to `docs/FAILURES.md` using its template. A B1 fix made after the first score goes here with before and after scoreboard counts.
- [ ] **Step 2:** Write a short `README.md`: one paragraph on what Sherlog is; "Status: week 1 of 5, no model yet"; a plain statement that the change log, pipeline log and owners file are simulated; the Week 1 commands (`load`, `run`, `backtest`, `events`, `generate`, `score`), each as its own PowerShell line; the B1 scoreboard; the data-license note pointing to `LICENSE-DATA.md`.
- [ ] **Step 3:** Run the whole suite and the linter: `uv run pytest -v; uv run ruff check .; uv run ruff format --check .`. Expected: all tests pass, none skipped on this machine, no lint errors.
- [ ] **Step 4:** Run `/code-review` on the branch and fix what it finds that is real.
- [ ] **Step 5:** Commit: `docs: README, failure log and week 1 notes`. Tell the owner Week 1 is done against the "done when" line (B1 scored on the first cases) and ask whether to merge `week-1-core` into `main`.

---

## Spec coverage

| DESIGN section | Task |
|---|---|
| 5.1 labels, where and why, owner scoring, what may change after the first score | 10, 15; Global Constraints |
| 5.2 recipes, build cache, self-check, eligibility, label isolation, no held-out yet | 10, 13, 14 |
| 5.3 baseline, band, thin history, backtest, 10% trigger | 4, 11 |
| 5.4 plain stages and a runner | 4–9 |
| 6.1 config, four metrics, dimensions, segments add up | 2, 3 |
| 6.2 owners, change log with background entries, pipeline log from the case database | 5, 10 |
| 6.3 changes, validate, attribute, classify, route, report | 5–9, 12 |
| 6.4 load, backtest, real-event check, scoreboard | 3, 11, 15 |
| 6.5 pace, gates, cuts | Pace and cuts; the nine GATE markers |
| 6.6 dependencies | Task 1; Global Constraints |
| 6.7 data placed by hand; heavy files outside OneDrive; `LICENSE-DATA.md` wording | 1, 2, 3 |
