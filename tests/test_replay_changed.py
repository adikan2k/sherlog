"""What changed since the last report, written by code from two records (D-082, spec 5.8)."""

from datetime import date

from agent.record import (
    Alert,
    Answer,
    BaselineResult,
    Investigation,
    Pair,
    ScanResult,
    SegmentFinding,
)
from replay.changed import changed_text, what_changed
from replay.incidents import picture

CARRIERS = [f"C{i:02d}" for i in range(17)]


def finding(segment, flagged):
    return SegmentFinding(
        dimension="airline",
        segment=segment,
        value=None,
        baseline=None,
        change=None,
        low=None,
        high=None,
        distance=None,
        status="moved" if flagged else "no_real_change",
        impact=None,
        flagged=flagged,
    )


def record(day, value, cause, pair, flagged):
    baseline = BaselineResult(
        status="moved",
        value=value,
        baseline=0.02,
        change=value - 0.02,
        change_as="points",
        centre=0.0,
        spread=0.01,
        low=-0.02,
        high=0.02,
        distance=5.0,
        n_history=20,
        evidence=[],
    )
    answer = Answer(
        cause_type=cause,
        object=None,
        pairs=[pair] if pair else [],
        cause_id=None,
        mechanism=None,
        owners=[],
        confidence=None,
        text=None,
    )
    scan = ScanResult(
        findings=[finding(s, i < flagged) for i, s in enumerate(CARRIERS)], evidence=[]
    )
    return Investigation(
        dataset="airline",
        alert=Alert(metric="cancellation_rate", week_start=day),
        baseline=baseline,
        scan=scan,
        answer=answer,
    )


def test_what_changed_counts_segments_outside_their_range():
    before = record(date(2022, 12, 23), 0.25, "external_event", None, flagged=12)
    now = record(
        date(2022, 12, 28),
        0.31,
        "internal_business_change",
        Pair(dimension="airline", segment="C00"),
        flagged=1,
    )
    d = what_changed(before, now)
    assert d["cause_type"] == {"then": "external_event", "now": "internal_business_change"}
    assert d["pair"] == {"then": None, "now": {"dimension": "airline", "segment": "C00"}}
    assert d["value"]["then"] == 0.25 and d["value"]["now"] == 0.31
    assert d["segments"]["dimension"] == "airline"
    assert d["segments"]["outside_then"] == 12 and d["segments"]["outside_now"] == 1
    assert d["segments"]["segments"] == 17
    text = changed_text(d)
    assert "12 of 17" in text and "1 of 17" in text
    assert "25.0%" in text and "31.0%" in text
    assert "2022-12-23" in text and "2022-12-28" in text


def test_what_changed_with_no_segment_named_says_so():
    before = record(date(2022, 12, 23), 0.25, "external_event", None, flagged=12)
    now = record(date(2022, 12, 24), 0.27, "external_event", None, flagged=10)
    d = what_changed(before, now)
    assert d["segments"] is None
    assert "no segment was named" in changed_text(d)


def test_the_picture_is_the_cause_type_and_the_first_pair():
    now = record(
        date(2022, 12, 28),
        0.31,
        "internal_business_change",
        Pair(dimension="airline", segment="C00"),
        flagged=1,
    )
    p = picture(now)
    assert p.cause_type == "internal_business_change" and p.pair.segment == "C00"
    assert picture(Investigation(dataset="x", alert=now.alert)).cause_type is None
