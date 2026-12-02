"""The daily path end to end (D-080, task 8): ten daily cases through run_b1 and through the
agent with a scripted model that names only a wrong segment, so what is right comes from code."""

import pytest

from agent.agent_classify import ClassProposal
from agent.draft import Draft
from agent.graph import investigate
from agent.hypothesize import HypothesisSet
from agent.llm import FakeClient
from agent.record import Pair
from agent.runner import run_b1
from agent.tools import call_tool
from evals.daily_toy import daily_cases, open_case
from tests import toy
from tests.agent_steps import proposed, step

CASES = {c.name: c for c in daily_cases()}
EAST = Pair(dimension="region", segment="east")
every = pytest.mark.parametrize("name", CASES)


@pytest.fixture
def world(toy_db, toy_daily_config, tmp_path):
    def build(name):
        return open_case(CASES[name], toy_db, toy_daily_config, toy.DAY_DIR, tmp_path / name)

    return build


def script(case):
    """A model that looks at nothing and blames the east; it names the right kind of cause,
    which code checks."""
    return FakeClient(
        {
            "hypothesize": [HypothesisSet(hypotheses=[proposed([EAST], "east did it")])],
            "test_loop": [step("finish")],
            "classify": [
                ClassProposal(cause_type=case.expect.cause_type, object=None, cause_id="unknown")
            ],
            "draft": [Draft(text="The metric moved {ev:baseline.change}.")],
        }
    )


def pair(expect):
    return Pair(dimension=expect.dimension, segment=expect.segment)


def test_there_is_a_case_of_each_kind():
    assert len(CASES) == 10
    assert {c.expect.cause_type for c in CASES.values()} == {
        "internal_business_change",
        "pipeline_data_bug",
        "dashboard_logic_bug",
        "external_event",
        "no_real_change",
    }


@every
def test_code_alone_gets_each_day_right(name, world):
    expect = CASES[name].expect
    with world(name) as ctx:
        answer = run_b1(CASES[name].alert, ctx).answer
    assert (answer.cause_type, answer.owners) == (expect.cause_type, expect.owner)
    if expect.segment:
        assert pair(expect) in answer.pairs


@every
def test_the_agent_gets_each_day_right(name, world, tmp_path):
    case = CASES[name]
    with world(name) as ctx:
        inv = investigate(
            case.alert, ctx, script(case), runs_dir=tmp_path / "runs", run_id=f"daily-{name}"
        )
    assert (inv.answer.cause_type, inv.answer.owners) == (
        case.expect.cause_type,
        case.expect.owner,
    )
    if case.expect.segment:
        assert pair(case.expect) in inv.answer.pairs
        assert EAST not in inv.answer.pairs
    assert inv.adjudication.validity == 1.0  # every figure re-ran to the same number


@pytest.mark.parametrize("name", [n for n, c in CASES.items() if c.expect.first_low_day])
def test_the_first_low_day_is_told_apart(name, world):
    case = CASES[name]
    with world(name) as ctx:
        args = {"dimension": case.expect.dimension, "segment": case.expect.segment}
        _, _, summary = call_tool(run_b1(case.alert, ctx), ctx, "timing", args, 1)
    assert summary["first_low_day"] == case.expect.first_low_day.isoformat()
