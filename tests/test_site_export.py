"""The website's data exporter (D-078): every number the site shows is written here, from
saved run files, result reports and docs/FAILURES.md. Fixtures are built in the test; the
only database is the toy one."""

import json
from datetime import date

import duckdb
import pytest

from scripts.export_site_data import (
    _scoreboard,
    log_lines,
    main,
    parse_credits,
    parse_failures,
    parse_md_table,
    suspects,
    weekly_window,
)
from tests import toy

MODEL_NOTE = "The category moved 12.3% so the model typed this note"


def _restore(verdict: str, restored_change: float, label: str) -> dict:
    return {
        "label": label,
        "queries": [],
        "function": "agent.restore.restore",
        "result": {
            "observed": 946.0,
            "baseline": 1796.0,
            "restored_change": restored_change,
            "verdict": verdict,
        },
    }


def _inv() -> dict:
    evidence = {
        "ev-1": {"label": "orders: daily values in the alert week", "function": None},
        "ev-2": {"label": "bed_bath_table: weekly history", "function": None},
        "ev-10": _restore("explains_part", -0.017, "put back credit_card at its 4-week level"),
        "ev-13": _restore("does_not_explain", -0.459, "put back bed_bath_table at its level"),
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

    assert [(s["by"], s["state"]) for s in out] == [
        ("code", "struck"),
        ("code", "struck"),
        ("agent", "struck"),
        ("agent", "open"),
        ("agent", "supported"),
    ]
    assert "2 data checks passed" in out[0]["reason"]
    assert "orders_weekly" in out[1]["reason"]
    # h2: the reason is code's put-it-back result (ev-13), not the model's note
    assert "Refreshed product photos" in out[2]["title"]
    assert "-45.9%" in out[2]["reason"]
    assert out[3]["title"] == "No real change"
    assert "truckers' strike" in out[4]["title"]
    assert "-1.7%" in out[4]["reason"]


def test_a_struck_hypothesis_never_shows_the_models_note():
    inv = _inv()
    out = suspects(inv, inv["evidence"], causes=CAUSES)

    assert MODEL_NOTE not in json.dumps(out)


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
"""


def test_parse_failures_attaches_updates():
    out = parse_failures(SAMPLE_FAILURES)

    assert [f["id"] for f in out] == ["F-003", "F-002", "F-001"]  # newest first, no template
    f1 = out[2]
    assert f1["title"] == "The band is blind"
    assert f1["what_broke"] == "the band learns events.\n- It misses the strike."
    assert f1["taught"] == "robust is not episode-proof."
    assert f1["updates"] == ["All eight misses are this failure. Before: 7 of 15."]
    f2 = out[1]
    assert "how_found" not in f2  # a field the entry lacks is left out, not filled in
    assert "updates" not in f2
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
        main(["--run-file", str(missing), "--out", str(tmp_path / "out")])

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
    assert s["target"] == {"value": 0.15, "source": "D-059"}
