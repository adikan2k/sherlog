# Daily Grain Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let Sherlog investigate a single day, by giving a dataset a `grain: week | day` setting, with every weekly behaviour and prompt byte unchanged.

**Architecture:** A frozen `Period` helper (`agent/period.py`), built from `DatasetConfig.grain` and exposed as `RunContext.period`, answers four questions: when a period starts, how long it is, which earlier periods are comparable to it, and what words to use. Every stage asks it instead of assuming Mondays and seven days. A cache-only eval mode, built first, proves weekly unchanged for $0.

**Tech Stack:** Python 3.12, DuckDB, Pydantic, pytest, ruff, uv; OpenAI `gpt-6-luna` only for Task 9's capped paid check.

**Spec:** docs/superpowers/specs/2026-12-02-daily-grain-design.md (approved 2026-12-02). Section numbers below are the spec's.

## Global Constraints

- **No weekly prompt byte changes.** Weekly text comes from `PERIOD_TEXT["week"]` entries copied verbatim from the current literals; the smoke gate (`tests/test_smoke_gate.py`) must pass on its recorded replies after every task.
- **No field added to or renamed in records the model sees:** `Alert.week_start`, `BaselineResult.excluded_weeks`, `n_history`, tool argument fields (`weeks`, `days`) and tool summary keys (`weeks`, `days`, `first_low_day`, `values`, `dashboard`) keep their names at both grains (5.7).
- **Weekly results unchanged:** no existing weekly test expectation changes, except the Monday-validation tests that move (5.2). Anything else that breaks is a bug in this work.
- **No dataset names in agent code** (`tests/test_hygiene.py`).
- **Budget:** unit tests never call the real API. Task 9 is the only paid step: `SHERLOG_ALLOW_API=1` on that one command, one shared `Budget(0.50)` over every case, expected under $0.10, actual recorded.
- **Saved runs are never overwritten.** `runs/eval/olist/real-002_agent_r0.json` is the website's replay. The cache-only mode writes to `runs/cache_only`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Do not push.
- Env (Git Bash): `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data"`.

## Review Focus

1. **An event that leaves fewer than four clean same weekdays** before an alert: every stage says "too little history" or skips cleanly, and nothing divides by a shorter list or crashes. Pinned in Task 3.
2. **An off-weekday date passed to `compare_weeks` on daily data**: a tool error naming the allowed weekday, never a crash. Pinned in Task 4.
3. **A weekly string edited by accident**: a unit test fails, not only the smoke gate. Pinned in Task 6.
4. **A daily dataset whose `data_start` is not a Monday, and a weekly alert on a Tuesday**: the first is accepted, the second is refused with today's message. Pinned in Task 1.
5. **The cache-only eval on a miss**: an error in the report, no API call, no write to `runs/eval`. Pinned in Task 0.

---

### Task 0: Decision entry, a cache-only eval, and the "before" run

**Files:** `docs/DECISIONS.md` (D-080); `evals/runner.py` (`run_eval`), `evals/cli.py` (eval command); `scripts/same_scores.py` (new); `tests/test_cache_only.py`, `tests/test_same_scores.py`; `evals/results/daily_grain_before.md` (written by the run).

**Interfaces:**
- Consumes: `agent.llm.ReplayClient(model, cache_dir, run_index)` as it is. It answers only from saved replies and raises `ReplayMiss`, which is not `ModelUnavailable`, so no stage or row swallows it: the runner's generic handler records it as that run's `error`.
- Produces: `run_eval(..., cache_only: bool = False)`: every model row gets `ReplayClient(model, data_dir() / "llm_cache", run_index)`, and `runs_dir` defaults to `data_dir() / "runs" / "cache_only"`. (`evaluate` deletes `<runs_dir>/scores.jsonl` and rewrites the run files and traces, so it must never be pointed at `runs/eval`.)
- Produces: eval CLI flag `--cache-only`: skips the `SHERLOG_ALLOW_API` check; refused together with `--crash-only`, `--escalate-model`, or a split other than `dev`.
- Produces: `python -m scripts.same_scores A.md B.md`: compares every Markdown table row in the two reports cell by cell, ignoring the two latency columns; prints each differing cell; exit 0 when none differ, 1 otherwise.

- [ ] **Step 1:** Append D-080 to `docs/DECISIONS.md`: grain as a dataset setting with one period helper; alternatives: a separate daily pipeline, rolling seven-day windows; v2 work, weekly unchanged is the acceptance; revisit-if a dataset needs hourly grain. Commit.
- [ ] **Step 2: Failing tests.**
  - `test_cache_only_counts_a_missing_reply_as_an_error`: the toy eval job (as the existing runner tests build it) with `cache_only=True` and an empty cache dir (`SHERLOG_DATA_DIR` set to `tmp_path`): the agent row's `error` starts with `ReplayMiss`, `usd == 0`, and no file exists under `tmp_path/runs/eval`.
  - `test_cache_only_writes_to_its_own_folder`: after the run `tmp_path/runs/cache_only/scores.jsonl` exists.
  - `test_the_cli_allows_cache_only_without_the_api_switch_and_only_on_dev`: with `SHERLOG_ALLOW_API` unset, `--cache-only --split heldout` exits 2 naming the split; `--split dev` passes the switch check.
  - `test_same_scores_ignores_latency_and_names_a_changed_cell`: two two-row tables differing only in `latency median s` exit 0; changing one `cause` cell exits 1 and prints the row and column.
- [ ] **Step 3:** Run `uv run pytest -q tests/test_cache_only.py tests/test_same_scores.py`. Expected: FAIL (`unexpected keyword argument 'cache_only'`, no `scripts.same_scores`).
- [ ] **Step 4:** Implement. Full suite. Expected: PASS, no existing expectation changed.
- [ ] **Step 5: The "before" run** (about an hour; run in the background):
  `uv run python -m evals.cli eval --dataset olist --split dev --rows b1plus,b1plus_lead,adtributor,agent --runs 3 --max-usd 1 --workers 6 --cache-only --out evals/results/daily_grain_before.md`
  (`--max-usd` must be above 0 or the runner stops before the first model run; nothing can be spent.) Then `uv run python -m scripts.same_scores evals/results/week4_push_final.md evals/results/daily_grain_before.md`. Expected: errors 0 on every row and exit 0. A `ReplayMiss` or a differing cell means the code drifted since the freeze: stop and find out why before any daily change (spec section 6).
- [ ] **Step 6:** Commit (`test: cache-only eval mode, and weekly unchanged before the daily work (D-080)`).

### Task 1: Grain, the period helper, and where Monday is checked

**Files:** `agent/period.py` (new), `agent/config.py`, `agent/record.py`, `agent/context.py`, `agent/cli.py` (`check_request`), `mcp_server/core.py` (input check message), the eval case loader and backtest where an `Alert` is built from a file or walk; tests: `tests/test_period.py` (new), `tests/test_record.py`, `tests/test_config.py`, `tests/test_cli.py`; fixture `tests/fixtures/toy_daily/` (dataset.yaml, metrics.yaml, dashboards/, context files copied from `tests/fixtures/toy` with day-bucketed dashboards and `grain: day`), `tests/toy.py` (a `DAY_DIR` beside `TOY_DIR`; the raw data is the same), `tests/conftest.py` (`toy_daily_config`, `toy_daily_ctx`).

**Interfaces:**
- Produces:
  ```python
  Grain = Literal["week", "day"]
  REACH = 20            # same weekdays a daily comparison may look back over (5.4b)
  @dataclass(frozen=True)
  class Period:
      grain: Grain
      def start(self, d: date) -> date           # Monday of d's week, or d
      @property
      def length(self) -> timedelta              # 7 days, or 1 day
      def end(self, p: date) -> date             # p + length - 1 day
      @property
      def step(self) -> timedelta                # always 7 days
      @property
      def trunc(self) -> str                     # "week" | "day"
      def comparable(self, p: date, n: int = BASELINE_WEEKS, skip: frozenset[date] = frozenset()) -> list[date] | None
      def walk(self, first: date, last: date) -> Iterator[date]   # Mondays, or every day, inclusive
      def t(self, key: str, **values) -> str                      # PERIOD_TEXT[grain][key].format(**values)
  ```
  `comparable`: for week, `[p - 7*i days for i in 1..n]` **whatever `skip` holds** (5.4b); for day, walk back 7 days at a time from `p - 7` up to `REACH` steps, keep the days not in `skip`, return the first `n` (nearest first), or `None` when fewer than `n` are found.
- `PERIOD_TEXT: dict[Grain, dict[str, str]]` starts with one key, `dashboard_suffix` (`"weekly"` / `"daily"`); Task 6 adds the rest.
- `DatasetConfig.grain: Grain = "week"`; the Monday check on `data_start`/`data_end` runs only for week.
- `RunContext.period -> Period` (property). `RunContext.skip_weeks` keeps its name; its daily content is Task 5.
- `check_start(grain: Grain, d: date) -> str | None` in `agent/period.py`: the message today's `Alert` validator gives for a non-Monday under week, `None` when fine.
- `check_request`'s other messages keep today's words for week data; for day data "use YYYY-MM-DD, a Monday" becomes "use YYYY-MM-DD", and "week ... / weeks from ..." becomes "day ... / days from ..." (the MCP core reuses them).

- [ ] **Step 1: Failing tests.**
  - `test_week_periods_are_todays_mondays`: `start(2024-06-26) == 2024-06-24`, `length == 7 days`, `end(2024-06-24) == 2024-06-30`, `comparable(2024-06-24) == [2024-06-17, 2024-06-10, 2024-06-03, 2024-05-27]` and the same list when `skip` contains all four.
  - `test_day_comparable_skips_events_and_reaches_back`: `Period("day").comparable(date(2024,6,26), 4, skip={date(2024,6,19), date(2024,6,5)})` is `[2024-06-12, 2024-05-29, 2024-05-22, 2024-05-15]`; with 20 of the last 20 Wednesdays skipped it is `None`; `walk` over a week yields 7 days.
  - `test_a_daily_dataset_may_start_on_a_tuesday` and `test_a_weekly_dataset_still_must_start_on_a_monday` (today's message).
  - `test_a_tuesday_alert_is_refused_where_it_enters_not_in_the_model`: `Alert(metric="sales", week_start=2024-06-25)` constructs; `check_request` on the week dataset refuses it with today's exact message; on the daily toy it is accepted. The record tests that asserted the model-level error move to this test.
- [ ] **Step 2:** Run `uv run pytest -q tests/test_period.py tests/test_record.py tests/test_config.py tests/test_cli.py`. Expected: FAIL (no `agent.period`).
- [ ] **Step 3:** Implement; move the check to the callers found by `rg "Alert\(" agent evals mcp_server` (the CLI, the MCP core, the case loader, the backtest). Saved runs are read with no check, as now.
- [ ] **Step 4:** Full suite. Expected: only the moved tests differ from HEAD's expectations.
- [ ] **Step 5:** Commit.

### Task 2: Buckets and period lengths

**Files:** `agent/metrics.py`, `agent/restore.py`, `agent/validate.py`, `agent/reconcile.py`, `agent/verify.py`, `agent/verdicts.py`, `agent/summary.py`, `agent/agent_classify.py`, `agent/classify.py`, `agent/changes.py`, `agent/claims.py`, `agent/report.py`, `agent/retrieve.py`, `agent/tools.py` (`changelog`, `search_docs`, `dashboard_series`); tests `tests/test_metrics.py` (weekly unchanged) and new `tests/test_daily_metrics.py`.

**Interfaces:**
- Consumes: `Period` (Task 1).
- Produces: `weekly_series(con, m, first, last, period=WEEKLY)`, `weekly_segments(..., period=WEEKLY)` and `_week_query(..., period)`: bucket `date_trunc('{period.trunc}', …)`, window end `last + period.length`, loop step `period.step`. `segment_totals` is unchanged (any range). `WEEKLY = Period("week")` in `agent/period.py`; stages pass `ctx.period`.

- [ ] **Step 1: Failing tests.**
  - `test_daily_series_has_one_value_per_day` on `toy_daily`: five consecutive Wednesdays requested with step 7 return exactly those five days, each equal to the day's row count.
  - `test_daily_series_sums_only_that_day`: a drop planted on one Wednesday (`broken()` on the daily toy) shows on that Wednesday only.
  - `test_weekly_queries_are_byte_identical`: the SQL strings from `_week_query` and `weekly_segments` for the week toy equal literal copies of HEAD's strings (paste them in the test).
- [ ] **Step 2:** Run. Expected: FAIL (`weekly_series() got an unexpected keyword argument 'period'`).
- [ ] **Step 3:** Implement each occurrence the inventory classes P: every "+7 days" meaning the end of a period becomes `+ period.length`; every "+7 days" meaning the previous comparable period stays `period.step`. The daily series query adds `AND dayofweek(col) = …` only where one weekday is read.
- [ ] **Step 4:** Full suite and the smoke gate. Expected: PASS, the smoke gate with no `ReplayMiss`.
- [ ] **Step 5:** Commit.

### Task 3: Which periods are "normal", everywhere

**Files:** `agent/baseline.py`, `agent/contribution.py`, `agent/share.py`, `agent/scan.py`, `agent/restore.py`, `agent/attribute.py`, `agent/tools.py` (`mix_within`, `segment_history`); tests `tests/test_daily_normal.py` (new).

**Interfaces:**
- Consumes: `Period.comparable`, `RunContext.period`, `RunContext.skip_weeks`.
- Produces: `judge_week(..., period: Period = WEEKLY)`, `contributions/contribution_history/share_moves/share_history(..., period: Period = WEEKLY, skip: frozenset[date] = frozenset())`, `single_restored_change(..., period=WEEKLY, skip=frozenset())`. The baseline of a period is the median over `comparable(p, BASELINE_WEEKS, skip)`; `None` → no baseline, as for a missing week today. The band's history loop keeps its own skip list exactly as now. `attribute._cells` sums `segment_totals` over the `BASELINE_WEEKS` comparable periods for daily; for weekly it keeps the single contiguous query. `mix_within` the same. `restore` and the segment restores read `comparable(week, skip)` in place of `[week - WEEK*i …]`; the first query day is `min(comparable)`.
- Query ranges: series that need a baseline for every period in the 20-period history fetch back `HISTORY_MAX + REACH` periods for daily, `HISTORY_MAX + BASELINE_WEEKS` for weekly (unchanged).

- [ ] **Step 1: Failing tests** on the daily toy with a planted one-segment drop on Wed 2024-06-26 (`WED`), and with the four earlier Wednesdays untouched:
  - `test_the_daily_baseline_is_the_median_of_four_wednesdays`: equals the median of the four Wednesdays' values and ignores the Tuesdays (the test makes every Tuesday 10x larger and the result does not move).
  - `test_a_skipped_day_is_replaced_for_baseline_contribution_and_share`: with `skip={date(2024,6,12)}` passed directly (Task 5 derives skip sets from events), the baseline, contribution and share of `WED` use 06-19, 06-05, 05-29 and 05-22 (values computed by hand in the test); the band's history leaves 06-12 out.
  - `test_fewer_than_four_clean_wednesdays_is_too_little_history`: a skip set holding 18 of the last 20 Wednesdays (two are left) gives `status == "too_little_history"`, and `attribute`, `restore` and the scan return without error (attribution `None`, restore `cannot_run`).
  - `test_daily_attribution_uses_the_four_wednesdays_not_28_days`: the planted north drop is the top segment and explained_share is at least 0.9; a Tuesday-only change does not appear. (With the old pooled sum this test fails.)
  - `test_weekly_contribution_and_share_are_unchanged`: the existing weekly expectations in `test_contribution.py`/`test_share.py`/`test_scan.py` pass untouched.
- [ ] **Step 2:** Run `uv run pytest -q tests/test_daily_normal.py`. Expected: FAIL.
- [ ] **Step 3:** Implement. Weekly paths pass `period=WEEKLY`, whose `comparable` ignores `skip`.
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 4: The agent's tools that look inside a week

**Files:** `agent/tools.py` (`_timing`, `_compare_weeks`, `call_tool`); tests `tests/test_daily_tools.py`.

**Interfaces:**
- Consumes: `Period`, `comparable`.
- Produces: `_timing` for daily: days are `p-6 … p` (seven days, `p` the alert day), each with `usual = median of the day's comparable(day, 4, skip)` values and `first_low_day` the first below `0.8 * usual`; SQL window from `p - 6 days - REACH weeks` to `p + 1 day`; keys `days`, `first_low_day` as today. For weekly: byte-for-byte today's query and loop.
- `_compare_weeks` for daily accepts only dates on the alert's weekday, else `ToolError("… are not on the alert's weekday (Wednesday)")`; for weekly, today's Monday snap.
- `call_tool` turns a `KeyError` raised by any tool into a refusal whose error is `"the tool could not read {key}"` (a defect fix for weekly too; no weekly prompt depends on it).

- [ ] **Step 1: Failing tests.**
  - `test_daily_timing_reads_the_alert_day_and_six_before`: a drop on `WED` alone gives `days` with seven ISO dates ending on `WED`, `first_low_day == WED`, and the six earlier days are near usual.
  - `test_daily_timing_finds_an_earlier_low_day`: plant the drop on Monday of that week; `first_low_day` is the Monday.
  - `test_compare_weeks_daily_refuses_another_weekday`: args with a Monday and the alert on a Wednesday → the loop entry's error names "Wednesday"; the run continues (no exception).
  - `test_a_key_error_in_a_tool_is_a_tool_error`: a monkeypatched tool raising `KeyError("x")` → `ToolCall.error` set, no exception.
  - `test_weekly_timing_and_compare_are_unchanged`: the existing weekly tool tests pass untouched.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 5: Known events and checks at daily grain

**Files:** `agent/calendar.py`, `agent/context.py` (`skip_weeks`), `agent/causes_rules.py`, `agent/validate.py`, `agent/reconcile.py`, tests `tests/test_daily_events.py`, `tests/test_daily_validate.py`, `tests/test_daily_reconcile.py`; the daily toy's dashboards (Task 1).

**Interfaces:**
- Produces: `event_days(events: list[Event], buffer_days: int = 7) -> set[date]` (every event day and the `buffer_days` after); `RunContext.skip_weeks` returns `frozenset(event_days(self.events))` for day, today's value for week; `causes_rules.in_event_week` asks, for day, whether the alert day lies in `[event.start, event.end]`.
- The daily toy's owners file and context use the `<metric>_daily` dashboard names.
- Dashboards: `period.t("dashboard_suffix")` is `"weekly"` (verbatim: `f"{metric}_weekly"`) or `"daily"`; used by `reconcile.py`, the owners-file keys and `evals/simulate.py`.
- Validate: the completeness and per-day time-of-day checks run on `[p]` for daily; the pooled whole-week time-of-day check is not run for daily and its detail says `"the whole-week time-of-day check does not apply at daily grain"`; duplicates and the units/precision windows use `period.length`.

- [ ] **Step 1: Failing tests.**
  - `test_event_days_include_the_buffer`: an event 2024-06-10 to 06-11 gives 06-10 … 06-18 and nothing earlier; for week, `skip_weeks` equals today's `event_weeks` on the same events.
  - `test_an_alert_inside_an_event_is_in_event_and_outside_is_not`.
  - `test_daily_completeness_flags_a_missing_day` (the daily toy with one day's rows deleted on the alert day) and `test_the_whole_week_time_of_day_check_does_not_apply_at_daily_grain` (the detail text above).
  - `test_daily_reconcile_reads_the_daily_dashboard`: `<metric>_daily`, a planted filter change on one day is a mismatch on that day; the week toy's `_weekly` behaviour is unchanged.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 6: Words: weekly verbatim, daily new

**Files:** `agent/period.py` (the `text` map and `t(key, **values)`), and every class-T site in the inventory (`summary.py`, `validate.py:278`, `verdicts.py:129-131`, `reconcile.py`, `corpus.py:83`, `retrieve.py`, `report.py`, `draft.py:127-128`, `baseline.py:80`, `restore.py:164`, `attribute.py:57-59`, `metrics.py` labels, tool descriptions in `tools.py`, `evals/b0.py:84`, MCP docs in `mcp_server/`); test `tests/test_period_text.py`.

**Interfaces:**
- Consumes: `PERIOD_TEXT` and `Period.t` (Task 1).
- Produces: every remaining key in `PERIOD_TEXT`, the same keys in both grains. Weekly entries are the current literals, **copied exactly**. Daily entries say "day"/"the alert day"/"4 same weekdays"/"usual day" where the weekly say "week"/"this week"/"4-week" — the builder chooses the wording; each daily entry must not contain the word "week" where it would be false. Tool names and argument fields do not change (5.7); only descriptions come from the map.

- [ ] **Step 1: Failing tests.**
  - `test_weekly_text_is_what_the_code_said_before`: for each key, the weekly entry equals a literal copied from HEAD into the test (one assertion per key, named).
  - `test_both_grains_have_the_same_keys`.
  - `test_a_weekly_prompt_is_byte_identical`: build a prompt on the week toy with `summarize`, the tool descriptions and the corpus text, and compare it with a literal taken at HEAD (paste it; if it differs, the test prints the first differing line).
  - `test_the_daily_summary_says_day_not_week` on the daily toy: no "week" in `summarize` output except in a tool field name.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement: replace each literal by `period.t(...)` at its site; run the smoke gate after each file. Expected: no `ReplayMiss`.
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 7: The backtest at daily grain, the band chooser, and the budget

**Files:** `agent/config.py` (`band_k`, `scan_band_k`, `false_alarm_budget`), `agent/baseline.py`, `agent/scan.py`, `agent/tools.py` (read the configured bands), `evals/backtest.py`, `evals/simulate.py`/`evals/recipes.py`/`evals/phrases.py` (only the helpers the backtest uses; daily planted cases are out of scope), `evals/templates/base.py` (`simple_weeks` gains a `period` argument), tests `tests/test_backtest.py`, new `tests/test_daily_backtest.py`.

**Interfaces:**
- `DatasetConfig`: `band_k: float | None = None` (None → `BAND_K`), `scan_band_k: float | None = None` (None → `SCAN_BAND_K`), `false_alarm_budget: float = K_BUDGET` (0.10).
- `evals/backtest.py`: `backtest(...)` walks `period.walk(data_start, data_end)` (every day for daily). `weekly_series` with daily grain reads one weekday, so the daily backtest reads seven series (one per weekday, starting at `data_start + 0..6`) and merges them by date; `simulate.py`'s last day becomes `period.end(data_end)`; `choose_bands(result, band_grid, scan_grid, budget) -> tuple[float | None, float | None]`: the smallest `(band_k, scan_band_k)` on the grids at which every period's quiet-period flag rate is at most `budget`; `None` where no value fits. Grids are constants in `evals/backtest.py` (`BAND_GRID = [2.5, 3.0, 3.5, 4.0, 5.0]`, `SCAN_GRID = [3.5, 4.0, 5.0, 6.0]`), written before any daily run; the report lists the rate at every value.
- Rates are per judged period (per day for daily).

- [ ] **Step 1: Failing tests.**
  - `test_weekly_backtest_is_unchanged` (the existing expectations in `test_backtest.py`).
  - `test_daily_backtest_judges_every_day` on the daily toy: the number of judged periods equals the number of days in the quiet window, and a planted quiet run gives a flag rate of 0.
  - `test_choose_bands_takes_the_smallest_that_fits`: on a hand-made result with a known flag rate per grid value, budget 0.05 picks the expected pair; an impossible budget gives `None`.
  - `test_an_unset_band_uses_the_constant_and_a_set_one_is_used` (a config with `band_k: 4.0` makes a 3.5-spread move "no real change", the same data with the default is "moved").
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 8: End to end on the daily toy

**Files:** `evals/daily_toy.py` (new, not agent code): builds about ten daily cases on the toy data by SQL edits (the `broken()` pattern), one per kind: a one-segment drop on one day, a two-dimension drop, a missing day, a duplicate day, a unit change, a mix shift, a dashboard filter change, an event day, a quiet day, a drop the day before the alert; with the expected cause type, segment and owner for each (the toy's owners file); `tests/test_daily_toy.py`.

**Interfaces:**
- Produces: `daily_cases(db, config) -> list[DailyCase]`, `DailyCase(name, alert, expect: Expect)`; `Expect` has `cause_type`, `dimension`, `segment`, `first_low_day` (where a timing check applies).

- [ ] **Step 1: Failing tests** (mocked client, scripted replies in the `FakeClient` style): each case runs through `investigate` and gives the expected cause type and segment from code's stages alone (baseline, checks, scan, put-it-back, verdict); a drop on the alert day and one on the day before it are told apart by `first_low_day`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3:** Implement the cases; fix only defects the tests show (each fix test-first in the task's file).
- [ ] **Step 4:** Full suite + smoke gate. Expected: PASS.
- [ ] **Step 5:** Commit.

### Task 9: The real-model check, and a second smoke set (paid, capped)

**Files:** `tests/test_smoke_daily.py`, `evals/smoke_daily/` (replies and baseline), `.github/workflows/ci.yml` (no change needed: pytest already runs it), `docs/BUILD_LOG.md`.

- [ ] **Step 1:** State the expected cost (under $0.10) and the hard cap ($0.50) in a message to the owner; proceed on their earlier approval (2026-12-02).
- [ ] **Step 2:** Write `tests/test_smoke_daily.py` like `tests/test_smoke_gate.py` (same gate code, `evals/gate.py`), over `daily_cases` from Task 8. Run it without replies. Expected: skipped ("daily smoke replies not recorded yet").
- [ ] **Step 3:** Record: `SHERLOG_RECORD_SMOKE=1 SHERLOG_ALLOW_API=1 uv run pytest tests/test_smoke_daily.py`. The weekly smoke gives each case its own `Budget(0.25)`, which over ten cases would allow $2.50; the daily one uses `TOTAL = Budget(0.50)` and a `Budget(0.10, parent=TOTAL)` per case. `test_the_daily_smoke_cap_is_fifty_cents` asserts `TOTAL.max_usd == 0.50` and that every client's budget has it as parent. Log the actual spend.
- [ ] **Step 4:** Read all ten reports. Check by hand: each names a plausible segment, uses day wording ("that day", not "that week"), and cites only numbers code computed (the adjudicator re-ran the cited queries: validity 1.0). Write what was right and wrong in `docs/BUILD_LOG.md`; anything wrong in code is a bug fixed test-first; a wrong answer by the model is recorded as a finding, not tuned for.
- [ ] **Step 5:** Run the whole suite (the daily smoke replays from the recorded replies, $0). Expected: PASS.
- [ ] **Step 6:** Commit the recorded replies, baseline, test and log.

### Task 10: Acceptance, docs and hand-over

**Files:** `evals/results/daily_grain_after.md`, `docs/GATES.md` (Gate 54), `docs/BUILD_LOG.md`, `docs/DECISIONS.md` (D-080 outcome), `README.md` (one line: a dataset can be daily).

- [ ] **Step 1:** Re-run Task 0's acceptance command with `--out evals/results/daily_grain_after.md`. Expected: every score identical to `evals/results/daily_grain_before.md`, missed replies 0, spent $0.00. If not, find the difference before anything else.
- [ ] **Step 2:** Full suite, ruff, both smoke sets. Expected: PASS.
- [ ] **Step 3:** Write Gate 54 (walkthrough of `agent/period.py` and what each stage asks it, the worked example: the daily toy's Wednesday drop), D-080's outcome (what was built, the three owner answers, anything deviating from the spec), and the BUILD_LOG entry with the acceptance numbers and the paid spend. Commit.
- [ ] **Step 4:** Fresh whole-branch review (most capable model); fix Critical and Important test-first in one pass; ledger the rest. Re-run Step 1 and 2 if anything changed.
- [ ] **Step 5:** Hand over: the owner approves merging `week-5` into `main` (with the airline Step 0 and the daily-grain commits).

---

## Appendix: the weekly-grain sites (mapped 2026-12-02; line numbers at `27138e2`)

**Period bucket, length or end (Task 2 unless named):** `metrics.py:56-62, 133-136`; `restore.py:154-160`; `claims.py:116`; `validate.py:37-38, 45-47, 146, 184, 305`; `reconcile.py:23`; `verify.py:86`; `verdicts.py:68, 122, 128`; `summary.py:59, 99`; `agent_classify.py:62`; `classify.py:31-33`; `changes.py:40-41`; `report.py:83`; `retrieve.py:76`; `tools.py` `_changelog` and `_dashboard_series`; `calendar.py:34-47` and `context.py:33-36` and `causes_rules.py:41` (Task 5). Evals: `templates/base.py:64-72, 98-99`, `build.py:169`, `simulate.py:58-60`, `recipes.py:115`, `phrases.py:123`, `backtest.py:128-133, 153, 183, 230` (Task 7, only what the backtest uses).

**Which periods are compared (Task 3):** `baseline.py:29-37, 69, 120`; `contribution.py:66, 99`; `share.py:44, 63`; `scan.py:53, 114`; `restore.py:78, 152, 173`; `attribute.py:25-28, 53`; `tools.py` `_mix_within`, `_segment_history`.

**Inside a week (Tasks 4 and 5):** `tools.py` `_timing`, `_compare_weeks`; `validate.py:261-279`.

**Seven-day step, already right for same-weekday comparison (leave alone):** every other `timedelta(weeks=...)` / `WEEK * i`, including `validate.py:99-112, 247-259`, `reconcile.py:42-45`, and `dashboard_series`'s eight points.

**Text (Task 6); prompt bytes unless marked:** `summary.py:61-62, 67, 75-78, 87, 95`; `validate.py:278`; `verdicts.py:129-131`; `reconcile.py:47, 80, 87`; `tools.py` descriptions of `segment_history`, `compare_weeks`, `timing`, `data_checks`, `dashboard_series`, `changelog`, `search_docs`; `corpus.py:83`; `evals/b0.py:84`. Record or report only: `baseline.py:80`, `restore.py:164`, `attribute.py:57-59`, `metrics.py:101, 149`, `report.py:46-57, 115`, `draft.py:127-128`, `validate.py:91`, `cli.py:69, 75-78, 184, 194`, `mcp_server/core.py:109-111`, `mcp_server/server.py:23-91`.

**Prompt bytes that are not strings in this list:** the response schemas' class docstrings and field names (`HypothesisSet`, `ProposedHypothesis`, `Pair`, `NextStep`, `ClassProposal`, `Draft`) and the dump of `Alert` and `BaselineResult` in `draft.py:43-45`. Do not edit them.
