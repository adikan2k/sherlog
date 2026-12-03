"""F-027's fix (D-086): on the daily grain, a start no note announces comes from the data.
Weekly timing and announced timing are unchanged."""

from datetime import date, timedelta

from agent.period import WEEKLY, Period
from agent.record import Alert, ChangeHit, Evidence, Hypothesis, Investigation, Pair, ToolCall
from agent.verdicts import _timing_ok

DAY = Period("day")
ALERT = date(2022, 12, 27)  # a Tuesday; weekly cases use the Monday of its week
MONDAY = date(2022, 12, 26)


def _case(grain: str, lag_days: int, announced: bool) -> tuple[Investigation, Hypothesis]:
    """A business hypothesis on (airline, WN) claiming the alert day as its start, citing one
    timing result whose first high day is `lag_days` from that claim."""
    start = ALERT if grain == "day" else MONDAY
    first_high = start + timedelta(days=lag_days)
    h = Hypothesis(
        id="h1",
        cause_type="internal_business_change",
        object=None,
        pairs=[Pair(dimension="airline", segment="WN")],
        cause_id="unknown",
        claim="WN changed",
        test_plan=[],
        starts_on=start,
        source="CHG-1" if announced else None,
        label="ruled_out",
        cites=["ev-1"],
    )
    changes = (
        [
            ChangeHit(
                id="CHG-1",
                date=start,
                kind="business_change",
                object="business:general",
                summary="WN cut its schedule",
                team="ops-chat",
            )
        ]
        if announced
        else []
    )
    inv = Investigation(
        dataset="toy",
        alert=Alert(metric="cancellation_rate", week_start=start),
        changes=changes,
        tool_calls=[
            ToolCall(
                step=1,
                tool="timing",
                args={"dimension": "airline", "segment": "WN"},
                evidence_id="ev-1",
                error=None,
            )
        ],
        evidence={
            "ev-1": Evidence(
                label="timing",
                queries=[],
                result={"days": {}, "first_high_day": first_high.isoformat()},
            )
        },
        hypotheses=[h],
    )
    return inv, h


def test_daily_unannounced_start_comes_from_the_data():
    inv, h = _case(grain="day", lag_days=-6, announced=False)
    assert _timing_ok(h, inv, DAY) is None


def test_weekly_timing_is_unchanged():
    inv, h = _case(grain="week", lag_days=-6, announced=False)
    assert _timing_ok(h, inv, WEEKLY) is not None  # still refused, as before


def test_daily_announced_timing_is_unchanged():
    inv, h = _case(grain="day", lag_days=-6, announced=True)
    assert _timing_ok(h, inv, DAY) is not None  # an announced date still has to fit


def test_daily_segment_that_moved_after_the_alert_day_is_still_refused():
    inv, h = _case(grain="day", lag_days=+3, announced=False)
    assert _timing_ok(h, inv, DAY) is not None
