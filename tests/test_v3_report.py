"""The v3 report (D-091): it applies the reading written before the sealed run."""

from agent.record import ColumnChoice
from scripts.v3_report import reading, report
from tests.test_eval_runner import score

MET = {"mean": 0.15, "low": 0.02, "high": 0.3}


def test_a_met_primary_with_both_guards_met_is_a_win():
    assert reading(MET, hand_guard=0.0, quiet_guard=True) == "pick beats scan"


def test_an_interval_holding_zero_is_a_tie():
    assert reading({"mean": 0.05, "low": -0.1, "high": 0.2}, 0.0, True) == "pick ties scan"


def test_a_lead_below_the_bar_is_a_tie_even_with_a_clear_interval():
    assert reading({"mean": 0.08, "low": 0.01, "high": 0.15}, 0.0, True) == "pick ties scan"


def test_scan_ahead_with_a_clear_interval_is_a_loss():
    assert reading({"mean": -0.15, "low": -0.3, "high": -0.02}, 0.0, True) == "scan beats pick"


def test_a_met_primary_with_a_failed_guard_reads_as_a_tie():
    assert reading(MET, hand_guard=-0.2, quiet_guard=True) == "pick ties scan"
    assert reading(MET, hand_guard=0.0, quiet_guard=False) == "pick ties scan"
    assert reading(MET, hand_guard=-0.05, quiet_guard=True) == "pick beats scan"  # at the bar


def _scores():
    """Two new-column cases the pick gets and the scan misses, a hand case, a quiet week."""
    out = []
    families = {"c1": "new_column", "c2": "new_column", "c3": "hand_column", "c4": "quiet_week"}
    right = {  # (case, row) -> where top 1
        ("c1", "b1plus"): False,
        ("c1", "b1plus_scan"): False,
        ("c1", "b1plus_pick"): True,
        ("c2", "b1plus"): False,
        ("c2", "b1plus_scan"): False,
        ("c2", "b1plus_pick"): True,
        ("c3", "b1plus"): True,
        ("c3", "b1plus_scan"): True,
        ("c3", "b1plus_pick"): False,
    }
    for case, family in families.items():
        for row in ("b1plus", "b1plus_scan", "b1plus_pick"):
            for run in range(3 if row == "b1plus_pick" else 1):
                s = score(case, run, right.get((case, row), True), row=row)
                update = {"template": family, "usd": 0.001 if row == "b1plus_pick" else 0.0}
                if family == "quiet_week":
                    alarm = row == "b1plus_pick" and run == 0
                    update["b1_cause"] = "internal_business_change" if alarm else "no_real_change"
                else:
                    update["label_cause"] = "internal_business_change"
                out.append(s.model_copy(update=update))
    return out, families


def test_the_report_states_the_primary_both_guards_and_the_reading():
    scores, families = _scores()
    picks = {
        ("c1", r): ColumnChoice(how="pick", columns=["new_col"], reasons={"new_col": "r"})
        for r in range(3)
    }
    picks |= {
        ("c2", r): ColumnChoice(how="pick", columns=["a", "b"], fallback=r == 0) for r in range(3)
    }
    planted = {"c1": "new_col", "c2": "new_col", "c3": "hand_col"}
    text = report(scores, families, planted, picks)
    assert "Primary" in text and "b1plus_pick minus b1plus_scan" in text
    assert "Hand guard" in text and "-1.00" in text and "failed" in text
    assert "Quiet guard" in text and "0.33" in text  # one false alarm in three pick runs
    assert "Reading (D-091): pick ties scan" in text  # the hand guard failed
    assert "| b1plus_pick vs b1plus_scan | where top 1 |" in text  # the full eval report
    assert "held the planted column in 3 of 6" in text
    assert "fell back to the whole shortlist in 1 of 6" in text
    assert "$0.0120" in text  # 12 pick runs at $0.001


def test_the_agent_pick_row_is_reported_but_never_read():
    scores, families = _scores()
    without = report(scores, families)
    agent = [
        s.model_copy(update={"row": "agent_pick", "run_index": 0})
        for s in scores
        if s.row == "b1plus_pick" and s.run_index == 0
    ]
    text = report(scores + agent, families)
    assert "agent_pick" not in without
    assert "| agent_pick |" in text and "Reported only" in text
    assert "| agent_pick vs b1plus_pick | where top 1 |" in text
    reading_line = next(line for line in text.splitlines() if line.startswith("Reading"))
    assert reading_line == next(line for line in without.splitlines() if line.startswith("Reading"))
