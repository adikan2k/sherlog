# Airline live replay Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One command replays US airline data from 2022-12-01 to 2023-01-10 a day at a time on a simulated clock, with a free daily check, incidents re-investigated by rule A, no hindsight, and every day saved for the website.

**Architecture:** A new `replay/` package runs one loop: land a day's Parquet file, append the real load log, judge each metric with the existing daily band, update incidents, run `run_b1` (free) or the agent to its approval pause (paid) by rule A, save. Sherlog reads the landing folder through DuckDB views opened read-only. Five small, generic agent changes (dated documents and calendar entries, landing tables, per-segment owners, timing for rises) carry no dataset name.

**Tech Stack:** Python 3.12, uv, DuckDB (Parquet read and write), LangGraph (existing graph, `InMemorySaver`), pytest, ruff. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-02-airline-replay-design.md` (approved 2026-12-02).

## Global Constraints

- Environment before every `uv` command (Git Bash): `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data" PYTHONIOENCODING=utf-8`.
- DuckDB is opened read-only by Sherlog; every generated query passes the sqlglot guard. The only writable databases are built by `agent/load.py`.
- Unit tests never call the API (FakeClient or ReplayClient). Real calls only in Task 10's paid run, after the owner's go-ahead, with `SHERLOG_ALLOW_API=1` on that command only.
- No new dependency. Raw and archive airline files are never committed.
- No dataset or airline name in `agent/`, `evals/`, `mcp_server/` or `replay/` code (hygiene test).
- Nothing under `agent/`, `evals/` or `replay/` reads the system date or time of day; durations use `time.perf_counter`.
- The weekly path is unchanged: `python -m scripts.same_scores evals/results/daily_grain_after.md <new>` says "same scores" (Task 3).
- Calibration uses January to November 2022 only; December 2022 and January 2023 are never used to set a threshold.
- Simulated things say so: owners, change log, planted faults. Real causes are "consistent with".
- Re-investigation is rule A, at most 5 paid investigations per incident; an incident closes after 2 quiet days; one open incident per metric.
- Saved replay runs (`runs/replay/<run_id>/`) are never overwritten; a run id is never reused.
- Decision first: D-082 is written in Task 1 before any new module.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Leave the untracked files listed in the session notes alone.

## Review Focus

1. Ctrl+C between landing a day and finishing it: running again must redo that whole day once, with no doubled rows and no skipped check (Task 8 test `test_a_stopped_day_is_redone_once`).
2. A planted skipped day: the next investigation must see a failed load and a missing day, and rule A must treat the data-bug picture as new (Task 8 test `test_a_skipped_day_reads_as_a_data_bug`).
3. A landing table with no files yet: building the database must fail with a plain message, not a DuckDB stack (Task 4 test `test_a_landing_table_with_no_files_says_so`).
4. The money limit reached mid-incident: later days run statistics only and say why (Task 7 test `test_the_money_limit_turns_later_days_to_statistics`).
5. A document dated as valid before the clock but published after it must stay hidden (Task 1 test `test_a_backdated_document_stays_hidden_until_published`).

---

### Task 1: No hindsight: published dates for documents and calendar entries (and D-082)

**Files:**
- Modify: `docs/DECISIONS.md` (add D-082: the replay, from the spec's sections 1, 4, 6, 7, 9; expected answers come later, in Task 10)
- Modify: `agent/corpus.py` (`Doc`), `agent/retrieve.py` (`build_index`, `search`), `agent/calendar.py` (`Event`, `load_events`), `agent/context.py` (`open_context`)
- Test: `tests/test_retrieve.py`, `tests/test_calendar.py` (create if missing), `tests/test_changes.py` (or the existing change-log test file)

**Interfaces:**
- Produces: `Doc.published: date | None = None`; the index gains a `published` column holding `published or valid_from`; `search` shows a document only when `COALESCE(published, valid_from)` is null or on or before the period's end.
- Produces: `Event.public_from: date | None = None`; `load_events(context_dir: Path, as_of: date | None = None) -> list[Event]` keeps only events with `(public_from or start) <= as_of` when `as_of` is given; `open_context(db_path, config, context_dir, dashboards_dir=None, as_of: date | None = None)`.

- [ ] **Step 1: Write D-082** in `docs/DECISIONS.md` (what, why, alternatives, revisit-if, from the spec). Commit it alone: `docs: the airline replay decision (D-082)`.
- [ ] **Step 2: Write the failing tests**

```python
def test_a_backdated_document_stays_hidden_until_published(tmp_path):
    doc = Doc(id="n1", kind="incident", title="Storm note", valid_from=date(2022, 12, 21),
              valid_to=None, simulated=False, published=date(2022, 12, 27), body="storm cancellations")
    build_index([doc], tmp_path / "docs.sqlite")
    day = Period("day")
    assert search(tmp_path / "docs.sqlite", "storm", as_of=date(2022, 12, 26), period=day) == []
    assert [h.doc_id for h in search(tmp_path / "docs.sqlite", "storm", as_of=date(2022, 12, 27), period=day)] == ["n1"]

def test_a_document_without_published_is_seen_from_valid_from(tmp_path): ...  # today's behaviour

def test_an_event_is_hidden_before_it_is_public(tmp_path):
    # events.yaml with start 2022-12-21, public_from 2022-12-19
    assert load_events(tmp_path, as_of=date(2022, 12, 18)) == []
    assert [e.id for e in load_events(tmp_path, as_of=date(2022, 12, 19))] == ["storm"]
    assert len(load_events(tmp_path)) == 1  # evals and backtests see every entry

def test_no_change_log_entry_after_the_alert_day_reaches_an_investigation(toy_daily_ctx): ...
```

- [ ] **Step 3: Run them.** `uv run pytest tests/test_retrieve.py tests/test_calendar.py -q` → FAIL (`published`/`as_of` unknown). The change-log test may already pass; if so it pins existing behaviour (say so in the ledger).
- [ ] **Step 4: Implement** the interfaces above. Weekly behaviour is unchanged because both new fields default to the old date.
- [ ] **Step 5: Run** `uv run pytest -q` → all pass (974 + new).
- [ ] **Step 6: Commit** `feat: documents and calendar entries carry the day they became public (D-082)`.

### Task 2: A segment's own desk in the owners file

**Files:**
- Modify: `agent/route.py`
- Test: `tests/test_route.py`

**Interfaces:**
- Produces: `owners.yaml` may hold `segments: {<dimension>: {<segment>: <team>}}`; `_lookup_segment(owners: dict, dimension: str, segment: str) -> tuple[str, str | None]` returns the segment's team when listed, else `_lookup(owners, "dimensions", dimension)`. Used for the top flagged finding and the first ranked item in `_route_business_change`.

- [ ] **Step 1: Write the failing tests:** `test_a_listed_segment_goes_to_its_own_desk` (owners with `dimensions: {airline: ops}` and `segments: {airline: {X: x-desk}}`, top flagged finding airline=X → owners `["x-desk"]`); `test_an_unlisted_segment_falls_back_to_its_dimension` (airline=Y → `["ops"]`); `test_owners_without_segments_route_as_before` (an existing routing test's file, unchanged result).
- [ ] **Step 2: Run** `uv run pytest tests/test_route.py -q` → the first FAILS.
- [ ] **Step 3: Implement** `_lookup_segment` and use it in `_route_business_change` (both the flagged and the ranked branch; the runner-up keeps its dimension lookup).
- [ ] **Step 4: Run** `uv run pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: a segment can have its own owning team (D-082)`.

### Task 3: Timing sees rises, inside the current run (daily grain)

**Ruling carried from planning:** the spec allows the new rule at weekly grain only if `same_scores` is unchanged. The timing result is part of the model's prompt, so any weekly rise case whose timing text changes would miss its saved reply. The rule therefore applies at daily grain only, from the start; the weekly code path and its output stay byte-identical.

**Files:**
- Modify: `agent/tools.py` (`_timing`), `agent/claims.py:125`, `agent/verdicts.py:125`
- Modify: `tests/test_daily_toy.py` (`test_the_first_low_day_is_told_apart` reads the new key)
- Test: `tests/test_timing.py` (create if missing)

**Interfaces:**
- Produces: at daily grain the timing summary is `{"days": {...}, "first_moved_day": iso | None, "direction": "up" | "down"}`. The direction is the sign of `inv.baseline.change`. A day "moved" if `value < 0.8 × usual` (down) or `value > 1.25 × usual` (up). `first_moved_day` is the earliest day of the unbroken run of moved days that ends on the alert day, within the seven watched days; `None` if the alert day itself did not move. Weekly keeps `first_low_day` and today's rule.
- Produces: `claims.py` and `verdicts.py` read `result.get("first_moved_day") or result.get("first_low_day")`.

- [ ] **Step 1: Write the failing tests** on a small daily ratio series built in the test (the toy daily database with rows removed or added via the existing case helpers in `evals/daily_toy.py`):
  - `test_a_rise_has_a_first_moved_day`: a rate up 3× on days D-2..D → `first_moved_day == D-2`, `direction == "up"`.
  - `test_an_earlier_separate_move_is_not_the_start`: moved on D-6, normal on D-5..D-3, moved D-2..D → `D-2`.
  - `test_the_alert_day_not_moving_gives_none`.
  - `test_weekly_timing_output_is_unchanged`: the weekly timing summary for an existing weekly toy case equals a literal captured from `HEAD` before the change.
  - `test_a_rising_rate_goes_through_every_stage` (spec 5.7): a daily toy case where one region's late rate triples; `run_b1` names that region, the put-it-back test supports it, and the claim's start passes timing. Any stage that fails gets its own failing test and the smallest generic fix, ledgered.
- [ ] **Step 2: Run** `uv run pytest tests/test_timing.py -q` → FAIL.
- [ ] **Step 3: Implement** the daily branch of `_timing` and the two readers.
- [ ] **Step 4: Run** `uv run pytest -q` → all pass, including `tests/test_smoke_daily.py`. If the daily smoke set misses saved replies (its prompts carry the timing text), **stop and ask the owner** to approve re-recording it (cap $0.10, the Task 9 command in D-080's BUILD_LOG entry); do not re-record without that yes.
- [ ] **Step 5: Acceptance** (cache only, $0): `uv run python -m evals.cli eval --dataset olist --split dev --rows b1plus,b1plus_lead,adtributor,agent --runs 3 --max-usd 1 --cache-only --out evals/results/replay_timing_after.md`, then `uv run python -m scripts.same_scores evals/results/daily_grain_after.md <new file>` → `same scores`.
- [ ] **Step 6: Commit** `feat: daily timing sees rises and stays inside the current run (D-082)`.

### Task 4: Tables that live in a landing folder

**Files:**
- Modify: `agent/config.py` (`TableConfig`, `DatasetConfig`), `agent/load.py`
- Test: `tests/test_load.py`

**Interfaces:**
- Produces: `TableConfig.source: Literal["csv", "landing"] = "csv"`. For a landing table, `file` is a glob relative to the folder passed as `raw_dir` (for example `ontime/*.parquet`); `_build` creates `CREATE VIEW "<name>" AS SELECT * FROM read_parquet('<absolute glob>')` instead of a table, and skips `expected_rows` and `primary_key` (they are checked by the data checks at investigation time). The fingerprint covers CSV tables only and the landing tables' config text.
- Produces: `ReplayConfig(table: str, day_column: str)` and `DatasetConfig.replay: ReplayConfig | None = None`, validated: `table` is a landing table and its pipeline exists.

- [ ] **Step 1: Check the DuckDB docs with Context7** (`resolve-library-id` "duckdb", then `query-docs` on "read_parquet glob in a view, read_only connection" and on "read_parquet with no matching files"). Note in the ledger: whether a read-only connection reads Parquet through a view, whether new files appear without reopening, and the empty-glob error.
- [ ] **Step 2: Write the failing tests:**
  - `test_a_landing_table_is_a_view_over_its_folder`: write two daily Parquet files with DuckDB `COPY`, `load_dataset`, open read-only, `COUNT(*)` = both files' rows.
  - `test_a_day_landed_after_opening_is_seen`: with the read-only connection open, write a third file; the next `COUNT(*)` includes it.
  - `test_a_landing_table_with_no_files_says_so`: no files → `LoadError` whose message names the folder and says no files were found.
  - `test_csv_datasets_load_as_before`: the toy database's tables and fingerprint are unchanged.
- [ ] **Step 3: Run** `uv run pytest tests/test_load.py -q` → FAIL.
- [ ] **Step 4: Implement.** Catch DuckDB's empty-glob error in `_build` and raise `LoadError`.
- [ ] **Step 5: Run** `uv run pytest -q` → all pass.
- [ ] **Step 6: Commit** `feat: a table can be a view over a landing folder (D-082)`.

### Task 5: The archive and the airline dataset's config

**Files:**
- Create: `scripts/airline_download.py`
- Create: `semantic/airline/dataset.yaml`, `semantic/airline/metrics.yaml`, `semantic/airline/eval.yaml` (the backtest's settings; its range ends 2022-11-30)
- Create: `context/airline/owners.yaml`, `context/airline/changelog.jsonl`, `context/airline/events.yaml`, `context/airline/README.md`
- Create: `corpus/airline/*.md` (a handful of dated notes, each with a source link and `published`)
- Modify: `tests/test_hygiene.py` (add `"airline"` to the dataset loop; add `replay/` to the scanned sources); `LICENSE-DATA.md` if the 13-month download changes anything
- Test: `tests/test_airline_config.py`

**Interfaces:**
- Produces: `uv run python -m scripts.airline_download` writes `data/raw/airline/` (zips, skipped when present) and `data/archive/airline/<YYYY-MM>.parquet` for 2022-01 to 2023-01, columns limited to what the config uses plus `flight_id` (`<YYYYMM>-<row position>`).
- Produces: dataset `airline`, grain `day`, `data_start 2022-01-01`, `data_end 2023-01-10`; landing table `ontime` (`source: landing`, `file: ontime/*.parquet`, `primary_key: [flight_id]`); view `flight_facts`; pipeline `load_ontime` (`table: ontime`); `replay: {table: ontime, day_column: FlightDate}`.
- Produces: metrics `flights` (count), `cancellation_rate` (ratio, `SUM(cancelled)/COUNT(*)`), `late_arrival_rate` (ratio, `ArrDel15` over operated, non-diverted flights, via `filter`); dimensions `airline`, `origin_region`, `departure_time`, `distance`. Thresholds left unset here; Task 9 sets them.
- Produces: owners: `operations-desk` owns all three metrics and the `airline` dimension; one desk per airline under `segments: {airline: {...}}` (named `<code>-desk`, for example `wn-desk`); `data-pipeline` owns `ontime` and `load_ontime`; every other dimension has an owning team. The file header says SIMULATED.
- Produces: events: US federal holidays from 2022-01-01 to 2023-01-10 (real public calendar) and the December 2022 winter storm, with dates from warnings published at the time and `public_from` the first warning found (fallback per spec 5.6), each with a source.

- [ ] **Step 1: Write the failing tests:** `test_the_airline_config_loads` (grain day, the three metrics, the four dimensions, `replay.table == "ontime"`); `test_every_airline_segment_owner_is_a_team` (each `segments` value is listed in `teams`); `test_every_event_and_note_has_a_source_and_a_public_date`; `test_the_calibration_range_ends_in_november` (eval config's last date ≤ 2022-11-30); `test_a_note_published_after_the_window_exists` (proves the leak test has something to catch).
- [ ] **Step 2: Run** `uv run pytest tests/test_airline_config.py tests/test_hygiene.py -q` → FAIL.
- [ ] **Step 3: Write the download script** (reuse `scripts/airline_event_check.py`'s URL and unzip; DuckDB `COPY (SELECT ..., row_number() ...) TO ... (FORMAT parquet)`).
- [ ] **Step 4: Run it once** (13 files, about 30 MB each, approved in the spec). Expected: 13 archive files; print rows per month. Check the column names against the archive's `readme.html`, and the region and band edges against the data (`SELECT DISTINCT`).
- [ ] **Step 5: Write the config files**, then `uv run pytest -q` → all pass.
- [ ] **Step 6: Commit** `feat: the airline dataset's config and archive script (D-082)` (no raw or archive files).

### Task 6: Landing a day and the real load log

**Files:**
- Create: `replay/__init__.py`, `replay/land.py`
- Test: `tests/test_replay_land.py`

**Interfaces:**
- Consumes: `ReplayConfig` (Task 4); the toy daily dataset as a small archive. A test helper `tests/replay_world.py` writes the toy rows as monthly Parquet archive files and a landing-table copy of `tests/fixtures/toy_daily` config.
- Produces: `land_day(archive_dir: Path, landing_dir: Path, rc: ReplayConfig, day: date, double: bool = False) -> int`: writes `landing_dir/<table>/<day>.parquet` through a temporary name and `os.replace`; with `double`, also `<day>-again.parquet` with the same rows; returns rows landed (once).
- Produces: `log_load(context_dir: Path, pipeline: str, table: str, day: date, rows: int, status: str, simulated: bool) -> None`: appends one JSON line with `pipeline, table, run_date, status, rows_loaded, started_at, finished_at, simulated`; times are `<day>T06:00:00` and `<day>T06:05:00` (simulated clock).
- Produces: `backfill(archive_dir, landing_dir, context_dir, rc, pipeline, first: date, last: date) -> int`.

- [ ] **Step 1: Write the failing tests:** `test_landing_a_day_twice_does_not_double_it`; `test_a_doubled_day_has_two_files_with_the_same_rows`; `test_a_reader_never_sees_a_half_file` (no file of the target name exists before `os.replace`; assert via a temp-name check); `test_the_load_log_uses_the_simulated_clock` (times start with the day); `test_validate_reads_the_replay_load_log` (the line passes `agent.validate`'s reader with no KeyError).
- [ ] **Step 2: Run** `uv run pytest tests/test_replay_land.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: the replay lands a day and writes the real load log (D-082)`.

### Task 7: The daily check, incidents, rule A and "what changed"

**Files:**
- Create: `replay/check.py`, `replay/incidents.py`, `replay/changed.py`, `replay/state.py`
- Test: `tests/test_replay_incidents.py`, `tests/test_replay_changed.py`

**Interfaces:**
- Consumes: `baseline_stage`, `run_b1`, `Investigation`, `Alert`, `Pair`.
- Produces: `daily_check(ctx: RunContext, day: date) -> dict[str, BaselineResult]` (one per metric, via `baseline_stage` on a fresh `Investigation`).
- Produces: `Picture(cause_type: str | None, pair: Pair | None)`; `picture(inv: Investigation) -> Picture` (the answer's cause type and first pair).
- Produces: `Incident(id: str, metric: str, opened: date, days: list[date], quiet: int, closed: date | None, paid: int, last_picture: Picture | None, last_record: str | None)`; `step_incident(open_: Incident | None, metric: str, day: date, alerted: bool, next_id: str) -> Incident | None` (opens, joins, counts quiet days, closes after 2).
- Produces: `decide(incident: Incident, now: Picture, model_on: bool, usd_left: float, cap: int = 5) -> tuple[Literal["investigation", "statistics"], str]`; reasons: `"first day"`, `"the picture changed: <then> → <now>"`, `"same picture as the last investigation"`, `"cap of 5 reached"`, `"money limit reached"`, `"model off"`.
- Produces: `what_changed(before: Investigation, now: Investigation) -> dict` with `cause_type`, `pair`, `value` (each `{then, now}`), and for the dimension last named `{dimension, outside_then, outside_now, segments}` from `scan.findings` (`any_flag`); `changed_text(d: dict) -> str` (numbers formatted by code only).
- Produces: `ReplayState(run_id: str, start: date, end: date, last_day: date | None, incidents: list[Incident], next_incident: int, usd: float, settings: dict)` (Pydantic) with `save(path)` (temp file then replace), `ReplayState.load(path)`, and `next_day() -> date | None`.

- [ ] **Step 1: Write the failing tests:**
  - incidents: `test_consecutive_alerts_join_one_incident`; `test_two_quiet_days_close_it`; `test_one_quiet_day_keeps_it_open`; `test_an_alert_after_closing_opens_a_new_one`.
  - rule A: `test_the_first_day_is_investigated`; `test_the_same_picture_is_statistics_only`; `test_a_new_segment_is_investigated`; `test_the_cap_stops_paid_runs_at_five`; `test_the_money_limit_turns_later_days_to_statistics`; `test_model_off_is_always_statistics`.
  - changed: `test_what_changed_counts_segments_outside_their_range` (two hand-built records: 12 of 17 flagged then, 1 of 17 now → `outside_then == 12`, `outside_now == 1`, and the text contains "12 of 17" and "1 of 17"); `test_what_changed_with_no_segment_named_says_so`.
  - state: `test_state_survives_a_save_and_load` (open incidents and their pictures included).
  - check: `test_the_daily_check_flags_a_planted_day` (toy daily missing-load case → the metric's status `moved`; a quiet day → `no_real_change`).
- [ ] **Step 2: Run** `uv run pytest tests/test_replay_incidents.py tests/test_replay_changed.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: daily check, incidents and rule A for the replay (D-082)`.

### Task 8: The loop, the command, and what is saved

**Files:**
- Create: `replay/run.py`, `replay/__main__.py`
- Modify: `tests/test_hygiene.py` (two new tests below)
- Test: `tests/test_replay_run.py`

**Interfaces:**
- Consumes: everything from Tasks 1 to 7; `build_graph` (as `mcp_server/core.py` uses it: invoke once, never resume).
- Produces: `pause_at_approval(ctx, llm, alert, folder: Path, run_id: str, tracer=None) -> tuple[Investigation, str]` in `replay/run.py`: runs the graph to its approval pause and returns the record and the draft text; never resumes; `deliver` never runs.
- Produces: `Settings(dataset: str, start: date, end: date, speed: float, model_on: bool, max_usd: float, skip_days: list[date], double_days: list[date])`; `new_run(settings) -> ReplayState` (run id `r001`, `r002`, ... the first unused under `runs/replay/`; makes `data/replay/<run_id>/{landing,context}`, copies owners, change log, calendar, builds the document index, backfills from `data_start` to the day before `start`, then builds the database); `run_days(state, settings, llm_factory, sleep=time.sleep) -> ReplayState`.
- Produces, per day under `runs/replay/<run_id>/`: a line in `days.jsonl` (`day, rows_loaded, load_status, fault, metrics: {name: {value, low, high, status}}, incidents: [{id, metric, state}], actions: [{metric, incident, action, reason, record, usd, seconds}]`); `incidents/<id>.json`; `records/<metric>_<day>.json` (`{"status": "waiting for approval" | "statistics only", "draft": str | null, "what_changed": dict | null, "investigation": ...}`); traces beside them; `run.json` (settings, archive fingerprint, git commit, totals, faults on or off).
- Produces: `uv run python -m replay --dataset airline [--run r001 | --reset] [--start 2022-12-01 --end 2023-01-10] [--speed 60] [--model off|on] [--max-usd 1.00] [--skip-day D] [--double-day D]`. `--model on` refuses unless `SHERLOG_ALLOW_API=1`. Ctrl+C stops after the current step; the state is saved only when a day is complete.
- Each day's context is opened with `as_of=day` (Task 1); the clock day is the only "today" passed anywhere.

- [ ] **Step 1: Write the failing tests** (toy world from `tests/replay_world.py`, FakeClient, `speed=0`, `sleep` a no-op):
  - `test_a_quiet_week_saves_a_line_a_day_and_no_records`.
  - `test_a_planted_drop_opens_an_incident_and_pauses_for_approval`: record status `waiting for approval`, no outbox folder exists, no record says approved.
  - `test_later_days_of_the_incident_follow_rule_a`.
  - `test_a_stopped_day_is_redone_once`: raise `KeyboardInterrupt` from the fake client mid-day; resume; that day appears once in `days.jsonl`, and the landing folder has one file for it.
  - `test_a_skipped_day_reads_as_a_data_bug`: `skip_days=[D]` → the day after's record has cause type `pipeline_data_bug` and its load-log line says failed and simulated.
  - `test_a_run_id_is_never_reused`.
  - `test_nothing_after_the_clock_is_visible`: a document published after the last replayed day is never among any record's retrieval hits; no landing file is dated after the clock.
  - hygiene: `test_the_replay_never_approves_or_delivers` (same patterns as the MCP test, over `replay/`); `test_no_code_reads_the_system_clock` (no `date.today`, `datetime.now`, `datetime.utcnow`, `datetime.today`, `time.time(`, `time.localtime`, `time.gmtime` in `agent/`, `evals/`, `replay/`).
- [ ] **Step 2: Run** `uv run pytest tests/test_replay_run.py tests/test_hygiene.py -q` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `uv run pytest -q` → all pass.
- [ ] **Step 5: Commit** `feat: one command replays the days and saves every one (D-082)`.

### Task 9: Calibrate on January to November 2022

**Files:**
- Modify: `semantic/airline/dataset.yaml` (`band_k`, `scan_band_k`, `false_alarm_budget`), `semantic/airline/metrics.yaml` (`contrib_k`, `share_k`, `claim_k`, `lead_k`, each with a comment saying where it came from or why it is off)
- Modify, only if a backtest cannot run at daily grain: `evals/backtest.py`, `evals/cli.py`, with tests in `tests/test_daily_backtest.py`
- Create: `evals/results/airline_*_backtest.md` (written by the commands)

- [ ] **Step 1: Build a calibration database:** a `--model off` replay setup is not needed; land January to November 2022 with `backfill` into a scratch run folder and build it (a short script under `scripts/` or a `replay` flag `--backfill-only`; builder's choice, ledgered).
- [ ] **Step 2: Run** `uv run python -m evals backtest --dataset airline --bands` and the contribution, share, claim and lead backtests (the commands D-080 and D-076 used; see `evals/cli.py`). Expected: each writes its results file, and every date it judges is on or before 2022-11-30.
- [ ] **Step 3: If one fails at daily grain,** write the failing test in `tests/test_daily_backtest.py`, make it pass, and show the weekly results files unchanged (`git diff --stat evals/results/` empty after re-running a weekly backtest). Otherwise skip.
- [ ] **Step 4: Set the values** the backtests choose; leave a test off (null) with the reason when nothing fits the budget, as Online Retail's file does. If the band's false-alarm rate is over the budget for any metric, **stop and tell the owner** (spec 9, revisit).
- [ ] **Step 5: Run** `uv run pytest -q` → all pass.
- [ ] **Step 6: Commit** `feat: airline thresholds from January to November 2022 only (D-082)`.

### Task 10: Expected answers, dry run, the one paid run, the write-up

**Files:**
- Create: `scripts/airline_expected.py`, `evals/results/airline_expected.md`, `docs/REPLAY_REPORT.md`
- Modify: `docs/DECISIONS.md` (D-082 expected answers), `docs/GATES.md` (one gate for the replay), `docs/BUILD_LOG.md`, `docs/FAILURES.md` (real failures only), `README.md` (a short replay section: what is real, what is simulated)

- [ ] **Step 1: Write `scripts/airline_expected.py`** (scripts may name the airline): for each day from 2022-12-01 to 2023-01-10 and each metric, the value, its band status with the calibrated band, and the value and band status with Southwest's flights removed. Label each alert day: **Southwest alone** (outside the band with it, inside without it), **broad** (outside both ways), or **quiet**. It writes `evals/results/airline_expected.md`. It is a fixed rule written before any full replay; it sets no threshold.
- [ ] **Step 2: Write the expected answers into D-082** from that table, per spec 5.10: Southwest alone → `internal_business_change`, `airline = WN` among the pairs, owner `wn-desk`; broad inside a calendar event → `external_event`, owner `operations-desk`; broad outside any event → no single airline named, owner `operations-desk`, cause type recorded but not scored; quiet days → no alert, and any alert is a false alarm. Commit: `docs: the replay's expected answers, before any full run (D-082)`.
- [ ] **Step 3: Dry run, $0:** `uv run python -m replay --dataset airline --reset --speed 0 --model off`. Expected: 41 lines in `days.jsonl`, no error, records marked statistics only. Read them against the expected answers; fix real defects test-first and log each in `FAILURES.md` with before/after numbers. Dry runs may repeat. Thresholds are not changed on the strength of December.
- [ ] **Step 4: Stop and ask the owner** for the paid run, stating: the estimate (under 20 paid investigations at about $0.01, under $0.25), the hard cap `--max-usd 1.00`, and the command. Do not run it without that yes.
- [ ] **Step 5: The paid run, once:** `SHERLOG_ALLOW_API=1 uv run python -m replay --dataset airline --reset --speed 0 --model on --max-usd 1.00 --double-day 2022-12-13` (one planted fault, owner 2026-12-03; spec 7). The dry run in step 3 uses the same `--double-day`, and step 2's expected answers add 13 Dec: a data bug in `ontime`, owner `data-pipeline`.
- [ ] **Step 6: Write `docs/REPLAY_REPORT.md`** from the saved files only: each alert, what Sherlog said, right or wrong against D-082, time and cost per investigation, false alarms on quiet days, what went wrong; say it is v2 and that the backtest knew every calendar entry. Then GATES (the walkthrough, file by file, a worked example: 22 Dec and 27 Dec), BUILD_LOG, FAILURES, README.
- [ ] **Step 7: Run** `uv run pytest -q` and `uv run ruff check .` → clean. Commit `docs: the airline replay, run once and written up (D-082)`.
