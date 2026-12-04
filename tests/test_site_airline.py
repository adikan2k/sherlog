"""The airline page's data (D-084): everything comes from a saved replay run. A toy replay
stands in for the airline one."""

import json

import pytest

from agent.config import load_config
from scripts.export_airline_data import band_values, build, verdict
from tests.replay_world import drop_north
from tests.test_replay_run import WED, replay, settings_for


@pytest.fixture
def toy_run(tmp_path):
    out = replay(settings_for(tmp_path, drop=drop_north(WED)))
    return out, load_config(tmp_path / "config")


@pytest.fixture
def toy_pair(tmp_path):
    """The paid toy run, and a model-off run of the same days (D-089)."""
    paid = tmp_path / "paid"
    off = tmp_path / "off"
    paid.mkdir()
    off.mkdir()
    out = replay(settings_for(paid, drop=drop_north(WED)))
    stats = replay(settings_for(off, drop=drop_north(WED), model_on=False))
    return out, stats, load_config(paid / "config")


def test_a_paid_action_carries_the_statistics_answer_for_its_day_and_metric(toy_pair):
    out, off, config = toy_pair
    data = build(out, config, off)
    stats = {(d["day"], a["metric"]): a for d in build(off, config)["days"] for a in d["actions"]}
    paid = [(d["day"], a) for d in data["days"] for a in d["actions"] if a["kind"] == "paid"]
    assert paid
    for day, a in paid:  # Review Focus 4: matched on both day and metric
        s = stats[(day, a["metric"])]
        assert a["statistics"] == {
            "cause": s["cause"],
            "owner": s["owner"],
            "verdict": s["verdict"],
            "seconds": s["seconds"],
        }
        assert a["agreement"]["kind"] in ("agrees", "overrules", "no answer")
    others = [a for d in data["days"] for a in d["actions"] if a["kind"] != "paid"]
    assert all(a["statistics"] is None and a["agreement"] is None for a in others)


def test_no_statistics_run_or_no_match_leaves_the_card_as_today(toy_pair):
    out, off, config = toy_pair
    assert all(
        a["statistics"] is None and a["agreement"] is None
        for d in build(out, config)["days"]
        for a in d["actions"]
    )
    # drop the paid day from the statistics run: its paid action has no statistics
    lines = (off / "days.jsonl").read_text(encoding="utf-8").splitlines()
    kept = [x for x in lines if x and json.loads(x)["day"] != WED.isoformat()]
    (off / "days.jsonl").write_text("".join(x + "\n" for x in kept), encoding="utf-8")
    day = next(d for d in build(out, config, off)["days"] if d["day"] == WED.isoformat())
    assert day["actions"]
    assert all(a["statistics"] is None and a["agreement"] is None for a in day["actions"])


def test_every_day_of_the_run_is_on_the_page(toy_run):
    out, config = toy_run
    data = build(out, config)
    saved = [
        json.loads(x)["day"] for x in (out / "days.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [d["day"] for d in data["days"]] == saved
    assert data["run"]["id"] == out.name and data["run"]["days"] == len(saved)


def test_the_band_in_the_metrics_units_agrees_with_the_verdict(toy_run):
    out, config = toy_run
    for d in build(out, config)["days"]:
        for m in d["metrics"].values():
            if m["status"] in ("moved", "no_real_change") and m["low"] is not None:
                inside = m["low"] - 1e-9 <= m["value"] <= m["high"] + 1e-9
                assert inside == (m["status"] == "no_real_change"), d["day"]


def test_a_paid_day_has_its_draft_its_log_and_waits_for_approval(toy_run):
    out, config = toy_run
    day = next(d for d in build(out, config)["days"] if d["day"] == WED.isoformat())
    paid = [a for a in day["actions"] if a["kind"] == "paid"]
    assert paid and all(a["status"] == "waiting for approval" and a["draft"] for a in paid)
    assert day["log"][0].startswith("loaded ") and any(
        "waiting for approval" in x for x in day["log"]
    )


def test_the_band_is_moved_onto_the_usual_level():
    # a rate: usual 1.0%, band of the change -0.5 to +0.5 points
    low, high = band_values({"value": 0.05, "change": 0.04, "low": -0.005, "high": 0.005}, "points")
    assert (low, high) == pytest.approx((0.005, 0.015))
    # a count: usual 100, band of the change -10% to +10%
    low, high = band_values({"value": 150.0, "change": 0.5, "low": -0.1, "high": 0.1}, "relative")
    assert (low, high) == pytest.approx((90.0, 110.0))
    assert band_values({"value": 1.0, "change": None, "low": 0, "high": 0}, "points") == (
        None,
        None,
    )


def test_verdicts_follow_the_expected_answers_written_before_the_run():
    southwest = {
        "cause_type": "internal_business_change",
        "pairs": [{"dimension": "airline", "segment": "WN"}],
        "owners": ["wn-desk"],
    }
    assert verdict("cancellation_rate", "2022-12-28", southwest)[0] == "right"
    abstain = {"cause_type": None, "pairs": [], "owners": ["network-planning"]}
    assert verdict("cancellation_rate", "2022-12-27", abstain)[0] == "wrong"
    assert verdict("flights", "2023-01-10", abstain) == ("false alarm", None)
    assert verdict("flights", "2023-01-05", abstain) == ("not scored", None)
