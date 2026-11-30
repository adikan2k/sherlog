"""Step-limit escalation (D-053): a run that ran out of steps is redone from the start on
the bigger model before anyone sees its draft; the redo never escalates again."""

from contextlib import nullcontext

import pytest

from agent.draft import Draft
from agent.graph import investigate
from agent.hypothesize import HypothesisSet
from agent.llm import Budget, FakeClient
from agent.record import Alert, Pair
from evals.recipes import Case, Labels
from evals.runner import Job, eval_report, evaluate
from tests import toy
from tests.agent_steps import proposed, step
from tests.test_graph import script

ALERT = Alert(metric="sales", week_start=toy.WEEK25)
NORTH = Pair(dimension="region", segment="north")


def out_of_steps():
    """A small model that never finishes: 12 refused rule-outs use up the 12 steps."""
    return FakeClient(
        {
            "hypothesize": [HypothesisSet(hypotheses=[proposed([NORTH], "north lost sales")])],
            "test_loop": [step("rule_out", ids=["h9"], reason="no", cites=["ev-9"])] * 12,
            "draft": [Draft(text="SMALL draft.")],
        }
    )


@pytest.fixture
def run(broken, tmp_path):
    ctx = broken(toy.DROP_NORTH_70)
    dirs = {"runs_dir": tmp_path / "runs", "corrections_dir": tmp_path / "from_review"}

    def go(llm, escalate_llm, approve=None):
        return investigate(
            ALERT, ctx, llm, approve=approve, run_id="r1", escalate_llm=escalate_llm, **dirs
        ), dirs

    return go


def test_step_limit_hands_the_case_to_the_bigger_model(run):
    seen = []
    big = script()
    inv, dirs = run(out_of_steps(), big, approve=lambda p: seen.append(p) or {"action": "approve"})
    assert inv.escalated and inv.stop_reason == "finished" and big.calls
    # the person is asked once, about the bigger model's draft; the small one's is dropped
    assert len(seen) == 1 and "SMALL" not in seen[0]["report"]
    outbox = dirs["runs_dir"] / "toy" / "outbox" / "regional-sales"
    assert [p.name for p in outbox.iterdir()] == ["r1.md"]
    assert "SMALL" not in (outbox / "r1.md").read_text("utf-8")


def test_a_finished_run_does_not_escalate(run):
    big = FakeClient({})
    inv, _ = run(script(), big)
    assert not inv.escalated and big.calls == []


def test_the_bigger_model_does_not_escalate_again(run):
    big = out_of_steps()
    inv, _ = run(out_of_steps(), big)
    assert inv.escalated and inv.stop_reason == "step limit"
    assert [c["step"] for c in big.calls].count("hypothesize") == 1


def test_no_second_model_means_no_escalation(run):
    inv, _ = run(out_of_steps(), None)
    assert not inv.escalated and inv.stop_reason == "step limit"


class Priced(FakeClient):
    """A scripted client whose every call costs a dollar, recorded in its usage."""

    def complete(self, schema, system, user, *, step):
        reply = super().complete(schema, system, user, step=step)
        self.usage[-1] = self.usage[-1].model_copy(update={"usd": 1.0})
        return reply


def test_escalating_row_counts_both_models(broken, tmp_path):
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
    small, big = Priced(out_of_steps().script), Priced(script().script)
    result = evaluate(
        [Job(case=case, open=lambda: nullcontext(ctx))],
        ["escalating"],
        runs=1,
        make_llm=lambda row, r, b: small,
        budget=Budget(100.0),
        runs_dir=tmp_path,
        make_escalation=lambda r, b: big,
    )
    s = result.scores[0]
    assert s.row == "escalating" and s.escalated and s.cause_type_ok
    assert s.validity == 1.0  # scored like the agent: its cited evidence re-ran and matched
    assert small.usage and big.usage
    assert s.usd == len(small.usage) + len(big.usage)  # both runs are paid for, $1 a reply
    report = eval_report(result)
    assert "| escalating |" in report and "| 100% |" in report  # the escalation rate


def test_eval_cli_pairs_the_row_with_its_model(monkeypatch, capsys):
    from evals.cli import main

    monkeypatch.setenv("SHERLOG_ALLOW_API", "1")
    monkeypatch.setattr("evals.cli.load_env", lambda: None)
    base = ["eval", "--dataset", "olist", "--split", "dev", "--max-usd", "1"]
    assert main([*base, "--rows", "escalating"]) == 2
    assert main([*base, "--rows", "agent", "--escalate-model", "gpt-6.2-sol"]) == 2
    assert capsys.readouterr().err.count("--escalate-model go together") == 2


def test_escalating_row_needs_a_second_model(broken, tmp_path):
    with pytest.raises(ValueError, match="escalat"):
        evaluate([], ["escalating"], 1, lambda row, r, b: FakeClient({}), Budget(1.0), tmp_path)
