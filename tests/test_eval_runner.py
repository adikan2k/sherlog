"""The eval runner and its statistics, on the toy north drop with scripted models (D-039)."""

import json
from contextlib import nullcontext

import pytest

from agent.agent_classify import ClassProposal
from agent.draft import Draft
from agent.hypothesize import HypothesisSet
from agent.llm import Budget, FakeClient
from agent.record import Alert, Pair, ProposedHypothesis
from agent.test_loop import NextStep
from evals.b0 import B0Reply
from evals.recipes import Case, Labels
from evals.runner import Job, RunScore, eval_report, evaluate
from evals.stats import bootstrap_ci, paired_ci, per_case_means
from tests import toy

NORTH = Pair(dimension="region", segment="north")
ECHOES = [Pair(dimension="channel", segment="web"), Pair(dimension="channel", segment="app")]


def test_bootstrap_is_seeded_and_brackets_the_mean():
    values = [1, 0, 1, 1, 0, 1, 1, 1, 0, 1]
    first, second = bootstrap_ci(values), bootstrap_ci(values)
    assert first == second
    mean, low, high = first
    assert mean == pytest.approx(0.7) and low < mean < high and 0 <= low and high <= 1


def test_paired_ci_of_equal_lists_is_zero():
    assert paired_ci([1, 0, 1], [1, 0, 1]) == (0.0, 0.0, 0.0)


def score(case_id, run_index, ok, row="agent"):
    return RunScore(
        case_id=case_id,
        template="t",
        label_cause="no_real_change",
        b1_cause=None,
        b1_where=None,
        b1_owners=[],
        cause_type_ok=ok,
        where_top1=ok,
        where_top3=ok,
        correlated_miss=False,
        mechanism_ok=None,
        owner_ok=ok,
        named_two=False,
        label_was_second=False,
        why_ok=None,
        false_cause=False,
        abstained=False,
        costly_error=None,
        row=row,
        run_index=run_index,
        usd=0.0,
        seconds=0.0,
        steps=0,
        sql_count=0,
        validity=None,
    )


def test_runs_average_before_bootstrap():
    scores = [
        score("a", 0, True),
        score("a", 1, False),
        score("a", 2, False),
        *[score("b", i, True) for i in range(3)],
    ]
    assert per_case_means(scores, "cause_type_ok") == {"a": pytest.approx(1 / 3), "b": 1.0}


def proposed(pairs, claim):
    return ProposedHypothesis(
        id="",
        cause_type="internal_business_change",
        object=None,
        pairs=pairs,
        cause_id="unknown",
        claim=claim,
        test_plan=["segment_history"],
    )


def step(action, tool=None, args=None, hypothesis_id=None, label=None, cites=()):
    return NextStep(
        action=action,
        tool=tool,
        args_json=json.dumps(args or {}),
        hypothesis_id=hypothesis_id,
        label=label,
        cites=list(cites),
    )


def agent_script():
    return {
        "hypothesize": [
            HypothesisSet(hypotheses=[proposed([NORTH], "north"), proposed(ECHOES, "echo")])
        ],
        "test_loop": [
            step("call_tool", "segment_history", {"dimension": "region", "segment": "north"}),
            step("label", hypothesis_id="h1", label="supported", cites=["ev-1"]),
            step("finish"),
        ],
        "classify": [
            ClassProposal(cause_type="internal_business_change", object=None, cause_id="unknown")
        ],
        "draft": [Draft(text="Sales moved {ev:baseline.change}.")],
    }


class ChargingFake(FakeClient):
    """A scripted client that charges the shared budget a fixed amount per call."""

    def __init__(self, script, budget, usd):
        super().__init__(script)
        self.budget, self.usd = budget, usd

    def complete(self, schema, system, user, *, step):
        self.budget.charge(self.usd)
        return super().complete(schema, system, user, step=step)


def make_llm(usd=0.0):
    def make(row, run_index, budget):
        if row == "b0":
            reply = B0Reply(
                cause_type="internal_business_change",
                object=None,
                pairs=[NORTH],
                cause_id="unknown",
                text="Sales fell 29.8% and north fell 3 points.",
            )
            return ChargingFake({"b0": [reply]}, budget, usd)
        return ChargingFake(agent_script(), budget, usd)

    return make


@pytest.fixture
def jobs(broken):
    ctx = broken(toy.DROP_NORTH_70)
    case = Case(
        id="toy-001",
        dataset="toy",
        split="dev",
        template="segment_drop",
        seed="s",
        alert=Alert(metric="sales", week_start=toy.WEEK25),
        params={},
        labels=Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[NORTH],
            why="unknown",
        ),
    )
    return [Job(case=case, open=lambda: nullcontext(ctx))]


ROWS = ["b1plus", "b0", "agent", "ablation"]


def test_eval_with_fake_client_produces_every_row(jobs, tmp_path):
    result = evaluate(
        jobs, ROWS, runs=2, make_llm=make_llm(), budget=Budget(10.0), runs_dir=tmp_path
    )
    assert sorted((s.row, s.run_index) for s in result.scores) == [
        ("ablation", 0),
        ("ablation", 1),
        ("agent", 0),
        ("agent", 1),
        ("b0", 0),
        ("b0", 1),
        ("b1plus", 0),
    ]
    assert result.stopped is None
    agent = next(s for s in result.scores if s.row == "agent")
    assert agent.cause_type_ok and agent.validity == 1.0 and agent.steps == 3
    b0 = next(s for s in result.scores if s.row == "b0")
    assert b0.validity is not None and b0.validity < 1.0  # "3 points" is not in its table
    report = eval_report(result)
    for row in ROWS:
        assert f"| {row} |" in report
    assert "agent vs b1plus" in report and "set on these development cases" in report


def test_budget_stops_the_eval_cleanly(jobs, tmp_path):
    # each call costs $1 against a $5 budget: B0 run 0 (1 call) and agent run 0 (6 calls) finish,
    # then the runner sees the budget spent and starts nothing more
    result = evaluate(
        jobs, ROWS, runs=3, make_llm=make_llm(usd=1.0), budget=Budget(5.0), runs_dir=tmp_path
    )
    assert result.stopped is not None and "budget" in result.stopped
    assert {(s.row, s.run_index) for s in result.scores} == {("b1plus", 0), ("b0", 0), ("agent", 0)}
    assert "stopped" in eval_report(result).lower()


def test_eval_cli_refuses_model_rows_without_api(monkeypatch, capsys):
    from evals.cli import main

    monkeypatch.delenv("SHERLOG_ALLOW_API", raising=False)
    monkeypatch.setattr("evals.cli.load_env", lambda: None)
    code = main(
        ["eval", "--dataset", "olist", "--split", "dev", "--rows", "agent", "--max-usd", "1"]
    )
    assert code == 2 and "SHERLOG_ALLOW_API" in capsys.readouterr().err
