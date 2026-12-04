"""The confidence number code computes (D-092): the record fields, the features, p, and
the report line. No model is called."""

import math

import pytest

from agent.calibrate import (
    FEATURES,
    Calibrator,
    calibrate,
    features,
    load_calibration,
    probability,
)
from agent.graph import AGENT_NODES
from agent.record import (
    Adjudication,
    Alert,
    Answer,
    Attribution,
    Calibration,
    Investigation,
    Pair,
    RankedItem,
)
from agent.report import render_report
from agent.runner import run_b1
from tests import toy
from tests.test_pick import ALERT
from tests.test_score import business_labels, result, score


def test_old_records_load_without_calibration_or_rules_answer():  # Review Focus 3
    inv = Investigation(dataset="toy", alert=ALERT)
    again = Investigation.model_validate_json(
        inv.model_dump_json(exclude={"calibration", "rules_answer"})
    )
    assert again.calibration is None and again.rules_answer is None


def test_the_score_carries_p_when_the_record_has_one():
    inv = result(ranked=[("region", "north")])
    calibrated = inv.model_copy(
        update={"calibration": Calibration(features={}, p=0.7, inconclusive=False)}
    )
    assert score(business_labels(), calibrated).p == 0.7
    assert score(business_labels(), inv).p is None


# --- the features, p and the report (Task 2) --------------------------------------------

ZERO = {f: 0.0 for f in FEATURES}
NORTH = Pair(dimension="region", segment="north")


def cal(**changes) -> Calibrator:
    fields = {
        "intercept": 0.0,
        "coefs": dict(ZERO),
        "l2": 1.0,
        "level_rates": {"medium": 0.3, "high": 0.8},
        "fitted_on": ["test"],
        "cases": 1,
        "runs": 1,
    }
    return Calibrator(**(fields | changes))


def adjudicated(inv, level="high"):
    adj = Adjudication(
        rerun={}, validity=1.0, uncovered=[], confidence=level, abstain=False, reasons=["t"]
    )
    return inv.model_copy(update={"adjudication": adj, "rules_answer": inv.answer})


def segment_answer(inv, pair=NORTH):
    a = Answer(
        cause_type="internal_business_change",
        object=None,
        pairs=[pair],
        cause_id="unknown",
        mechanism=None,
        owners=["regional-sales"],
        confidence="high",
        text="t",
    )
    return inv.model_copy(update={"answer": a})


@pytest.fixture
def dropped(broken):
    ctx = broken(toy.DROP_NORTH_70)
    return ctx, run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)


def test_probability_is_the_logistic_of_the_weighted_sum():
    c = cal(coefs=ZERO | {"own_test": 2.0})
    assert probability(c, ZERO) == 0.5
    assert abs(probability(c, ZERO | {"own_test": 1.0}) - 1 / (1 + math.exp(-2.0))) < 1e-12


def test_a_put_back_that_explains_scores_own_test_one(dropped):
    ctx, inv = dropped
    x = features(segment_answer(adjudicated(inv)), ctx)
    assert x["own_test"] == 1.0 and x["level_high"] == 1.0


def test_a_refused_put_back_scores_own_test_zero(dropped):  # Review Focus 1
    ctx, inv = dropped
    x = features(adjudicated(segment_answer(inv, Pair(dimension="nope", segment="x"))), ctx)
    assert x["own_test"] == 0.0 and x["strength"] == 0.0


def test_rivals_count_other_dimensions_at_half_share_capped_at_three(dropped):
    ctx, inv = dropped
    items = [RankedItem(dimension="region", segment="north", explained_share=0.9, surprise=0)]
    items += [
        RankedItem(dimension=f"d{i}", segment="s", explained_share=0.6, surprise=0)
        for i in range(5)
    ]
    items.append(RankedItem(dimension="d9", segment="s", explained_share=0.4, surprise=0))
    att = Attribution(ranked=items, mechanism=None, direction_agrees=True, note=None, evidence=[])
    inv = adjudicated(segment_answer(inv)).model_copy(update={"attribution": att})
    assert features(inv, ctx)["rivals"] == 3.0


def test_no_real_change_inside_its_band_has_own_test_one(toy_ctx):
    inv = run_b1(Alert(metric="sales", week_start=toy.WEEK25), toy_ctx)
    assert inv.answer.cause_type == "no_real_change"
    x = features(adjudicated(inv, "medium"), toy_ctx)
    assert x["own_test"] == 1.0 and x["level_high"] == 0.0 and x["strength"] == 1.0


def test_rules_agree_needs_the_same_cause_and_first_pair(dropped):
    ctx, inv = dropped
    same = adjudicated(segment_answer(inv))
    assert features(same, ctx)["rules_agree"] == 1.0
    other = same.model_copy(
        update={
            "answer": same.answer.model_copy(
                update={"pairs": [Pair(dimension="channel", segment="web")]}
            )
        }
    )
    assert features(other, ctx)["rules_agree"] == 0.0


def test_no_adjudication_or_an_abstention_gives_no_calibration(dropped):  # Review Focus 2
    ctx, inv = dropped
    inv = segment_answer(inv)
    assert calibrate(inv, ctx, cal()) is inv  # ablation: no adjudication
    abstained = adjudicated(inv).model_copy(
        update={"answer": inv.answer.model_copy(update={"cause_type": None})}
    )
    assert calibrate(abstained, ctx, cal()) is abstained


def test_without_coefficients_the_features_are_kept_and_p_is_none(dropped):
    ctx, inv = dropped
    out = calibrate(adjudicated(segment_answer(inv)), ctx, None)
    assert set(out.calibration.features) == set(FEATURES)
    assert out.calibration.p is None and out.calibration.inconclusive is None


def test_shown_false_leaves_the_report_unchanged(dropped):  # Review Focus 4
    ctx, inv = dropped
    inv = adjudicated(segment_answer(inv))
    with_cal = calibrate(inv, ctx, cal(intercept=-1.0))
    assert with_cal.calibration.p is not None
    assert render_report(with_cal) == render_report(inv)


def test_shown_true_prints_p_and_inconclusive_below_half(dropped):
    ctx, inv = dropped
    inv = adjudicated(segment_answer(inv))
    low = calibrate(inv, ctx, cal(intercept=-0.4054651081, coefs=dict(ZERO), shown=True))
    text = render_report(low)
    assert "chance this is right: 0.40" in text and "inconclusive:" in text
    high = render_report(calibrate(inv, ctx, cal(intercept=2.0, shown=True)))
    assert "chance this is right: 0.88" in high and "inconclusive:" not in high


def test_the_answer_is_untouched_by_calibrate(dropped):
    ctx, inv = dropped
    inv = adjudicated(segment_answer(inv))
    out = calibrate(inv, ctx, cal(intercept=-3.0, shown=True))
    assert out.answer == inv.answer and out.calibration.inconclusive is True


def test_load_calibration_is_none_without_a_file(tmp_path):
    assert load_calibration("toy", tmp_path) is None
    (tmp_path / "calibration.yaml").write_text(
        cal().model_dump_json(), encoding="utf-8"
    )  # JSON is YAML
    assert load_calibration("toy", tmp_path) == cal()


def test_the_agent_graph_runs_calibrate_after_draft():
    assert AGENT_NODES[AGENT_NODES.index("draft") + 1] == "calibrate"
