"""B0, the one-call baseline, and the check on numbers a model typed itself (D-038)."""

import pytest

from agent.llm import FakeClient
from agent.record import Alert, Pair
from evals.b0 import B0Reply, b0_summary, run_b0
from evals.validity import numbers_in, typed_validity
from tests import toy

ALERT = Alert(metric="sales", week_start=toy.WEEK25)


def test_b0_summary_has_segments(broken):
    ctx = broken(toy.DROP_NORTH_70)
    text = b0_summary(ctx, ALERT)
    for needed in (
        "sales(",
        "total",
        "region = north",
        "channel = web",
        "missing_load",
        "no_real_change",
    ):
        assert needed in text, needed
    assert "2024-06-24" in text and "2024-05-27" in text  # the alert week and the 4 before


def test_b0_single_call_and_routing(broken):
    ctx = broken(toy.DROP_NORTH_70)
    reply = B0Reply(
        cause_type="internal_business_change",
        object=None,
        pairs=[Pair(dimension="region", segment="north")],
        cause_id="made_up",
        text="North fell 71%.",
    )
    fake = FakeClient({"b0": [reply]})
    inv = run_b0(ALERT, ctx, fake)
    assert len(fake.calls) == 1 and fake.calls[0]["step"] == "b0"
    a = inv.answer
    assert a.owners == ["regional-sales"] and a.confidence == "medium"
    assert a.cause_id == "unknown"  # not a known id
    assert list(inv.evidence) == ["ev-b0"] and inv.baseline is None


def test_b0_reply_allows_at_most_three_pairs():
    assert (
        len(
            B0Reply(
                cause_type=None,
                object=None,
                cause_id="none",
                text="",
                pairs=[Pair(dimension="d", segment=str(i)) for i in range(4)],
            ).pairs
        )
        == 3
    )


def test_numbers_in_parses_formats():
    text = "Orders fell -12.5% to 1,234 (from 1,410.5), +3 points; week of 2018-05-21."
    assert numbers_in(text) == [-0.125, 1234.0, 1410.5, 0.03]  # points are percentage points


def test_typed_validity_matches_at_shown_precision():
    sources = [{"change": -0.12534, "value": 1234.4}, [1410.49]]
    assert typed_validity("fell 12.5% to 1,234 from 1,410.5", sources) == 1.0
    assert typed_validity("no numbers here", sources) is None


def test_typed_validity_catches_an_invented_number():
    sources = [{"change": -0.12534, "value": 1234.4}]
    assert typed_validity("fell 12.5% to 1,234, mostly in 7 states", sources) == pytest.approx(
        2 / 3
    )
