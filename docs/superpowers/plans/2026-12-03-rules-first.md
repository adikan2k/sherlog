# Rules first, on the site — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each story page shows the rules' (B1+) answer and time first, then Sherlog's report with "agrees", "overrules" or "no answer"; each paid airline day shows the statistics-only answer for the same day and metric before Sherlog's.

**Architecture:** All new facts are computed at export by `scripts/export_site_data.py` (the rules' answer from `agent.runner.run_b1` on each story's built case; both times from the story's saved trace) and `scripts/export_airline_data.py` (each paid action matched by day and metric with a fresh model-off replay). The pages only format: a static rules card above the story graph, one line in the verdict, a statistics block in the airline action card.

**Tech Stack:** Python 3.12, uv, pytest, ruff; Next.js static export, TypeScript, Tailwind.

**Spec:** `docs/superpowers/specs/2026-12-03-rules-first-design.md`

## Global Constraints

- $0: no model calls. The airline statistics run is `--model off`. Unit tests never call the API.
- No change to `agent/`, the CLI or the MCP server. No new page. No fifth animation: the rules card is static and present from the start.
- Every number from data files written by the two export scripts; no typed digits in `.tsx` (`tests/test_site_text.py`); number formatting lives in `site/lib/format.ts`.
- Reduced motion respected (nothing new moves).
- The rules' answer is computed by the same code as the scoreboard's "Rules only" row: `run_b1(case.alert, ctx)` with `ctx` opened exactly as `evals/cli.py` opens an eval job.
- Agreement is one of three, decided in code: "agrees" (same cause type and same first owner), "overrules" (anything else, including the rules naming no cause while Sherlog names one), "no answer" (Sherlog abstained).
- Decision first: D-089 in `docs/DECISIONS.md` before any code. Simulated things say so; real-event causes are "consistent with".
- Every uv command in Git Bash: `cd` to the repo root, then `export UV_PROJECT_ENVIRONMENT="$LOCALAPPDATA/sherlog/venv" SHERLOG_DATA_DIR="$LOCALAPPDATA/sherlog/data" PYTHONIOENCODING=utf-8`.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No merge or push without the owner.

## Review Focus

1. The rules abstain (cause type None) on a story: the card says "No cause named" (never "Too little history to judge" from `VERDICTS[None]`), owner null, and Sherlog naming a cause reads "overrules". Pinned in Task 1.
2. A trace that lacks a rule stage, or a stage whose `ms` is missing: the time is `None` and the page leaves the time out; never a silent 0. Pinned in Task 1.
3. A trace stage whose model replies came from the disk cache (`usage.cached` true): Sherlog's time is not real, so `seconds` is `None`. The rules' stages make no model call, so their time stands. Pinned in Task 1.
4. Two metrics with actions on the same airline day: each paid action is matched to the statistics action of its own metric, never the other's; a day or metric missing from the statistics run gives `statistics: null, agreement: null`. Pinned in Task 3.
5. Sherlog routes to two owners and the rules to one: agreement compares the first owner of each, not the lists. Pinned in Task 1.

---

### Task 1: D-089, and the rules' answer, times and agreement as pure functions

**Files:**
- Modify: `docs/DECISIONS.md` (append D-089 after D-088)
- Modify: `scripts/export_site_data.py` (new functions beside `_replay`)
- Test: `tests/test_site_export.py`

**Interfaces:**
- Produces, in `scripts/export_site_data.py`:
  - `RULE_STAGES: tuple[str, ...] = ("baseline", "changes", "validate", "reconcile", "scan", "attribute", "classify", "route", "answer")`
  - `rules_answer(inv: Investigation) -> dict` → `{"cause_type": str | None, "label": str, "segment": str | None, "owner": str | None}`; `label` is `_type_name(cause_type)` or `"No cause named"` when `cause_type` is None; `segment` is `"{dimension} = {segment}"` of `answer.pairs[0]` or None; `owner` is `answer.owners[0]` or None.
  - `trace_seconds(trace: list[dict], nodes: tuple[str, ...] | None = None) -> float | None` — the sum of `ms` / 1000 over the trace lines up to and including `approve` (all of them when `nodes` is None, else only those whose `node` is in `nodes`); None if any counted line lacks `ms`, if `nodes` names a stage absent from the trace, or (when `nodes` is None) if any line's `usage` has `cached: true`.
  - `agreement_kind(rules_cause: str | None, rules_owner: str | None, cause: str | None, owner: str | None) -> str` → `"no answer"` if `cause` is None; `"agrees"` if both pairs equal; else `"overrules"`.
  - `agreement(rules: dict, verdict: dict) -> dict` → `{"kind": ..., "text": ...}`; `verdict` is the replay's verdict dict (`cause_type`, `label`, `owners`). Texts: agrees → `"agrees with the rules"`; overrules → `"overrules the rules: they said {rules label}{", " + rules owner if any}; Sherlog says {verdict label}, {first owner}"`; no answer → `"declined to name a cause, so the rules' answer stands alone"`.

- [ ] **Step 1: Write D-089 in `docs/DECISIONS.md`**

Heading `## D-089 Rules first on the site: the rules' answer before Sherlog's (2026-12-03; gameplan step 3)`. What: the four parts of the spec's design (story card, verdict line, airline statistics block, fresh model-off run). Why: the spec's "Intent and why". Alternatives: B (a new page), Sherlog itself returning the rules first. Revisit if: Sherlog's own CLI or tool should show it too, or the rules' time on Olist drops to seconds. Note the calls: times from the saved trace; a third state "no answer"; a fresh model-off airline run replacing r001; a cache-served trace shows no Sherlog time. Commit it alone:

```bash
git add docs/DECISIONS.md
git commit -m "docs: D-089 rules first on the site, before any code"
```

- [ ] **Step 2: Write the failing tests** in `tests/test_site_export.py`

```python
def test_rule_stages_are_the_rules_own_stages():
    from agent.runner import STAGES
    assert RULE_STAGES == tuple(f.__name__.removesuffix("_stage") for f in STAGES)

def test_rules_answer_names_type_first_segment_and_first_owner():
    inv = _inv_with_answer("external_event", [("state", "SP"), ("state", "RJ")], ["growth", "ops"])
    assert rules_answer(inv) == {"cause_type": "external_event", "label": "External event",
                                 "segment": "state = SP", "owner": "growth"}

def test_rules_that_abstain_say_no_cause_named():  # Review Focus 1
    inv = _inv_with_answer(None, [], [])
    assert rules_answer(inv) == {"cause_type": None, "label": "No cause named",
                                 "segment": None, "owner": None}

TRACE = [{"node": n, "ms": 1000.0, "usage": None} for n in (*RULE_STAGES, "hypothesize")] + [
    {"node": "test_loop", "ms": 4000.0, "usage": {"cached": False}},
    {"node": "approve", "ms": 500.0, "usage": None},
    {"node": "deliver", "ms": 9000.0, "usage": None},
]

def test_trace_seconds_counts_the_rules_stages_and_the_whole_log():
    assert trace_seconds(TRACE, RULE_STAGES) == 9.0
    assert trace_seconds(TRACE) == 14.5  # ends at approve: deliver is not in the log

def test_trace_seconds_is_none_when_a_stage_or_its_time_is_missing():  # Review Focus 2
    assert trace_seconds([x for x in TRACE if x["node"] != "scan"], RULE_STAGES) is None
    assert trace_seconds([{**x, "ms": None} if x["node"] == "scan" else x for x in TRACE]) is None

def test_a_cache_served_stage_has_no_real_time():  # Review Focus 3
    cached = [{**x, "usage": {"cached": True}} if x["node"] == "test_loop" else x for x in TRACE]
    assert trace_seconds(cached) is None
    assert trace_seconds(cached, RULE_STAGES) == 9.0

def test_agreement_kinds():
    assert agreement_kind("external_event", "growth", "external_event", "growth") == "agrees"
    assert agreement_kind("no_real_change", None, "external_event", "growth") == "overrules"
    assert agreement_kind(None, None, "external_event", "growth") == "overrules"
    assert agreement_kind("external_event", "growth", None, None) == "no answer"

def test_agreement_compares_first_owners_and_says_what_changed():  # Review Focus 5
    rules = {"cause_type": "external_event", "label": "External event", "owner": "growth"}
    same = {"cause_type": "external_event", "label": "External event", "owners": ["growth", "ops"]}
    assert agreement(rules, same) == {"kind": "agrees", "text": "agrees with the rules"}
    other = {"cause_type": "pipeline_data_bug", "label": "Pipeline / data bug", "owners": ["data-eng"]}
    assert agreement(rules, other)["text"] == (
        "overrules the rules: they said External event, growth; "
        "Sherlog says Pipeline / data bug, data-eng"
    )
    none = {"cause_type": None, "label": "", "owners": []}
    assert agreement(rules, none)["kind"] == "no answer"
```

`_inv_with_answer(cause_type, pairs, owners)` is a small test helper building an `Investigation` with only `dataset`, `alert` and an `Answer` (pairs as `Pair(dimension=..., segment=...)`, other fields None/empty); check `agent/record.py` for `Alert` and `Pair`'s required fields.

- [ ] **Step 3: Run to see them fail**

Run: `uv run pytest tests/test_site_export.py -k "rule_stages or rules_answer or rules_that or trace_seconds or cache_served or agreement" -q`
Expected: FAIL / errors, `ImportError` on `RULE_STAGES`, `rules_answer`, `trace_seconds`, `agreement_kind`, `agreement`.

- [ ] **Step 4: Implement the five names** in `scripts/export_site_data.py` with the signatures above.

- [ ] **Step 5: Run them to pass, then the file**

Run: `uv run pytest tests/test_site_export.py -q`
Expected: all pass.

- [ ] **Step 6: Commit**

```bash
git add scripts/export_site_data.py tests/test_site_export.py
git commit -m "feat(export): the rules' answer, the two times and the agreement, as pure functions (D-089)"
```

### Task 2: The story replays carry the rules' answer, both times and the agreement

**Files:**
- Modify: `scripts/export_site_data.py` (`_replay`, `_replay_data`)
- Modify: `tests/test_site_export.py` (`REPLAY_TOP`, `REPLAY_KEYS`, the data-file test)
- Modify: `site/data/replays.json` (re-exported)

**Interfaces:**
- Consumes: Task 1's five names; `evals.cli._build`; `agent.context.open_context`; `agent.config.load_config`; `agent.runner.run_b1`.
- Produces, on each replay in `replays.json`: `rules: {cause_type, label, segment, owner, seconds}` (`seconds` = `trace_seconds(trace, RULE_STAGES)`), `agreement: {kind, text}`, `seconds` (= `trace_seconds(trace)`, Sherlog's whole log).

- [ ] **Step 1: Write the failing data test.** Add `"rules"`, `"agreement"`, `"seconds"` to `REPLAY_TOP`; add `"rules": {"cause_type", "label", "segment", "owner", "seconds"}` and `"agreement": {"kind", "text"}` to `REPLAY_KEYS`; in `test_site_data_has_every_key_the_pages_read` add per replay:

```python
        assert replay["agreement"]["kind"] in ("agrees", "overrules", "no answer")
        assert replay["rules"]["seconds"] is None or (
            replay["seconds"] is None or replay["rules"]["seconds"] < replay["seconds"]
        )
```

- [ ] **Step 2: Run to see it fail**

Run: `uv run pytest tests/test_site_export.py::test_site_data_has_every_key_the_pages_read -q`
Expected: FAIL, a missing key `rules`.

- [ ] **Step 3: Implement.** In `_replay`, inside the existing `_reading(case_file)` block after `_build`, open the context as `evals/cli.py` does for an eval job — `open_context(built.db_path, load_config(built.config_dir), built.context_dir, built.dashboards_dir)` — and run `run_b1(case.alert, ctx)`; pass the result to `_replay_data` (new parameter `rules_inv`). In `_replay_data` add `"rules": {**rules_answer(rules_inv), "seconds": trace_seconds(trace, RULE_STAGES)}`, `"agreement": agreement(rules, verdict)` and `"seconds": trace_seconds(trace)`. Note: `_replay` keeps using `base_db` for a real event's *series*; the rules run on `built.db_path`, as the eval does.

- [ ] **Step 4: Re-export and check.**

Run: `uv run python -m scripts.export_site_data` then `uv run pytest tests/test_site_export.py -q`
Expected: three files written; tests pass. Then print each story's `rules`, `agreement` and `seconds` and read them: the rules' seconds should be tens of seconds (about 40 to 55 on today's traces), Sherlog's well above. Record the four agreement kinds in the ledger.

Also expected: `git diff site/data/replays.json` shows the new keys **and** changed `ms` in the log lines. This is known: the D-087 re-check rewrote the saved traces of these runs, so the stage timings on disk differ from those published (stage texts and every answer are unchanged). Check exactly that with a short script (texts equal, only `ms` differ besides the new keys) and keep the new timings, because the times on the card must come from the same trace as the log beneath it. Task 6 logs this in BUILD_LOG.

- [ ] **Step 5: Commit**

```bash
git add scripts/export_site_data.py tests/test_site_export.py site/data/replays.json
git commit -m "feat(export): each story carries the rules' answer, both times and the agreement (D-089)"
```

### Task 3: The airline export pairs each paid action with the statistics answer

**Files:**
- Modify: `scripts/export_airline_data.py` (`build`, a new `_pair`)
- Test: `tests/test_site_airline.py`

**Interfaces:**
- Consumes: `agreement_kind` from `scripts.export_site_data` (Task 1).
- Produces: every action in `airline.json` gains `statistics: {"cause": str, "owner": str | None, "verdict": str | None, "seconds": float} | None` and `agreement: {"kind": str} | None`; both None for statistics-only actions, when no statistics run is given, or when the statistics run has no action for that day and metric. For agreement, a side's cause is None when it abstained (the action's `abstained`), else its `cause` text.

- [ ] **Step 1: Write the failing tests** in `tests/test_site_airline.py`. A fixture `toy_pair(tmp_path)` makes the paid toy run as `toy_run` does and a model-off run of the same days in `tmp_path / "off"` (create it first; `settings_for(off, drop=drop_north(WED), model_on=False)`).

```python
def test_a_paid_action_carries_the_statistics_answer_for_its_day_and_metric(toy_pair):
    out, off, config = toy_pair
    data = build(out, config, off)
    stats = {(d["day"], a["metric"]): a for d in build(off, config)["days"] for a in d["actions"]}
    paid = [(d["day"], a) for d in data["days"] for a in d["actions"] if a["kind"] == "paid"]
    assert paid
    for day, a in paid:  # Review Focus 4: matched on both day and metric
        s = stats[(day, a["metric"])]
        assert a["statistics"] == {"cause": s["cause"], "owner": s["owner"],
                                   "verdict": s["verdict"], "seconds": s["seconds"]}
        assert a["agreement"]["kind"] in ("agrees", "overrules", "no answer")

def test_no_statistics_run_or_no_match_leaves_the_card_as_today(toy_pair, tmp_path):
    out, off, config = toy_pair
    assert all(a["statistics"] is None and a["agreement"] is None
               for d in build(out, config)["days"] for a in d["actions"])
    # drop the paid day from the statistics run: its paid action has no statistics
    lines = (off / "days.jsonl").read_text(encoding="utf-8").splitlines()
    (off / "days.jsonl").write_text(
        "\n".join(x for x in lines if json.loads(x)["day"] != WED.isoformat()) + "\n", encoding="utf-8")
    day = next(d for d in build(out, config, off)["days"] if d["day"] == WED.isoformat())
    assert all(a["statistics"] is None and a["agreement"] is None for a in day["actions"])
```

If the toy's statistics run has fewer actions than the paid day (an incident rule), assert on the ones it has and ledger a ruling.

- [ ] **Step 2: Run to see them fail**

Run: `uv run pytest tests/test_site_airline.py -q`
Expected: the two new tests FAIL with `KeyError: 'statistics'`.

- [ ] **Step 3: Implement.** In `build`, when `statistics_dir` has `days.jsonl`, index its `_action` results by `(day, metric)` (the day is the `days.jsonl` line's `day`), then for each action of the paid run set `statistics` and `agreement` from the match when the action is paid and a match exists, else None. Keep the existing `statistics: {run, tally}` summary as it is.

- [ ] **Step 4: Run to pass**

Run: `uv run pytest tests/test_site_airline.py -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add scripts/export_airline_data.py tests/test_site_airline.py
git commit -m "feat(export): each paid airline day carries the statistics answer for its day and metric (D-089)"
```

### Task 4: A fresh model-off airline replay, and the airline data re-exported

**Files:**
- Modify: `site/data/airline.json`

**Interfaces:**
- Consumes: Task 3's `build`.
- Produces: the run id of the new model-off run (expected `r004`), used in Task 6's docs.

- [ ] **Step 1: Run the replay** (free, about 90 s, model off; makes a new run id, removes nothing):

Run: `uv run python -m replay --dataset airline --reset --speed 0 --model off`
Expected: `run r004 done; saved under ...`. If the start/end or fault flags of r002 differ from the defaults (check `runs/replay/r002/state.json` settings and `docs/REPLAY_REPORT.md`), pass the same ones so the days and planted faults match; ledger what was passed.

- [ ] **Step 2: Re-export**

Run: `uv run python -m scripts.export_airline_data --run r002 --statistics-run r004`
Expected: `written to ...airline.json: 41 days, 17 paid`.

- [ ] **Step 3: Check the result.** Print, for the 17 paid actions: how many have `statistics` (expected 17; any missing are named in the ledger), the counts of `agrees` / `overrules` / `no answer` (expected 5 "no answer", Sherlog's abstentions), and `statistics.tally` against r001's published one (15 right). A changed tally is shown by the page as it is and logged in Task 6 with the reason (r001 predates D-083 and the F-027 fix).

- [ ] **Step 4: Commit**

```bash
git add site/data/airline.json
git commit -m "data(site): airline statistics from a fresh model-off run (r004) paired with each paid day (D-089)"
```

### Task 5: The pages show the rules first

**Files:**
- Modify: `site/lib/data.ts` (`Replay` type), `site/lib/airline.ts` (`Action` type), `site/lib/format.ts`
- Create: `site/components/RulesCard.tsx`
- Modify: `site/components/ReplayPage.tsx`, `site/components/Verdict.tsx`, `site/components/airline/ActionCard.tsx`
- Test: `tests/test_site_text.py` (existing), the site build

**Interfaces:**
- Consumes: Task 2's replay keys and Task 3's action keys.
- Produces:
  - `Replay.rules: { cause_type: string | null; label: string; segment: string | null; owner: string | null; seconds: number | null }`, `Replay.agreement: { kind: "agrees" | "overrules" | "no answer"; text: string }`, `Replay.seconds: number | null`.
  - `Action.statistics: { cause: string; owner: string | null; verdict: Verdict | null; seconds: number } | null`, `Action.agreement: { kind: "agrees" | "overrules" | "no answer" } | null`.
  - `secs(x: number) => string` in `format.ts`: `${Math.round(x)} s`.
  - `RulesCard({ r }: { r: Replay })`.

- [ ] **Step 1: Types and `secs`.** Add the fields above; add `secs` with a one-line doc comment like its neighbours.

- [ ] **Step 2: `RulesCard`.** A static card (no motion, no client code), styled like the verdict's "Routed to" card (`rounded-lg border border-border bg-card p-5`). Small mono label `The rules, in {secs(seconds)}` (just `The rules` when `seconds` is null); the rules' `label`, then `segment` if any, then `→ {owner}` or "No owner named"; one muted line: "Sherlog's statistics and rules alone, no model: the same code as the scoreboard's Rules only row. Sherlog's investigation starts from this answer." Place it in `ReplayPage` inside the "replay" section, above the graph/log grid (`mb-10`).

- [ ] **Step 3: The verdict line.** In `Verdict`, under the headline paragraph, one line: `Sherlog's report, {secs(r.seconds)} in all: {r.agreement.text}.` (`Sherlog's report: {text}.` when `seconds` is null), the kind in `text-primary` font-semibold for "overrules", muted otherwise.

- [ ] **Step 4: The airline card.** In `ActionCard`, when `a.statistics` is set, a block before the "Why:" line: mono label `Statistics alone · {secs(s.seconds)}`, then `{capital(s.cause)}{s.owner ? ` → ${s.owner}` : ""}` and, if `s.verdict`, `· {SCORE[s.verdict]}`. After the h3, when `a.agreement` is set, one line from a map: agrees → "Sherlog agrees with the statistics alone", overrules → "Sherlog overrules the statistics alone", no answer → "Sherlog gave no answer, so the statistics' answer stands alone".

- [ ] **Step 5: Check the text rule and build**

Run: `uv run pytest tests/test_site_text.py -q` then `cd site && npm run build`
Expected: pass; build succeeds with no type errors.

- [ ] **Step 6: Browser check.** Start the "site-static" preview (port 4000, serves `site/out`). On `/` and each `/replay/<slug>`: the rules card shows above the graph with its time; the verdict line shows the agreement. On `/airline`, open the four story days: the statistics block and the agreement line show on paid cards and not on statistics-only cards. With reduced motion emulated, nothing new moves and the card is present at load. Read the console for errors. Screenshot the home page and the airline 13 December card. Then an `impeccable` critique of the two new blocks against the site's design system (CLAUDE.md); fix what it finds that is material, ledger the rest.

- [ ] **Step 7: Commit**

```bash
git add site/lib site/components
git commit -m "feat(site): the rules' answer first on each story and each paid airline day (D-089)"
```

### Task 6: Docs, and the whole suite

**Files:**
- Modify: `docs/GATES.md` (Gate 60), `docs/BUILD_LOG.md`, `README.md` (the site paragraph, line ~15), `docs/REPLAY_REPORT.md` only if it names r001 as the site's statistics run

**Interfaces:**
- Consumes: the numbers from Tasks 2 and 4 (agreement kinds, times, the new tally, run id).

- [ ] **Step 1: GATES Gate 60 — Rules first on the site (D-089):** what it does, file by file, a worked example (one story: the rules' answer, its time, Sherlog's, the agreement, taken from `replays.json`), and the calls made (the spec's three, plus any ledger rulings).

- [ ] **Step 2: BUILD_LOG.** A dated note: what shipped; the four stories' agreement kinds and times; the airline counts (agrees / overrules / no answer) and the statistics tally from r004 against r001's 15 right, with the reason if it moved; that the story logs' timings changed because the D-087 re-check rewrote those runs' traces (texts and answers unchanged).

- [ ] **Step 3: README.** Extend the site sentence: each story and each paid airline day now shows the rules' answer first, then Sherlog's, and whether Sherlog agrees.

- [ ] **Step 4: The whole suite and lint**

Run: `uv run pytest -q` and `uv run ruff check . && uv run ruff format --check .`
Expected: all pass (1212 before this plan, plus the new tests).

- [ ] **Step 5: Commit**

```bash
git add docs/GATES.md docs/BUILD_LOG.md README.md
git commit -m "docs: Gate 60, build log and README for rules first on the site (D-089)"
```
