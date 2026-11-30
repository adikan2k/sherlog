import yaml

from agent.record import Alert
from agent.runner import STAGES, run_b1
from tests import toy

OWNERS = yaml.safe_load((toy.TOY_DIR / "context" / "owners.yaml").read_text())


def test_stage_order():
    assert [s.__name__ for s in STAGES] == [
        "baseline_stage",
        "changes_stage",
        "validate_stage",
        "reconcile_stage",
        "scan_stage",
        "attribute_stage",
        "classify_stage",
        "route_stage",
        "answer_stage",
    ]


def test_clean_toy_week_end_to_end(toy_ctx):
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), toy_ctx)
    assert inv.dataset == "toy"
    assert inv.classification.cause_type == "no_real_change"
    assert inv.routing.owners == []
    # Week 2: attribution always runs (D-032); the answer names no segment
    assert inv.attribution is not None and inv.answer.pairs == []


def test_planted_toy_drop_end_to_end(broken):  # 70% of north deleted in week 25
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), broken(toy.DROP_NORTH_70))
    assert inv.classification.cause_type == "internal_business_change"
    assert inv.attribution.ranked[0].segment == "north"
    assert inv.routing.owners == [OWNERS["dimensions"]["region"]]


def test_missing_day_end_to_end(broken):
    ctx = broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [toy.WED])
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)
    assert inv.classification.cause_type == "pipeline_data_bug"
    assert inv.routing.owners == [OWNERS["tables"]["sales"]]
