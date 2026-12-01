"""The head-to-head's classic baseline (D-066): Adtributor-style attribution alone."""

from agent.record import Alert, Pair
from evals.adtributor_row import run_adtributor
from tests import toy


def test_a_moved_total_is_blamed_on_the_top_ranked_segment(broken):
    inv = run_adtributor(Alert(metric="sales", week_start=toy.WEEK25), broken(toy.DROP_NORTH_70))
    a = inv.answer
    assert a.cause_type == "internal_business_change"
    assert a.pairs[0] == Pair(dimension="region", segment="north")
    assert a.owners == ["regional-sales"] and a.confidence is None


def test_a_quiet_total_is_no_real_change(toy_ctx):
    inv = run_adtributor(Alert(metric="sales", week_start=toy.WEEK25), toy_ctx)
    assert inv.answer.cause_type == "no_real_change" and inv.answer.pairs == []


def test_the_row_is_in_the_eval():
    from evals import runner

    assert "adtributor" in runner.RULE_ROWS and ("agent", "adtributor") in runner.COMPARE
