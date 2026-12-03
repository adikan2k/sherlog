# Free-SQL Baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `free_sql` eval row (a model with guarded SQL, the same reading material as Sherlog, no other structure), frozen on a dev slice and run once on the 40 sealed v2 cases, published under a reading written first.

**Architecture:** A plain loop in `evals/free_sql.py` beside B0: each step the model runs one guarded SELECT (through `agent.tools.call_tool`), searches documents, or answers; code routes the owner (B0's `_owners`) and checks its typed numbers against what it was shown. The runner and CLI list the row; a script joins its v2 scores with the saved v2 scores for the report. Nothing in `agent/` changes.

**Tech Stack:** Python 3.12, uv, pytest, Pydantic, DuckDB (read-only), sqlglot guard, the cached `LLMClient` (`FakeClient` in tests).

**Spec:** `docs/superpowers/specs/2026-12-03-free-sql-baseline-design.md`

## Global Constraints

- Every uv command in Git Bash: `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data" PYTHONIOENCODING=utf-8`.
- Nothing in `agent/` changes. No new dependency. No dataset names in `evals/` outside `evals/datasets`.
- Unit tests never call the API (`FakeClient`). Paid runs only in Task 5 and Task 6, with `SHERLOG_ALLOW_API=1` on that command only. Whole step: about $1.50, hard stop `--max-usd` as given per task (total at most $2.00).
- Never read `evals/cases/v2/**` or per-case v2 results while building; the row is frozen (tag `free-sql-freeze`) before the v2 run.
- Limits (spec): 12 steps, 12 SQL queries, 2 searches (a served search uses no step), per-run cap `MAX_USD_PER_RUN` ($0.15), 300 seconds for the whole run, at most 50 rows shown per query, a forced last answer at a step or time limit.
- Docs files with CRLF endings keep them (edit by read-normalise-replace-write).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. The model keeps asking without answering until 12 steps → one forced `B0Reply` call; its answer is used (test in Task 2).
2. A query the guard refuses, a DuckDB error, or a repeated identical query → the reason goes back to the model as that step's result; never a crash (Task 2).
3. Pairs naming a column that is not one of the metric's dimensions → routing falls back as B0's does; the answer still scores (Task 2).
4. A third search, or `search_docs` in a world with no index → refused with a reason, counted as a step (Task 2).
5. `earned`/`lucky` must show n/a for `free_sql`, not 0 and 1 (Task 3).

---

### Task 1: D-088, decision first

**Files:**
- Modify: `docs/DECISIONS.md` (append)

- [ ] **Step 1: Append `## D-088 The free-SQL baseline (2026-12-03; gameplan step 2)`** with: Context (B0 tied on owner and led on where in v2; the question is whether structure is worth it); Decision (the spec's design, its four calls); the build slice ids (below); the reading copied verbatim from the spec's "The reading, written before the v2 run"; the budget ($1.50, stop $2.00); Alternatives (approach A; data only); Revisit if (the row abstains or hits limits in more than a quarter of v2 runs: then the limits, not the structure, decided it, and the write-up says so).

Build slice (lowest-numbered case of each family, plus three quiet weeks): `dev-001,dev-006,dev-009,dev-013,dev-016,dev-017,dev-018,dev-019,dev-023,dev-025,dev-026,dev-027,dev-028,dev-029,dev-073,dev-083,dev-089,dev-097,dev-103,dev-109`.

- [ ] **Step 2: Commit** — `git add docs/DECISIONS.md && git commit -m "docs: D-088, the free-SQL baseline, written before building"`

### Task 2: The free-SQL loop

**Files:**
- Create: `evals/free_sql.py`
- Test: `tests/test_free_sql.py`

**Interfaces:**
- Consumes: `evals.b0.B0Reply`, `evals.b0._owners(reply, ctx, alert)`, `agent.tools.call_tool(inv, ctx, name, raw_args, step)`, `agent.changes.changes_stage`, `agent.summary.schema_text`, `cause_ids`, `data`, `DATA_RULE`, `agent.metrics.weekly_series`, `agent.config.resolve`, `agent.stats.change`, `median`, `BASELINE_WEEKS`.
- Produces:
  - `class FreeSqlStep(BaseModel)`: `action: Literal["run_sql", "search_docs", "answer"]`, `select: str | None`, `query: str | None`, `answer: B0Reply | None`.
  - `@dataclass(frozen=True) class FreeSqlLimits`: `max_steps=12`, `max_sql=12`, `max_search=2`, `seconds=300.0`.
  - `def facts(ctx, alert, inv) -> tuple[str, list[float]]`: the prompt's fixed part and the move's numbers.
  - `def run_free_sql(alert, ctx, llm, limits=FreeSqlLimits(), clock=time.monotonic) -> Investigation`.
  - Steps passed to the client: `"free_sql"` (each loop call, schema `FreeSqlStep`) and `"free_sql_final"` (the forced answer, schema `B0Reply`).
  - Evidence: each served `run_sql` / `search_docs` as stored by `call_tool`; plus `"ev-move"` with `result={"values": [...]}` (the move's numbers).

- [ ] **Step 1: Write the failing tests** in `tests/test_free_sql.py`, using the `broken` fixture and `toy` as `tests/test_b0_validity.py` does, `ALERT = Alert(metric="sales", week_start=toy.WEEK25)`, `ctx = broken(toy.DROP_NORTH_70)`:

```python
def test_facts_hold_the_formula_layout_and_move_but_no_verdicts(broken): ...
    # "sales(" (schema), the metric's numerator text, every dimension name, the alert week,
    # the 4-week median's week "2024-05-27"... absent: "Baseline:", "normal band", "scan"
def test_a_query_runs_through_the_guard_and_its_rows_are_shown(broken): ...
    # script: run_sql "SELECT region, SUM(amount) ... LIMIT 10", then answer -> 2 calls;
    # the second call's user text holds the query's rows; inv.evidence holds the query
def test_a_refused_query_goes_back_as_its_reason(broken): ...
    # "DELETE FROM sales" then answer: no crash, second prompt contains the guard's reason
def test_a_repeated_query_is_refused_without_running(broken): ...
def test_at_the_step_limit_one_forced_answer_is_used(broken): ...
    # 12 run_sql replies then a B0Reply on step "free_sql_final"; answer.cause_type from it
    # and inv.loop_steps == 12
def test_at_the_time_limit_one_forced_answer_is_used(broken): ...
    # clock jumps past 300 s after step 1 -> next call is "free_sql_final"
def test_a_third_search_is_refused_and_counts_as_a_step(broken): ...
def test_owner_is_routed_by_code_like_b0(broken): ...
    # pairs region=north -> owners == B0's _owners for the same reply; a pair on an unknown
    # column falls back the same way B0's routing does
def test_an_unknown_cause_id_becomes_unknown_and_confidence_is_medium(broken): ...
def test_shown_numbers_are_the_move_and_the_shown_rows(broken): ...
    # "ev-move" values present; a run_sql evidence result has at most 50 rows and row_count
```

Each test fills its body with the assertions named in its comment; the reply objects are `FreeSqlStep(...)` and `B0Reply(...)` scripted through `FakeClient({"free_sql": [...], "free_sql_final": [...]})`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_free_sql.py -q`
Expected: FAIL at import (`evals.free_sql` does not exist).

- [ ] **Step 3: Implement `evals/free_sql.py`**

- Module docstring: what the row is, D-088, that it is a plain baseline with no Sherlog structure.
- `facts`: the alert head line built as `agent.summary.summarize` builds its first line (kind, source, `depends_on`, period head, dimensions) and the events line; the move (`weekly_series` total for the alert week and the 4 before; value, median, `change` with `m.change_as`); the resolved definition (`resolve(m, week)`: date column, numerator, denominator, filter) and `m.versions` with `valid_from`; `schema_text(ctx)`; the change entries from `changes_stage` written inside `data(...)` exactly as `summarize` writes them, or "Change log: no entries near the date."; cause types and ids as in `b0_summary`.
- System prompt (plain, B0's tone): read-only SQL on the listed tables and views, one action per step, the limits, "numbers in your answer must come from query results or the facts above", "pairs use the metric's dimension names", `DATA_RULE`.
- Loop: the user text is `facts` plus a transcript of earlier steps (each action, and its result or refusal as `data(json.dumps(...))`). A served `run_sql` goes through `call_tool(inv, ctx, "run_sql", {"select": ...}, step)` (it already shows at most 50 rows and the count); `search_docs` through `call_tool` the same way. Refusals (guard, DuckDB, repeat, a third search, a missing `select`/`query`) are a step's result. A served search does not use a step.
- End: `answer` action → that `B0Reply`; step or time limit → one `llm.complete(B0Reply, ..., step="free_sql_final")` with the same text plus "Answer now."; if that raises a budget stop, the run abstains (`cause_type=None`).
- Build the `Answer` exactly as `run_b0` does (cause id check, mechanism rule, `_owners`, confidence medium); set `loop_steps`.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run pytest tests/test_free_sql.py -q`
Expected: all pass.

- [ ] **Step 5: Commit** — `git add evals/free_sql.py tests/test_free_sql.py && git commit -m "feat: the free-SQL row's loop (D-088)"`

### Task 3: The row in the runner and the CLI

**Files:**
- Modify: `evals/runner.py` (`MODEL_ROWS`, `COMPARE`, `_validity`, `_run_one`, the proof cells of the kinds table)
- Modify: `evals/cli.py` (`ROWS`, a `--cases` option on `eval`)
- Test: `tests/test_eval_runner.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `run_free_sql` (Task 2).
- Produces: row name `"free_sql"`; `COMPARE` gains `("free_sql", "agent")`, `("free_sql", "b0")`, `("free_sql", "b1plus")`; `NO_PROOF_ROWS = (*RULE_ROWS, "free_sql")` used where `PROOF_KINDS` cells print n/a; `eval --cases dev-001,dev-006` keeps only those case ids (an id not found is an error, exit 2).

- [ ] **Step 1: Write the failing tests**

```python
def test_free_sql_is_a_model_row_run_three_times(): assert "free_sql" in MODEL_ROWS
def test_free_sql_validity_reads_what_it_was_shown(): ...
    # an Investigation with answer.text "fell 71% to 120" and evidence ev-move values [120]
    # and a run_sql result {"rows": [[...]], "row_count": 1}: _validity("free_sql", inv)
    # equals typed_validity(text, [move values, run_sql result])
def test_free_sql_shows_na_for_earned_and_lucky(): ...  # kinds table cell is "n/a"
def test_free_sql_is_compared_with_agent_b0_and_b1plus(): ...
def test_eval_cases_option_keeps_only_the_named_cases(tmp_path, ...): ...
def test_eval_cases_option_refuses_an_unknown_id(...): ...  # exit 2, message names the id
```

- [ ] **Step 2: Run to see them fail** — `uv run pytest tests/test_eval_runner.py tests/test_cli.py -q -k "free_sql or cases_option"`; Expected: FAIL.

- [ ] **Step 3: Implement** the Produces list. `_run_one`: `if row == "free_sql": return run_free_sql(case.alert, ctx, llm)`. `_validity`: `typed_validity(text, [inv.evidence["ev-move"].result["values"], *(ev.result for k, ev in inv.evidence.items() if k != "ev-move")])`.

- [ ] **Step 4: Run the full suite** — `uv run pytest -q -p no:cacheprovider`; Expected: all pass. `uv run ruff check .`: clean.

- [ ] **Step 5: Commit** — `git commit -am "feat: the free_sql row in the runner and CLI; eval --cases (D-088)"`

### Task 4: The v2 report script

**Files:**
- Create: `scripts/free_sql_v2.py`
- Test: `tests/test_free_sql_v2.py`

**Interfaces:**
- Consumes: `RunScore`, `EvalResult`, `eval_report` (runner), `scripts.v2_extra.owner_by_top_segment`, `named_wrong`, `_wrong_means`, `_against_b1plus`; saved `evals/results/v2_olist_scores.jsonl`.
- Produces: `def report(saved: list[RunScore], new: list[RunScore], owners: dict[str, str]) -> str`; CLI `uv run python -m scripts.free_sql_v2 <new_scores.jsonl> olist` writes `evals/results/v2_free_sql.md` and copies the new scores to `evals/results/v2_free_sql_scores.jsonl`.
- The report: title saying it joins the one free-SQL run with the saved v2 run (D-086) and is a new row, not a re-run; the standard `eval_report` table over rows b1plus, b0, agent, cascade, free_sql with the paired comparisons; "agent owner counted by the report's top segment (F-029)" against free_sql (paired interval); "named a wrong cause on decoy and quiet cases" for free_sql, agent, b0, b1plus; a note that free_sql's validity is B0's measure (typed numbers against what it was shown) and the agent's is cited evidence re-run.

- [ ] **Step 1: Failing tests** with synthetic `RunScore`s on two cases (no v2 files read):

```python
def test_the_report_has_every_row_and_the_three_comparisons(): ...
    # "free_sql vs agent", "free_sql vs b0", "free_sql vs b1plus" in the text
def test_the_agent_is_also_counted_by_its_top_segment(): ...
def test_the_report_says_the_validities_differ_in_kind(): ...
def test_new_scores_must_be_free_sql_only(): ...  # any other row in `new` raises ValueError
```

- [ ] **Step 2: Run to see them fail** — `uv run pytest tests/test_free_sql_v2.py -q`; Expected: FAIL at import.
- [ ] **Step 3: Implement `scripts/free_sql_v2.py`.**
- [ ] **Step 4: Run to see them pass**, then the full suite; Expected: all pass, ruff clean.
- [ ] **Step 5: Commit** — `git add scripts/free_sql_v2.py tests/test_free_sql_v2.py && git commit -m "feat: the free-SQL v2 report script (D-088)"`

### Task 5: Build slice, fixes, freeze

- [ ] **Step 1: Run the slice (paid, about $0.25)**

```bash
SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split dev --rows free_sql --runs 1 --cases dev-001,dev-006,dev-009,dev-013,dev-016,dev-017,dev-018,dev-019,dev-023,dev-025,dev-026,dev-027,dev-028,dev-029,dev-073,dev-083,dev-089,dev-097,dev-103,dev-109 --max-usd 0.40 --workers 4 --out evals/results/free_sql_slice.md
```

Expected: 20 runs, 0 errors, "Total spent" at most $0.40. Copy `runs/eval/scores.jsonl` aside first and back after, so the agent's local run files used by the site export are not mixed with this row's (the export reads only `*_agent_r*.json`, so check it still reads 66 right afterwards).

- [ ] **Step 2: Read every slice run's record** (dev cases are open): crashes, refusals, forced answers, numbers typed. Log real faults in `docs/FAILURES.md` (what broke, how found, fix, before/after). Fix test-first; at most one more slice run (same command, `--out evals/results/free_sql_slice2.md`). Prompt changes that only reword are allowed once; no change may name a case, a segment or a family.
- [ ] **Step 3: Full suite green, commit, then freeze:** `git tag free-sql-freeze`.

### Task 6: The one v2 run

- [ ] **Step 1: Run (paid, about $1.20)** from the frozen commit:

```bash
SHERLOG_ALLOW_API=1 uv run python -m evals.cli eval --dataset olist --split v2 --rows free_sql --runs 3 --max-usd 1.60 --workers 4
```

Expected: 120 runs; if it stops early, resume with the same command (finished runs replay from the cache) and disclose it.

- [ ] **Step 2: Write the report** — `uv run python -m scripts.free_sql_v2 "$SHERLOG_DATA_DIR/runs/eval/scores.jsonl" olist`; Expected: `evals/results/v2_free_sql.md` and `v2_free_sql_scores.jsonl` written.
- [ ] **Step 3: Apply the reading in D-088 as written**; add a `Result` line to D-088 with the numbers and which reading applies. Commit the results and D-088.

### Task 7: Publish

**Files:**
- Modify: `docs/EVAL_REPORT.md`, `README.md`, `docs/BUILD_LOG.md`, `docs/GATES.md` (Gate 59: the row file by file, a worked example from a dev slice run, the calls made), `docs/FAILURES.md` (faults found, if any)
- Modify: `scripts/export_site_data.py` (`_v2()` gains a `free_sql` row read from `evals/results/v2_free_sql_scores.jsonl`), `site/lib/data.ts`, `site/app/scoreboard/page.tsx` (one line in the v2 section, every number from data; no typed digits in `.tsx`)
- Test: `tests/test_site_export.py`

- [ ] **Step 1: Failing test** `test_v2_section_has_the_free_sql_row` (the exported `scoreboard["v2"]["rows"]` holds `free_sql` with owner and where intervals from the scores file).
- [ ] **Step 2: Run to see it fail; implement; run the export** (`uv run python -m scripts.export_site_data`) and check that `replays.json` is unchanged (`git diff --stat site/data/replays.json` empty).
- [ ] **Step 3: Docs**: the EVAL_REPORT and README sections say what the row is (a plain agent, built in an afternoon with the same model and guard), the result under D-088's reading, both validities named as different measures, cost.
- [ ] **Step 4: Site build** — `cd site && npm run build`; Expected: success. Full suite and ruff green.
- [ ] **Step 5: Commit**, then the final whole-branch review (fresh reviewer, diff excluding `evals/cases/v2`, the scores jsonl and `site/data`). Ask the owner before merge or push.
