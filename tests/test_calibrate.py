"""The confidence number code computes (D-092): the record fields, the features, p, and
the report line. No model is called."""

from agent.record import Calibration, Investigation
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
