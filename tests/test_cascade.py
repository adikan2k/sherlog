"""The cascade row: B1+'s rules, then B0 nominates segments, code checks them, and only a
failed check escalates to the agent (D-049)."""

import pytest

from agent.llm import FakeClient, ModelUnavailable
from agent.record import Alert, Pair
from evals.b0 import B0Reply
from evals.cascade import run_cascade
from tests import toy

NORTH = Pair(dimension="region", segment="north")
SOUTH = Pair(dimension="region", segment="south")
ALERT = Alert(metric="sales", week_start=toy.WEEK25)


def nominate(pairs, cause="internal_business_change"):
    return B0Reply(
        cause_type=cause, object=None, pairs=pairs, cause_id="unknown", text="North fell 71%."
    )


@pytest.fixture
def run(broken, tmp_path):
    def go(ctx, script):
        llm = FakeClient(script)
        return run_cascade(ALERT, ctx, llm, runs_dir=tmp_path / "runs", run_id="c1"), llm

    return go


def test_cascade_answers_without_escalating_when_checks_pass(broken, run):
    inv, llm = run(broken(toy.DROP_NORTH_70), {"b0": [nominate([NORTH])]})
    assert not inv.escalated and len(llm.calls) == 1
    a = inv.answer
    assert (a.cause_type, a.pairs, a.owners) == (
        "internal_business_change",
        [NORTH],
        ["regional-sales"],
    )
    assert "71" not in a.text  # the text is code-written; B0's typed number never reaches it


def test_cascade_ignores_b0s_cause_type(broken, run):
    inv, _ = run(broken(toy.DROP_NORTH_70), {"b0": [nominate([NORTH], cause="pipeline_data_bug")]})
    assert inv.answer.cause_type == "internal_business_change" and not inv.escalated


def test_cascade_escalates_when_restore_fails(broken, run):
    inv, llm = run(
        broken(toy.DROP_NORTH_70),
        {"b0": [nominate([SOUTH])], "hypothesize": [ModelUnavailable("down")]},
    )
    assert inv.escalated and [c["step"] for c in llm.calls][:2] == ["b0", "hypothesize"]


def test_cascade_data_bug_from_b1plus_rules(broken, run):
    ctx = broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'")
    inv, llm = run(ctx, {})
    assert inv.answer.cause_type == "pipeline_data_bug" and llm.calls == [] and not inv.escalated


def test_cascade_row_in_the_runner(broken, tmp_path):
    from contextlib import nullcontext

    from agent.llm import Budget
    from evals.recipes import Case, Labels
    from evals.runner import Job, eval_report, evaluate

    ctx = broken(toy.DROP_NORTH_70)
    case = Case(
        id="toy-001",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="s",
        alert=ALERT,
        params={},
        labels=Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[NORTH],
            why="unknown",
        ),
    )
    result = evaluate(
        [Job(case=case, open=lambda: nullcontext(ctx))],
        ["cascade"],
        runs=1,
        make_llm=lambda row, r, b: FakeClient({"b0": [nominate([NORTH])]}),
        budget=Budget(1.0),
        runs_dir=tmp_path,
    )
    s = result.scores[0]
    assert s.row == "cascade" and s.cause_type_ok and s.escalated is False
    assert "escalated" in eval_report(result)
