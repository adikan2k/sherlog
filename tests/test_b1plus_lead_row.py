"""B1+ with the lead bar and no reading (D-071): what the lower bar does without the model."""

from agent.record import Alert
from tests import toy


def test_a_quiet_week_is_no_real_change(toy_ctx):
    from evals.b1plus_lead_row import run_b1plus_lead

    inv = run_b1plus_lead(Alert(metric="sales", week_start=toy.WEEK25), toy_ctx)
    assert inv.classification.cause_type == "no_real_change"


def test_a_dropped_segment_is_a_business_change(broken):
    from evals.b1plus_lead_row import run_b1plus_lead

    inv = run_b1plus_lead(Alert(metric="sales", week_start=toy.WEEK25), broken(toy.DROP_NORTH_70))
    assert inv.classification.cause_type == "internal_business_change"


def test_the_row_is_in_the_eval():
    from evals import cli, runner

    assert "b1plus_lead" in runner.RULE_ROWS and "b1plus_lead" in cli.ROWS
    assert ("agent", "b1plus_lead") in runner.COMPARE
