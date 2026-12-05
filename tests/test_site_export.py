"""The website's data exporter (D-078): every number the site shows is written here, from
saved run files, result reports and docs/FAILURES.md. Fixtures are built in the test; the
only database is the toy one."""

import json
import re
from datetime import date
from types import SimpleNamespace

import duckdb
import pytest

import scripts.export_site_data as export
from agent.paths import repo_root
from agent.record import Alert, Answer, Investigation, Pair
from scripts.export_site_data import (
    RULE_STAGES,
    STORIES,
    _scoreboard,
    agreement,
    agreement_kind,
    check_chosen,
    fully_right,
    log_lines,
    main,
    parse_credits,
    parse_failures,
    parse_md_table,
    put_back_reason,
    rules_answer,
    suspects,
    trace_seconds,
    weekly_window,
)
from tests import toy

MODEL_NOTE = "The category moved 12.3% so the model typed this note"


def _restore(
    verdict: str, restored_change: float, label: str, share: float, rest_change: float
) -> dict:
    return {
        "label": label,
        "queries": [],
        "function": "agent.restore.restore",
        "result": {
            "observed": 946.0,
            "baseline": 1796.0,
            "restored_change": restored_change,
            "verdict": verdict,
            "share": share,
            "rest_change": rest_change,
        },
    }


def _inv() -> dict:
    evidence = {
        "ev-1": {"label": "orders: daily values in the alert week", "function": None},
        "ev-2": {"label": "bed_bath_table: weekly history", "function": None},
        "ev-10": _restore("explains_part", -0.017, "put back credit_card", 0.966, -0.547),
        "ev-13": _restore("does_not_explain", -0.459, "put back bed_bath_table", 0.077, -0.492),
    }
    return {
        "alert": {"metric": "orders", "week_start": "2018-05-21"},
        "baseline": {"value": 946.0, "baseline": 1796.0, "change": -0.473, "status": "moved"},
        "changes": [
            {
                "id": "CHG-0116",
                "summary": "Refreshed product photos for bed bath table listings",
                "team": "category-management",
            }
        ],
        "checks": [{"check": "pipeline_log", "passed": True}, {"check": "rows", "passed": True}],
        "reconcile": {"dashboard": "orders_weekly", "mismatch": False},
        "scan": {"findings": [{"flagged": True}, {"flagged": False}]},
        "hypotheses": [
            {
                "id": "h1",
                "cause_type": "external_event",
                "cause_id": "truckers_strike",
                "source": None,
                "label": "supported",
                "cites": ["ev-10"],
                "rule_note": None,
            },
            {
                "id": "h2",
                "cause_type": "internal_business_change",
                "cause_id": "unknown",
                "source": "CHG-0116",
                "label": "ruled_out",
                "cites": ["ev-2", "ev-13"],
                "rule_note": MODEL_NOTE,
            },
            {
                "id": "c1",
                "cause_type": "no_real_change",
                "cause_id": "unknown",
                "source": None,
                "label": "unclear",
                "cites": [],
                "rule_note": "the total moved outside its band",
            },
        ],
        "evidence": evidence,
        "tool_calls": [
            {"step": 1, "tool": "timing", "evidence_id": "ev-1", "phase": "loop"},
            {"step": 2, "tool": "segment_history", "evidence_id": "ev-2", "phase": "loop"},
            {"step": 3, "tool": "put_it_back", "evidence_id": "ev-10", "phase": "loop"},
            {"step": 0, "tool": "put_it_back", "evidence_id": "ev-13", "phase": "verify"},
        ],
        "loop_steps": 3,
        "adjudication": {"rerun": {"ev-10": True, "ev-13": True}, "validity": 1.0},
        "routing": {"owners": ["commercial-analytics"], "reason": "a calendar event"},
    }


CAUSES = {"truckers_strike": "the real truckers' strike in Brazil from 21 May 2018"}


def _trace() -> list[dict]:
    def line(node, ms, hyps=0, calls=0):
        return {"node": node, "ms": ms, "summary": {"hypotheses": hyps, "tool_calls": calls}}

    return [
        line("baseline", 2689.4),
        line("validate", 6004.4),
        line("hypothesize", 13.0, hyps=2),
        line("test_loop", 64762.0, hyps=2, calls=3),
        line("verify", 14362.0, hyps=3, calls=4),
        line("adjudicate", 29776.0, hyps=3, calls=4),
        line("approve", 0.0, hyps=3, calls=4),
    ]


def test_suspects_strike_code_checks_then_hypotheses():
    inv = _inv()
    out = suspects(inv, inv["evidence"], causes=CAUSES)

    assert [(s["by"], s["kind"], s["state"]) for s in out] == [
        ("code", "check", "struck"),
        ("code", "check", "struck"),
        ("agent", "hypothesis", "struck"),
        ("code", "hypothesis", "open"),  # c1 is made by code (agent/verify.py), not the agent
        ("agent", "hypothesis", "supported"),
    ]
    assert [s.get("id") for s in out][2:] == ["h2", "c1", "h1"]
    assert "2 data checks passed" in out[0]["reason"]
    assert "orders_weekly" in out[1]["reason"]
    # h2: the reason is code's put-it-back result (ev-13), not the model's note
    assert "Refreshed product photos" in out[2]["title"]
    assert "-45.9%" in out[2]["reason"]
    assert "does not explain" in out[2]["reason"]
    assert out[3]["title"] == "No real change"
    assert "truckers' strike" in out[4]["title"]
    assert "-1.7%" in out[4]["reason"]
    assert "explains part" in out[4]["reason"]  # code's own verdict, not a confirmation


def test_a_put_back_test_carries_its_queries_and_rows():  # D-094
    inv = _inv()
    part = "SELECT week_start, SUM(x) AS num, NULL AS den FROM t WHERE c = 'a' GROUP BY 1"
    whole = "SELECT week_start, SUM(x) AS num, NULL AS den FROM t GROUP BY 1"
    many = [[f"2018-01-{d:02d}", float(d), None] for d in range(1, 15)]
    inv["evidence"]["ev-13"] |= {
        "queries": [part, whole],
        "rows": [[["2018-05-14", 10.5, None]], many],
    }
    out = {s["id"]: s for s in suspects(inv, inv["evidence"], causes=CAUSES)}
    ev = out["h2"]["evidence"]
    assert (ev["id"], ev["label"]) == ("ev-13", "put back bed_bath_table")
    assert ev["function"] == "agent.restore.restore"
    assert ev["queries"][0] == {
        "sql": part,  # as it ran, not reformatted
        "columns": ["week_start", "num", "den"],
        "rows": [["2018-05-14", 10.5, None]],
        "more": 0,
    }
    assert len(ev["queries"][1]["rows"]) == 12 and ev["queries"][1]["more"] == 2
    assert ev["result"] == {
        "observed": 946.0,
        "restored": None,
        "baseline": 1796.0,
        "restored_change": -0.459,
    }
    # a test saved without its queries has nothing to show; neither have code's two checks
    assert out["h1"]["evidence"] is None and out["pipeline"]["evidence"] is None


def test_a_struck_hypothesis_never_shows_the_models_note():
    inv = _inv()
    out = suspects(inv, inv["evidence"], causes=CAUSES)

    assert MODEL_NOTE not in json.dumps(out)


def _data_bug_inv() -> dict:
    """A unit jump: two checks failed on order_items, and a segment also passed its test."""
    inv = _inv()
    inv["checks"] = [
        {"check": "pipeline_log", "table": "order_items", "passed": True},
        {"check": "units", "table": "order_items", "passed": False},
        {"check": "precision", "table": "order_items", "passed": False},
    ]
    inv["answer"] = {"cause_type": "pipeline_data_bug"}
    inv["evidence"]["ev-20"] = {
        "label": "order_items: data checks",
        "function": None,
        "result": {
            "checks": [
                {"check": "pipeline_log", "passed": True},
                {"check": "units", "passed": False},
                {"check": "precision", "passed": False},
            ]
        },
    }
    bug, segment, quiet = (dict(inv["hypotheses"][i]) for i in (0, 1, 2))
    bug |= {"cause_type": "pipeline_data_bug", "object": "order_items", "cites": ["ev-20"]}
    segment |= {
        "id": "c1",
        "source": None,
        "label": "supported",
        "cites": ["ev-10"],
        "pairs": [{"dimension": "seller_state", "segment": "SP"}],
        "rule_note": None,
    }
    inv["hypotheses"] = [bug, segment, quiet | {"id": "c2"}]
    return inv


def test_a_passing_theory_that_is_not_the_answer_is_shown_as_that():
    inv = _data_bug_inv()
    out = suspects(inv, inv["evidence"], causes=CAUSES)

    assert [(s["id"], s["state"]) for s in out] == [
        ("dashboard", "struck"),
        ("c2", "open"),
        ("c1", "passed"),  # its test passed, but the answer is a data bug
        ("pipeline", "supported"),
        ("h1", "supported"),
    ]
    by_id = {s["id"]: s for s in out}
    assert by_id["pipeline"]["reason"] == "2 of 3 data checks failed: units and precision"
    assert "seller_state = SP" in by_id["c1"]["title"]


def test_the_reason_for_a_data_bug_is_the_checks_it_cites():
    inv = _data_bug_inv()
    h1 = next(s for s in suspects(inv, inv["evidence"], causes=CAUSES) if s["id"] == "h1")
    assert h1["reason"] == "2 of 3 data checks on order_items failed: units and precision"

    for check in inv["evidence"]["ev-20"]["result"]["checks"]:
        check["passed"] = True
    h1 = next(s for s in suspects(inv, inv["evidence"], causes=CAUSES) if s["id"] == "h1")
    assert h1["reason"] == "all 3 data checks on order_items passed"


def test_the_reason_for_a_definition_change_is_the_new_version():
    inv = _inv()
    inv["answer"] = {"cause_type": "definition_change"}
    inv["evidence"]["ev-21"] = {
        "label": "revenue: definition versions (config)",
        "function": None,
        "result": {
            "metric": "revenue",
            "current_version": 2,
            "versions": [{"version": 2, "valid_from": "2018-08-13"}],
        },
    }
    inv["hypotheses"][0] |= {"cause_type": "definition_change", "cites": ["ev-21"]}
    h1 = next(s for s in suspects(inv, inv["evidence"], causes=CAUSES) if s["id"] == "h1")
    assert h1["reason"] == "version 2 of revenue took effect on 2018-08-13"


def test_no_real_change_says_whether_the_total_left_its_band():
    inv = _inv()
    inv["baseline"]["status"] = "no_real_change"
    c1 = next(s for s in suspects(inv, inv["evidence"], causes=CAUSES) if s["id"] == "c1")
    assert c1["reason"] == (
        "left open: the total moved -47.3%, inside its normal band, but a segment was flagged"
    )


def test_an_unknown_cause_is_named_by_its_segments_or_object_not_the_evals_words():
    inv = _data_bug_inv()
    causes = CAUSES | {"unknown": "a planted business change with no supporting document"}
    inv["hypotheses"][0] |= {"cause_id": "unknown", "source": None}
    by_id = {s["id"]: s["title"] for s in suspects(inv, inv["evidence"], causes=causes)}
    assert by_id["h1"] == "Pipeline / data bug: order_items"
    assert by_id["c1"] == "Internal business change: seller_state = SP"


def test_a_tiny_share_is_not_rounded_to_nothing():
    test = {"verdict": "does_not_explain", "restored_change": -0.408, "share": 0.00175}
    assert "usually hold 0.2% of revenue" in put_back_reason(test, "revenue")


def _scored(cause=True, where=True, owner=True, confidence="high"):
    return SimpleNamespace(cause_type_ok=cause, where_top1=where, owner_ok=owner), confidence


def test_fully_right_needs_every_run_right_and_sure():
    runs = {
        "a": [_scored(), _scored(), _scored()],
        "b": [_scored(), _scored(cause=False), _scored()],
        "c": [_scored(), _scored(confidence="low"), _scored()],
        "d": [_scored(owner=False)] * 3,
        "e": [_scored(where=False)] * 3,
    }
    assert fully_right(runs) == {"a"}


def test_a_story_outside_the_fully_right_set_stops_the_export(capsys):
    with pytest.raises(SystemExit) as stop:
        check_chosen(STORIES, {s.case for s in STORIES[1:]})
    assert stop.value.code == 2
    assert STORIES[0].case in capsys.readouterr().err
    check_chosen(STORIES, {s.case for s in STORIES})


def test_the_stories_are_the_four_decided():  # D-081
    assert [(s.slug, s.case) for s in STORIES] == [
        ("strike", "real-002"),
        ("promotion", "dev-076"),
        ("unit-jump", "dev-018"),
        ("currency", "dev-026"),
    ]


def test_log_lines_follow_the_trace_and_name_the_rule_out_by_effect():
    inv = _inv()
    trace = _trace()
    out = log_lines(inv, trace)

    stages = [x for x in out if x["kind"] == "stage"]
    assert [x["ms"] for x in stages] == [t["ms"] for t in trace]

    # one call line per test-loop tool call, right after the test loop's stage line
    loop_at = next(i for i, x in enumerate(out) if x["ms"] == 64762.0)
    after = out[loop_at + 1 :]
    calls = [x for x in after[: next(i for i, x in enumerate(after) if x["kind"] != "call")]]
    assert len(calls) == 3
    assert calls[2]["text"].startswith("put_it_back")

    notes = [x for x in out if x["kind"] == "note"]
    assert len(notes) == 1
    assert "h2" in notes[0]["text"]
    assert "test loop" in notes[0]["text"]
    assert "step" not in notes[0]["text"].lower()

    texts = [x["text"] for x in stages]
    assert "code tested the theories and added 1 of its own" in texts
    # the adjudicator re-runs only what the supported cause cites (agent/adjudicate.py)
    assert "re-ran every query the supported cause cites: 2 of 2 gave the same result" in texts


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (
            {"verdict": "explains", "restored_change": -0.004, "share": 0.4, "rest_change": 0.01},
            ["hold 40% of orders", "-0.4%", "code's verdict: explains it"],
        ),
        (
            {
                "verdict": "explains_part",
                "restored_change": -0.017,
                "share": 0.966,
                "rest_change": -0.547,
            },
            ["hold 97% of orders", "-1.7%", "explains part", "the rest fell -54.7% too"],
        ),
        (
            {
                "verdict": "does_not_explain",
                "restored_change": -0.459,
                "share": 0.077,
                "rest_change": -0.492,
            },
            ["hold 8% of orders", "-45.9%", "does not explain it"],
        ),
        (
            {
                "verdict": "cannot_run",
                "restored_change": None,
                "share": None,
                "rest_change": None,
                "reason": "no rows for that segment",
            },
            ["could not run", "no rows for that segment"],
        ),
    ],
    ids=["explains", "explains_part", "does_not_explain", "cannot_run"],
)
def test_put_back_reason_states_codes_verdict(result, expected):
    text = put_back_reason(result, "orders")
    for part in expected:
        assert part in text


SAMPLE_REPORT = """# Eval: olist, heldout cases

| row | cases | cause | $ / investigation |
|---|---|---|---|
| b1plus | 40 | 0.85 [0.72, 0.95] | 0.0000 |
| agent | 40 | 0.86 [0.75, 0.95] | 0.0070 |

**Error kinds and triage**:

| row | triage: is the number wrong? | false alarms |
|---|---|---|
| agent | 0.96 [0.89, 1.00] (40) | 0.33 [0.00, 0.67] (6) |
"""


def test_parse_md_table_reads_the_held_out_report():
    rows = parse_md_table(SAMPLE_REPORT, "row")

    assert [r["row"] for r in rows] == ["b1plus", "agent"]
    assert rows[1]["cause"] == "0.86 [0.75, 0.95]"
    assert rows[1]["$ / investigation"] == "0.0070"

    triage = parse_md_table(SAMPLE_REPORT, "row | triage")
    assert triage == [
        {
            "row": "agent",
            "triage: is the number wrong?": "0.96 [0.89, 1.00] (40)",
            "false alarms": "0.33 [0.00, 0.67] (6)",
        }
    ]


SAMPLE_FAILURES = """# FAILURES.md

## Template

### F-000 Short name
- **Date:**
- **What broke:**

### F-001 The band is blind
- **Date:** 2026-11-29 (Week 1)
- **What broke:** the band learns events.
  - It misses the strike.
- **How it was found:** the backtest.
- **Fix:** none in Week 1.
- **Before / after:** before 12.5%; after: to be measured.
- **What it taught me:** robust is not episode-proof.

### F-002 A mix shift is invisible
- **Date:** 2026-11-29
- **What broke:** cannot be planted.
- **Fix tried:** D-025.
- **Before / after (`a.md` -> `b.md`, $0.66):**
  - misses went 3 -> 0.

**F-001 update (Task 15).** All eight misses are this failure.
Before: 7 of 15.

### F-003 Labels nobody could see
- **Date:** 2026-11-30
- **What broke:** unobservable labels.
- **F-001 after (week 3, D-044):** the band now leaves events out.
  - false alarms fell.
- **F-001, F-002 after (re-run):** both re-run.
- **What it changes in earlier claims:** an earlier line was wrong.
"""


def test_parse_failures_attaches_updates():
    out = parse_failures(SAMPLE_FAILURES)

    assert [f["id"] for f in out] == ["F-003", "F-002", "F-001"]  # newest first, no template
    f1 = out[2]
    assert f1["title"] == "The band is blind"
    assert f1["what_broke"] == "the band learns events.\n- It misses the strike."
    assert f1["taught"] == "robust is not episode-proof."
    assert f1["updates"] == [
        {
            "label": "F-001 update (Task 15)",
            "text": "All eight misses are this failure. Before: 7 of 15.",
        },
        {
            "label": "F-001 after (week 3, D-044)",
            "text": "the band now leaves events out.\n- false alarms fell.",
        },
        {"label": "F-001, F-002 after (re-run)", "text": "both re-run."},
    ]
    f2 = out[1]
    assert "how_found" not in f2  # a field the entry lacks is left out, not filled in
    assert f2["updates"] == [{"label": "F-001, F-002 after (re-run)", "text": "both re-run."}]
    f3 = out[0]
    assert f3["extras"] == [
        {"label": "What it changes in earlier claims", "text": "an earlier line was wrong."}
    ]
    assert "updates" not in f3
    assert f2["fix"] == "D-025."  # a qualified field name is still read
    assert f2["before_after"] == "- misses went 3 -> 0."
    assert f2["labels"] == {
        "fix": "Fix tried",
        "before_after": "Before / after (`a.md` -> `b.md`, $0.66)",
    }
    assert "labels" not in f1  # plain field names need no label


def test_weekly_window_on_toy(toy_db, toy_config):
    with duckdb.connect(str(toy_db), read_only=True) as con:
        middle = weekly_window(con, toy_config, "sales", toy.WEEK25, before=20, after=4)
        late = weekly_window(con, toy_config, "sales", date(2024, 7, 8), before=20, after=4)
        early = weekly_window(con, toy_config, "sales", date(2024, 2, 5), before=20, after=4)

    assert len(middle) == 25
    assert middle[0]["week"] == "2024-02-05"
    assert middle[-1]["week"] == "2024-07-22"
    assert all(isinstance(x["value"], float) for x in middle)
    assert late[-1]["week"] == "2024-07-22"  # the toy data ends there: clipped
    assert early[0]["week"] == "2024-01-01"  # the toy data starts there: clipped


def test_a_missing_input_names_the_file(tmp_path, capsys):
    missing = tmp_path / "nope" / "real-002_agent_r0.json"
    with pytest.raises(SystemExit) as stop:
        main(["--runs-dir", str(missing.parent), "--out", str(tmp_path / "out")])

    assert stop.value.code == 2
    assert str(missing) in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


SAMPLE_LICENSES = """# Data licenses

- **Olist Brazilian E-Commerce Public Dataset** — by Olist, via Kaggle.
  License: CC BY-NC-SA 4.0 (attribution, non-commercial, share-alike).
  Files derived from it are shared under the same license.
- **UCI Online Retail** — UCI Machine Learning Repository, dataset 352, donated by
  Daqing Chen. License: CC BY 4.0.
"""


def test_parse_credits_reads_the_licence_file():
    assert parse_credits(SAMPLE_LICENSES) == [
        {"name": "Olist Brazilian E-Commerce Public Dataset", "licence": "CC BY-NC-SA 4.0"},
        {"name": "UCI Online Retail", "licence": "CC BY 4.0"},
    ]


def test_scoreboard_reads_the_committed_reports():
    s = _scoreboard()

    assert [r["row"] for r in s["rows"]] == [
        "agent",
        "cascade",
        "b1plus",
        "b1plus_lead",
        "b0",
        "adtributor",
    ]
    agent = s["rows"][0]
    assert agent["cause"]["mean"] == 0.86
    assert agent["validity"]["mean"] == 1.0
    assert s["rows"][2]["validity"] is None  # B1+ has no cited queries to re-run
    assert s["target"] == {"value": 0.15, "source": "docs/DECISIONS.md"}  # D-059, D-085


def test_every_bullet_of_the_real_failure_log_lands_somewhere():
    """No field of docs/FAILURES.md is dropped: each top-level `- **Name:**` bullet becomes a
    known field, an update on the entry it names, or a labelled extra."""
    text = (repo_root() / "docs" / "FAILURES.md").read_text(encoding="utf-8")
    body = text[text.index("### F-001") :]
    names = re.findall(r"(?m)^- \*\*([^*]+?):\*\*", body)
    dumped = json.dumps(parse_failures(text), ensure_ascii=False)
    known = (
        "Date",
        "What broke",
        "How it was found",
        "Root cause",
        "Fix",
        "Before / after",
        "What it taught me",
    )
    missing = [n for n in names if not n.startswith(known) and json.dumps(n)[1:-1] not in dumped]
    assert missing == []


def _write_runs(folder, first_run: str) -> None:
    folder.mkdir(parents=True)
    (folder / "real-002_agent_r0.json").write_text(first_run, encoding="utf-8")
    for i in (1, 2):
        (folder / f"real-002_agent_r{i}.json").write_text("{}", encoding="utf-8")
    (folder / "traces").mkdir()
    (folder / "traces" / "real-002_agent_r0.jsonl").write_text("", encoding="utf-8")


def test_a_malformed_run_file_exits_naming_it(tmp_path, capsys):
    _write_runs(tmp_path / "runs", '{"broken":')
    run = tmp_path / "runs" / "real-002_agent_r0.json"
    with pytest.raises(SystemExit) as stop:
        main(["--runs-dir", str(run.parent), "--out", str(tmp_path / "out")])

    assert stop.value.code == 2
    assert str(run) in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_report_missing_its_table_exits_naming_it(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "heldout_olist.md"
    bad.write_text("# Eval: olist, heldout cases\n\nno table here\n", encoding="utf-8")
    monkeypatch.setattr(export, "HELDOUT", bad)
    with pytest.raises(SystemExit) as stop:
        _scoreboard()

    assert stop.value.code == 2
    assert str(bad) in capsys.readouterr().err


# The keys site/lib/data.ts reads; a page would render blanks if one went missing.
REPLAY_KEYS = {
    "source": {
        "case",
        "split",
        "run_file",
        "trace_file",
        "run_index",
        "runs_total",
        "runs_agreeing",
        "runs_confidence",
    },
    "alert": {"dataset", "metric", "week"},
    "verdict": {
        "cause_type",
        "number",
        "label",
        "text",
        "owners",
        "routing_reason",
        "confidence",
    },
    "counts": {"checks", "checks_passed", "tool_calls", "loop_steps"},
    "series_weeks": {"before", "after"},
    "rules": {"cause_type", "label", "segment", "owner", "seconds"},  # D-089
    "agreement": {"kind", "text"},
}
REPLAY_TOP = {
    "change",
    "value",
    "baseline",
    "baseline_weeks",
    "series",
    "log",
    "suspects",
    "message",
    "slug",
    "name",
    "real",
    "times",
    "event",
    "seconds",
    *REPLAY_KEYS,
}
SCORE_TOP = {"target", "cases", "rows", "paired", "kinds", "transfer", "latency", "sources"}
ROW_KEYS = {
    "row",
    "label",
    "what",
    "cause",
    "where",
    "owner",
    "triage",
    "usd",
    "validity",
    "blind",
    "source",
}


def test_site_data_has_every_key_the_pages_read():
    data = repo_root() / "site" / "data"
    page = json.loads((data / "replays.json").read_text(encoding="utf-8"))
    assert {"right", "total", "split", "runs"} == page["chosen"].keys()
    assert all({"name", "licence"} <= c.keys() for c in page["credits"])
    assert [r["slug"] for r in page["replays"]] == [s.slug for s in STORIES]
    for replay in page["replays"]:
        assert REPLAY_TOP <= replay.keys()
        for key, inner in REPLAY_KEYS.items():
            assert inner <= replay[key].keys(), key
        assert all({"kind", "text", "ms"} <= x.keys() for x in replay["log"])
        suspect_keys = {"id", "title", "by", "kind", "state", "reason", "evidence"}
        assert all(suspect_keys <= x.keys() for x in replay["suspects"])
        assert (replay["event"] is not None) == replay["real"]
        assert replay["verdict"]["confidence"] == "high"
        assert replay["source"]["runs_agreeing"] == replay["source"]["runs_total"]
        assert any(p["week"] == replay["alert"]["week"] for p in replay["series"])
        assert replay["agreement"]["kind"] in ("agrees", "overrules", "no answer")
        assert replay["rules"]["seconds"] is None or (
            replay["seconds"] is None or replay["rules"]["seconds"] < replay["seconds"]
        )
    score = json.loads((data / "scoreboard.json").read_text(encoding="utf-8"))
    assert SCORE_TOP <= score.keys()
    assert all(ROW_KEYS <= r.keys() for r in score["rows"])
    failures = json.loads((data / "failures.json").read_text(encoding="utf-8"))
    assert all({"id", "title"} <= f.keys() for f in failures)
    assert all({"label", "text"} <= u.keys() for f in failures for u in f.get("updates", []))


def test_the_site_names_methods_in_plain_words_and_shows_no_codes():  # D-085
    s = export._scoreboard()
    labels = {r["row"]: r["label"] for r in s["rows"]}
    assert labels["agent"] == "Sherlog"
    assert labels["b1plus"] == "Rules only"
    assert labels["b0"] == "Single prompt"
    shown = json.dumps(s)
    assert not re.search(r"\bD-\d{3}\b|\bB1\+|\bB0\b", shown), "a code reached the site"


def test_v2_reads_the_committed_report():  # D-086
    v2 = export._v2()
    assert [r["row"] for r in v2["rows"]][:4] == ["agent", "cascade", "b1plus", "b0"]
    agent = v2["rows"][0]
    assert agent["label"] == "Sherlog" and agent["owner"]["mean"] == 0.65
    assert agent["earned"]["mean"] == 0.39 and agent["lucky"]["mean"] == 0.16
    assert v2["rows"][2]["earned"] is None  # rules run no put-it-back test
    assert v2["owner_diff"] == {"mean": 0.2, "low": 0.08, "high": 0.34}
    assert v2["target"] == {"value": 0.10, "source": "docs/DECISIONS.md"}
    assert v2["met"] is True and v2["guard_met"] is True
    assert [f["family"] for f in v2["families"]] == [
        "decoy note",
        "quiet week, loud note",
        "the note explains it",
        "which segment",
    ]
    assert v2["split"]["noticed"] == {"cases": 21, "mean": 0.24, "low": 0.06, "high": 0.43}
    assert v2["by_top_segment"] == {"owner": 0.53, "mean": 0.08, "low": -0.04, "high": 0.23}
    assert v2["cases"] == 40
    assert v2["flaw"] == "F-029"
    # the final review: the split again by the report's top segment, and a named wrong cause
    assert v2["split_top_segment"]["noticed"] == {
        "cases": 21,
        "mean": 0.03,
        "low": -0.17,
        "high": 0.22,
    }
    assert v2["named_wrong"] == {
        "agent": 0.21,
        "b1plus": 0.14,
        "mean": 0.07,
        "low": -0.14,
        "high": 0.26,
    }


def test_v2_has_the_free_sql_row_and_its_reading():  # D-088
    v2 = export._v2()
    assert [r["row"] for r in v2["rows"]] == ["agent", "cascade", "b1plus", "b0", "free_sql"]
    plain = v2["rows"][-1]
    assert plain["label"] == "Plain SQL agent"
    assert plain["where"]["mean"] == 0.72 and plain["owner"]["mean"] == 0.72
    assert plain["earned"] is None and plain["misled"]["mean"] == 0.76
    fs = v2["free_sql"]
    assert fs["reading"] == "loss"
    assert fs["vs_agent"]["where"] == {"mean": 0.23, "low": 0.01, "high": 0.43}
    assert fs["vs_agent"]["owner"] == {"mean": 0.07, "low": -0.12, "high": 0.26}
    assert fs["named_wrong"] == {"free_sql": 0.76, "agent": 0.21, "b1plus": 0.14}
    assert fs["validity"] == 0.78
    assert "v2_free_sql.md" in v2["sources"]
    assert all(f["owner"]["free_sql"] is not None for f in v2["families"])


# D-089: the rules' answer first, both times from the saved trace, and the agreement


def _inv_with_answer(cause_type, pairs, owners) -> Investigation:
    return Investigation(
        dataset="olist",
        alert=Alert(metric="orders", week_start=date(2018, 5, 21)),
        answer=Answer(
            cause_type=cause_type,
            object=None,
            pairs=[Pair(dimension=d, segment=s) for d, s in pairs],
            cause_id=None,
            mechanism=None,
            owners=owners,
            confidence=None,
            text=None,
        ),
    )


def test_rule_stages_are_the_rules_own_stages():
    from agent.runner import STAGES

    assert RULE_STAGES == tuple(f.__name__.removesuffix("_stage") for f in STAGES)


def test_rules_answer_names_type_first_segment_and_first_owner():
    inv = _inv_with_answer("external_event", [("state", "SP"), ("state", "RJ")], ["growth", "ops"])
    assert rules_answer(inv) == {
        "cause_type": "external_event",
        "label": "External event",
        "segment": "state = SP",
        "owner": "growth",
    }


def test_rules_that_abstain_say_no_cause_named():  # Review Focus 1
    assert rules_answer(_inv_with_answer(None, [], [])) == {
        "cause_type": None,
        "label": "No cause named",
        "segment": None,
        "owner": None,
    }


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
    no_ms = [{**x, "ms": None} if x["node"] == "scan" else x for x in TRACE]
    assert trace_seconds(no_ms) is None
    assert trace_seconds(no_ms, RULE_STAGES) is None


def test_a_cache_served_stage_has_no_real_time():  # Review Focus 3
    cached = [{**x, "usage": {"cached": True}} if x["node"] == "test_loop" else x for x in TRACE]
    assert trace_seconds(cached) is None
    assert trace_seconds(cached, RULE_STAGES) == 9.0


def test_a_model_stage_too_fast_for_a_live_call_has_no_real_time():  # final review, finding 1
    # the trace never records the cache flag (agent/graph.py sums usage without it): a stage
    # that wrote model output in a few ms was served from the disk cache
    replayed = [
        {**x, "ms": 4.0, "usage": {"output_tokens": 1759, "cached": False}}
        if x["node"] == "hypothesize"
        else x
        for x in TRACE
    ]
    assert trace_seconds(replayed) is None
    assert trace_seconds(replayed, RULE_STAGES) == 9.0
    live = [
        {**x, "usage": {"output_tokens": 900, "cached": False}} if x["node"] == "test_loop" else x
        for x in TRACE
    ]
    assert trace_seconds(live) == 14.5


def test_agreement_kinds():
    assert agreement_kind("external_event", "growth", "external_event", "growth") == "agrees"
    assert agreement_kind("no_real_change", None, "external_event", "growth") == "overrules"
    assert agreement_kind(None, None, "external_event", "growth") == "overrules"
    assert agreement_kind("external_event", "growth", None, None) == "no answer"


def test_agreement_compares_first_owners_and_says_what_changed():  # Review Focus 5
    rules = {"cause_type": "external_event", "label": "External event", "owner": "growth"}
    same = {"cause_type": "external_event", "label": "External event", "owners": ["growth", "ops"]}
    assert agreement(rules, same) == {"kind": "agrees", "text": "agrees with the rules"}
    other = {
        "cause_type": "pipeline_data_bug",
        "label": "Pipeline / data bug",
        "owners": ["data-eng"],
    }
    assert agreement(rules, other)["text"] == (
        "overrules the rules: they said External event, growth; "
        "Sherlog says Pipeline / data bug, data-eng"
    )
    no_owner = {**rules, "cause_type": "no_real_change", "label": "No real change", "owner": None}
    assert agreement(no_owner, other)["text"] == (
        "overrules the rules: they said No real change; Sherlog says Pipeline / data bug, data-eng"
    )
    none = {"cause_type": None, "label": "", "owners": []}
    assert agreement(rules, none) == {
        "kind": "no answer",
        "text": "declined to name a cause",
    }


def test_v3_reads_the_committed_report():  # D-091
    v3 = export._v3()
    assert v3["reading"] == "scan beats pick" and v3["cases"] == 40
    assert v3["primary"] == {"mean": -0.36, "low": -0.53, "high": -0.21, "n": 32}
    assert v3["target"] == {"value": 0.10, "source": "docs/DECISIONS.md"}
    assert v3["hand_guard"] == {"mean": -0.29, "low": -0.54, "high": -0.08, "n": 8, "met": False}
    assert v3["quiet_guard"] == {"pick": 0.25, "scan": 0.25, "met": True}
    rows = {r["row"]: r for r in v3["rows"]}
    assert list(rows) == ["b1plus_scan", "b1plus_pick", "b1plus", "agent_pick"]
    assert (
        rows["b1plus_scan"]["where"]["mean"] == 0.68
        and rows["b1plus_scan"]["owner"]["mean"] == 0.68
    )
    assert rows["b1plus_pick"]["where"]["mean"] == 0.38 and rows["b1plus"]["where"]["mean"] == 0.33
    assert rows["agent_pick"]["reported_only"] and not rows["b1plus_pick"]["reported_only"]
    assert all(r["label"] and r["note"] for r in rows.values())
    assert v3["held"] == {"runs": 37, "of": 96} and v3["fallbacks"] == {"runs": 0, "of": 120}
    assert v3["sources"] == ["v3_olist_wide.md", "docs/DECISIONS.md"]
    assert export._scoreboard()["v3"] == v3


def test_v4_reads_the_committed_report():  # D-092
    v4 = export._v4()
    assert v4["reading"] == "The number beats the levels." and v4["shown"] is False
    assert v4["cases"] == 58 and v4["quiet_cases"] == 20
    assert v4["guard"] == 0.10 and v4["threshold"] == 0.5
    a, b = v4["arms"]["a"], v4["arms"]["b"]
    assert a["primary"] == {"mean": 0.098, "low": 0.063, "high": 0.137}
    assert a["ece"] == 0.078 and a["guard_met"] is True
    assert b["ece"] == 0.113 and b["guard_met"] is False
    assert a["under"] == {"runs": 17, "of": 171, "rest_right": 0.89, "under_right": 0.0}
    assert b["under"] == {"runs": 10, "of": 171, "rest_right": 0.91, "under_right": 0.0}
    assert len(a["reliability"]) == 5 and a["reliability"][0] == {
        "p": 0.37,
        "right": 0.44,
        "runs": 34,
    }
    assert v4["d087"] == {"kept": True, "gained": 12, "lost": 0, "paired": 174}
    assert v4["quiet"]["agent"] == {"mean": 0.13, "low": 0.02, "high": 0.28}
    assert v4["quiet"]["b1plus"] == {"mean": 0.10, "low": 0.00, "high": 0.25}
    assert v4["sources"] == ["v4_olist.md", "docs/DECISIONS.md"]
    assert export._scoreboard()["v4"] == v4
