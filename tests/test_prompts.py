"""The prompts match the code-decided loop (D-041, D-047)."""

from agent.hypothesize import system_prompt as hypothesize_prompt
from agent.record import Alert
from agent.runner import run_b1
from agent.summary import summarize, tool_result
from agent.test_loop import Limits
from agent.test_loop import system_prompt as loop_prompt
from tests import toy


def test_prompts_name_the_three_actions_only(toy_ctx):
    text = loop_prompt(toy_ctx, Limits())
    for action in ("call_tool", "rule_out", "finish"):
        assert action in text
    assert "label" not in text.lower() and "supported" not in text.lower()


def test_hypothesize_asks_for_a_start_day_and_every_flag():
    text = hypothesize_prompt()
    assert "starts_on" in text and "contribution" in text.lower()
    assert "supported" not in text.lower()


def test_tool_results_hide_float_summation_noise():
    # F-013: DuckDB's parallel sums differ in the last digits from run to run
    a = {"2017-06-01": {"value": 6399.320000000001, "usual": 13708.75}, "n": 3, "who": "SP"}
    b = {"2017-06-01": {"value": 6399.32, "usual": 13708.75}, "n": 3, "who": "SP"}
    assert tool_result(a) == tool_result(b)
    assert '"value": 6399.32' in tool_result(a) and '"n": 3' in tool_result(a)
    assert "0.123457" in tool_result([0.1234567891])  # 6 significant digits


def test_noise_on_a_rounding_edge_rounds_the_same_way():
    # F-014: the true value 2143.925 sits on the 6-digit edge; one ulp of noise below it
    # rounded the other way (2143.93 against 2143.92) and changed the prompt
    from agent.summary import rounded

    assert rounded(2143.925) == rounded(2143.9249999999997)
    assert rounded(1383.345) == rounded(1383.3449999999998)


def test_summary_numbers_ignore_noise_on_an_edge():
    from agent.summary import _num, _plain

    # each pair is one value and the same value one ulp lower, as a parallel sum gives it
    assert _plain(1.0015) == _plain(1.0014999999999998)  # 4 digits: 1.002 against 1.001
    assert _num(0.0005) == _num(0.0004999999999999999)  # +0.1% against +0.0%
    assert _num(0.12345, "points") == _num(0.12344999999999999, "points")  # +0.1235/+0.1234


def test_summary_marks_contribution_flags(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "contrib_k", 3.0)
    text = summarize(run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx), ctx)
    north = next(line for line in text.splitlines() if "region = north" in line)
    assert "contribution" in north
