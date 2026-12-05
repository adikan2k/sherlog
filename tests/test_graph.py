"""The agent's graph on the toy north drop with a scripted model: the same B1+ stages,
the approval pause, delivery to the (simulated) outbox and the correction files.
Review Focus 3 (budget out mid-run) and 5 (bad edits) are pinned here."""

import json

import pytest
import yaml

from agent.agent_classify import ClassProposal
from agent.draft import Draft
from agent.graph import NODES, investigate
from agent.hypothesize import HypothesisSet
from agent.llm import BudgetExceeded, FakeClient
from agent.record import Alert, Pair
from agent.runner import run_b1
from agent.trace import Tracer
from tests import toy
from tests.agent_steps import proposed, step

ALERT = Alert(metric="sales", week_start=toy.WEEK25)
NORTH = Pair(dimension="region", segment="north")
ECHOES = [Pair(dimension="channel", segment="web"), Pair(dimension="channel", segment="app")]


def script():
    return FakeClient(
        {
            "hypothesize": [
                HypothesisSet(
                    hypotheses=[
                        proposed([NORTH], "north lost sales"),
                        proposed(ECHOES, "echo of north"),
                    ]
                )
            ],
            "test_loop": [
                step("call_tool", "segment_history", {"dimension": "region", "segment": "north"}),
                step("rule_out", ids=["h2"], reason="an echo of north", cites=["ev-1"]),
                step("finish"),
            ],
            "classify": [
                ClassProposal(
                    cause_type="internal_business_change", object=None, cause_id="unknown"
                )
            ],
            "draft": [
                Draft(text="Sales moved {ev:baseline.change}; north moved {ev:ev-1.change}.")
            ],
        }
    )


@pytest.fixture
def run(broken, tmp_path):
    ctx = broken(toy.DROP_NORTH_70)
    dirs = {"runs_dir": tmp_path / "runs", "corrections_dir": tmp_path / "from_review"}

    def go(approve=None, mode="agent", llm=None, tracer=None):
        inv = investigate(
            ALERT,
            ctx,
            llm or script(),
            mode=mode,
            approve=approve,
            tracer=tracer,
            run_id="r1",
            **dirs,
        )
        return inv, dirs

    return ctx, go


def test_graph_matches_b1plus_through_stage_six(run):
    ctx, go = run
    inv, _ = go()
    b1 = run_b1(ALERT, ctx)
    for part in ("baseline", "changes", "checks", "reconcile", "scan", "attribution"):
        assert json.dumps(
            getattr(inv, part), default=lambda m: m.model_dump(mode="json")
        ) == json.dumps(getattr(b1, part), default=lambda m: m.model_dump(mode="json")), part


def test_auto_approve_delivers_to_outbox(run):
    _, go = run
    inv, dirs = go()
    assert inv.answer.cause_type == "internal_business_change" and inv.answer.confidence == "high"
    message = (dirs["runs_dir"] / "toy" / "outbox" / "regional-sales" / "r1.md").read_text("utf-8")
    assert inv.answer.text in message and "simulated" in message.lower()
    assert (dirs["runs_dir"] / "toy" / "r1.json").is_file()
    assert inv.review.action == "approve"


EDIT = {
    "action": "edit",
    "cause_type": "pipeline_data_bug",
    "object": "sales",
    "owners": ["shop-data"],
    "cause_id": "missing_load",
    "reason": "the load failed",
}


def test_edit_writes_a_correction_case(run):
    _, go = run
    inv, dirs = go(approve=lambda payload: EDIT)
    case = yaml.safe_load((dirs["corrections_dir"] / "r1.yaml").read_text("utf-8"))
    assert case["status"] == "needs_label_confirmation"
    assert case["original"]["cause_type"] == "internal_business_change"
    assert (
        case["correction"]["cause_type"] == "pipeline_data_bug"
        and case["reason"] == "the load failed"
    )
    assert inv.answer.owners == ["shop-data"]  # the corrected answer is the one delivered
    assert (dirs["runs_dir"] / "toy" / "outbox" / "shop-data" / "r1.md").is_file()


def test_an_edited_report_tells_the_new_team_the_corrected_answer(run):  # F-035
    _, go = run
    _, dirs = go(approve=lambda payload: EDIT)
    message = (dirs["runs_dir"] / "toy" / "outbox" / "shop-data" / "r1.md").read_text("utf-8")
    lines = message.splitlines()
    assert lines[2].startswith("Corrected by the reviewer (the load failed): pipeline / data bug")
    verdict = next(line for line in lines if line.startswith("VERDICT:"))
    assert "pipeline / data bug" in verdict and "internal business change" not in verdict
    assert "   affected table: sales" in lines
    assert "   corrected by the reviewer: the load failed" in lines
    assert lines[lines.index("5. Who should act?") + 1].strip() == "shop-data"
    # Sherlog's own answer stays in the message, labelled as the original
    assert any(line.startswith("   Sherlog's own verdict was: internal business") for line in lines)
    assert "   Sherlog's own routing was: regional-sales" in lines


def test_reject_writes_a_correction_case(run):
    _, go = run
    _, dirs = go(approve=lambda payload: {"action": "reject", "reason": "wrong week"})
    case = yaml.safe_load((dirs["corrections_dir"] / "r1.yaml").read_text("utf-8"))
    assert case["status"] == "needs_label_confirmation" and case["reason"] == "wrong week"
    assert not (dirs["runs_dir"] / "toy" / "outbox").exists()


def test_bad_edit_is_refused_and_asked_again(run):  # Review Focus 5
    _, go = run
    seen = []
    replies = iter(
        [{**EDIT, "owners": ["mars-team"]}, {**EDIT, "cause_id": "aliens"}, {"action": "approve"}]
    )

    def approve(payload):
        seen.append(payload)
        return next(replies)

    inv, _ = go(approve=approve)
    assert len(seen) == 3
    assert (
        seen[0]["error"] is None
        and "mars-team" in seen[1]["error"]
        and "aliens" in seen[2]["error"]
    )
    assert inv.review.action == "approve"


def test_ablation_skips_adjudicator(run):
    _, go = run
    inv, _ = go(mode="ablation")
    assert inv.adjudication is None and inv.answer.confidence is None
    assert inv.answer.cause_type == "internal_business_change"


def test_trace_has_one_line_per_node(run, tmp_path):
    _, go = run
    path = tmp_path / "trace.jsonl"
    go(tracer=Tracer(path))
    nodes = [json.loads(line)["node"] for line in path.read_text("utf-8").splitlines()]
    assert nodes == NODES


class PartlyCachedClient(FakeClient):
    """The scripted model, with the listed calls' replies marked as served from the disk
    cache, as `OpenAIClient` marks a cache hit: (step, nth call of that step)."""

    def __init__(self, script, cached: set[tuple[str, int]]):
        super().__init__(script)
        self.cached, self.seen = cached, {}

    def complete(self, schema, system, user, *, step):
        reply = super().complete(schema, system, user, step=step)
        n = self.seen[step] = self.seen.get(step, 0) + 1
        if (step, n) in self.cached:
            self.usage[-1] = self.usage[-1].model_copy(update={"cached": True})
        return reply


def test_trace_says_a_stage_was_cached_when_any_reply_was(run, tmp_path):  # D-090
    _, go = run
    path = tmp_path / "trace.jsonl"
    # hypothesize: its one reply cached; test_loop: one of three cached; draft: live.
    llm = PartlyCachedClient(script().script, {("hypothesize", 1), ("test_loop", 2)})
    go(llm=llm, tracer=Tracer(path))
    lines = {x["node"]: x for x in (json.loads(s) for s in path.read_text("utf-8").splitlines())}
    assert lines["hypothesize"]["usage"]["cached"] is True
    assert lines["test_loop"]["usage"]["cached"] is True
    assert lines["draft"]["usage"]["cached"] is False
    assert lines["verify"]["usage"] is None  # no model call: no usage, as before


def test_budget_out_at_the_start_still_delivers(run):  # Review Focus 3
    _, go = run
    inv, _ = go(llm=FakeClient({"hypothesize": [BudgetExceeded("spent")]}))
    assert inv.stop_reason == "budget reached" and inv.answer.text.startswith("Sherlog:")
    # no model at all: code's own hypotheses still decide it (D-050), and B1+'s
    # classification stands in for the model's
    assert {h.id for h in inv.hypotheses if h.label == "supported"} <= {"c1", "c2", "c3", "c4"}
    assert inv.answer.cause_type == "internal_business_change"
    assert inv.classification.rule.startswith("b1+:")
