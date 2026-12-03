"""Incidents, rule A, the saved state and the daily check (D-082, spec 5.5 and 5.8)."""

from datetime import date, timedelta

from agent.record import Pair
from replay.check import daily_check
from replay.incidents import Incident, Picture, decide, step_incident
from replay.state import ReplayState
from tests.test_daily_backtest import DROP
from tests.toy import WED

D1 = date(2022, 12, 21)
STORM = Picture(cause_type="external_event", pair=None)
WN = Picture(cause_type="internal_business_change", pair=Pair(dimension="airline", segment="WN"))
AA = Picture(cause_type="internal_business_change", pair=Pair(dimension="airline", segment="AA"))


def day(n):
    return D1 + timedelta(days=n)


def walk(alerts):
    """Step one metric through days with these alert flags; return every incident seen."""
    open_, seen = None, {}
    for i, alerted in enumerate(alerts):
        open_ = step_incident(open_, "cancellation_rate", day(i), alerted, f"i{len(seen) + 1:03d}")
        if open_ is not None:
            seen[open_.id] = open_
    return list(seen.values())


def test_consecutive_alerts_join_one_incident():
    (incident,) = walk([True, True, True])
    assert incident.id == "i001" and incident.opened == D1
    assert incident.days == [day(0), day(1), day(2)] and incident.closed is None


def test_two_quiet_days_close_it():
    (incident,) = walk([True, False, False])
    assert incident.closed == day(2)
    assert incident.days == [day(0), day(1)]


def test_one_quiet_day_keeps_it_open():
    (incident,) = walk([True, False, True])
    assert incident.closed is None
    assert incident.quiet == 0
    assert incident.days == [day(0), day(1), day(2)]


def test_an_alert_after_closing_opens_a_new_one():
    first, second = walk([True, False, False, True])
    assert first.closed == day(2)
    assert second.id == "i002" and second.opened == day(3) and second.closed is None


def test_no_alert_and_no_incident_is_nothing():
    assert step_incident(None, "flights", D1, False, "i001") is None


def opened(paid=0, last=None):
    return Incident(
        id="i001",
        metric="cancellation_rate",
        opened=D1,
        days=[D1],
        quiet=0,
        closed=None,
        paid=paid,
        last_picture=last,
        last_record=None,
    )


def test_the_first_day_is_investigated():
    assert decide(opened(), STORM, model_on=True, usd_left=1.0) == ("investigation", "first day")


def test_the_same_picture_is_statistics_only():
    assert decide(opened(1, STORM), STORM, model_on=True, usd_left=1.0) == (
        "statistics",
        "same picture as the last investigation",
    )


def test_a_new_segment_is_investigated():
    action, reason = decide(opened(1, WN), AA, model_on=True, usd_left=1.0)
    assert action == "investigation"
    assert reason == (
        "the picture changed: internal business change (airline WN) → "
        "internal business change (airline AA)"
    )
    action, reason = decide(opened(2, STORM), WN, model_on=True, usd_left=1.0)
    assert action == "investigation"
    assert reason == "the picture changed: external event → internal business change (airline WN)"


def test_the_cap_stops_paid_runs_at_five():
    assert decide(opened(4, STORM), WN, model_on=True, usd_left=1.0)[0] == "investigation"
    assert decide(opened(5, STORM), WN, model_on=True, usd_left=1.0) == (
        "statistics",
        "cap of 5 reached",
    )


def test_the_money_limit_turns_later_days_to_statistics():
    assert decide(opened(), STORM, model_on=True, usd_left=0.0) == (
        "statistics",
        "money limit reached",
    )
    assert decide(opened(1, STORM), WN, model_on=True, usd_left=-0.01) == (
        "statistics",
        "money limit reached",
    )


def test_model_off_is_always_statistics():
    assert decide(opened(), STORM, model_on=False, usd_left=1.0) == ("statistics", "model off")
    assert decide(opened(1, STORM), WN, model_on=False, usd_left=1.0) == ("statistics", "model off")


def test_state_survives_a_save_and_load(tmp_path):
    state = ReplayState(
        run_id="r001",
        start=date(2022, 12, 1),
        end=date(2023, 1, 10),
        last_day=D1,
        incidents=[
            opened(2, WN).model_copy(update={"last_record": "records/i001-2022-12-21.json"})
        ],
        next_incident=2,
        usd=0.031,
        settings={"model": "on", "max_usd": 1.0},
    )
    path = tmp_path / "state.json"
    state.save(path)
    assert not list(tmp_path.glob("*.tmp"))
    loaded = ReplayState.load(path)
    assert loaded == state
    assert loaded.incidents[0].last_picture == WN
    assert loaded.next_day() == day(1)


def test_the_next_day_starts_at_the_start_and_stops_after_the_end():
    state = ReplayState(
        run_id="r001",
        start=D1,
        end=day(1),
        last_day=None,
        incidents=[],
        next_incident=1,
        usd=0.0,
        settings={},
    )
    assert state.next_day() == D1
    assert state.model_copy(update={"last_day": day(1)}).next_day() is None


def test_the_daily_check_flags_a_planted_day(broken_daily):
    ctx = broken_daily(DROP)
    assert daily_check(ctx, WED)["sales"].status == "moved"
    quiet = daily_check(ctx, WED - timedelta(days=7))
    assert quiet["sales"].status == "no_real_change"
    assert set(quiet) == set(ctx.config.metrics)
