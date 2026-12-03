"""The event calendar and the calendar-aware band (D-044). Review Focus 2 is pinned here."""

from datetime import date, timedelta

import yaml

from agent.baseline import baseline_stage, judge_week
from agent.calendar import Event, event_weeks, load_events
from agent.context import open_context
from agent.record import Alert, Investigation
from tests import toy

START = date(2024, 1, 1)
WEEK = timedelta(weeks=1)


def ev(start, end=None):
    return Event(id="e", name="E", start=start, end=end or start, source="test", note="")


def series_with_spike(spike_weeks):
    """26 quiet weeks (100, 104, 100, 104...), with 300 in the spike weeks."""
    out = {}
    for i in range(26):
        w = START + WEEK * i
        out[w] = 300.0 if w in spike_weeks else (100.0 if i % 2 == 0 else 104.0)
    return out


def test_event_weeks_includes_the_week_after():
    assert event_weeks([ev(date(2024, 3, 6))]) == {date(2024, 3, 4), date(2024, 3, 11)}
    assert event_weeks([ev(date(2024, 3, 6))], buffer_weeks=0) == {date(2024, 3, 4)}


def test_an_event_spanning_weeks_marks_each():
    assert event_weeks([ev(date(2024, 3, 9), date(2024, 3, 12))], buffer_weeks=0) == {
        date(2024, 3, 4),
        date(2024, 3, 11),
    }


def test_band_leaves_event_weeks_out():
    spike = {START + WEEK * 10, START + WEEK * 11, START + WEEK * 12}
    series = series_with_spike(spike)
    alert = START + WEEK * 25
    plain = judge_week(series, alert, "relative", START)
    skip = event_weeks(
        [ev(START + WEEK * 10, START + WEEK * 12 + timedelta(days=6))], buffer_weeks=5
    )
    aware = judge_week(series, alert, "relative", START, skip_weeks=frozenset(skip))
    # the band is median-based, so a minority of event weeks barely moves its width;
    # what the calendar guarantees is that those weeks are not in its history
    assert aware.excluded_weeks == 8 and aware.band_note is None
    assert aware.n_history == plain.n_history - aware.excluded_weeks


def test_too_few_weeks_falls_back_with_a_note():  # Review Focus 2
    series = series_with_spike(set())
    alert = START + WEEK * 25
    skip = frozenset(START + WEEK * i for i in range(24))
    r = judge_week(series, alert, "relative", START, skip_weeks=skip)
    assert r.band_note and "too few" in r.band_note
    assert (
        r.excluded_weeks == 0
        and r.n_history == judge_week(series, alert, "relative", START).n_history
    )


def test_baseline_median_is_unchanged_by_the_calendar():
    series = series_with_spike({START + WEEK * 24})
    alert = START + WEEK * 25
    skip = frozenset(START + WEEK * i for i in range(20, 25))
    assert (
        judge_week(series, alert, "relative", START, skip_weeks=skip).baseline
        == judge_week(series, alert, "relative", START).baseline
    )


def test_missing_events_file_means_no_exclusion(tmp_path):
    assert load_events(tmp_path) == [] and event_weeks([]) == set()


def test_events_file_loads(tmp_path):
    (tmp_path / "events.yaml").write_text(
        yaml.safe_dump(
            {
                "events": [
                    {
                        "id": "x",
                        "name": "X",
                        "start": "2024-03-06",
                        "end": "2024-03-06",
                        "source": "s",
                        "note": "n",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    assert load_events(tmp_path)[0].start == date(2024, 3, 6)


def test_the_olist_calendar_loads():
    from agent.paths import context_src_dir

    ids = {e.id for e in load_events(context_src_dir("olist"))}
    assert {"black_friday_2017", "truckers_strike_2018", "world_cup_2018"} <= ids


def test_baseline_stage_reads_the_context_calendar(toy_db, toy_config, toy_ctx, tmp_path):
    ctx_dir = toy_ctx.context_dir
    (ctx_dir / "events.yaml").write_text(
        yaml.safe_dump(
            {
                "events": [
                    {
                        "id": "x",
                        "name": "X",
                        "start": "2024-04-03",
                        "end": "2024-04-03",
                        "source": "s",
                        "note": "n",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    with open_context(toy_db, toy_config, ctx_dir) as ctx:
        inv = baseline_stage(
            Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25)), ctx
        )
    assert inv.baseline.excluded_weeks == 2


def test_segment_bands_ignore_the_calendar(toy_db, toy_config, toy_ctx, monkeypatch):
    """The owner's call (2026-11-30): the calendar applies to the total's band only;
    on segment bands it raised clean-week false alarms past the budget."""
    from agent import scan, tools

    (toy_ctx.context_dir / "events.yaml").write_text(
        yaml.safe_dump(
            {
                "events": [
                    {
                        "id": "x",
                        "name": "X",
                        "start": "2024-04-03",
                        "end": "2024-04-03",
                        "source": "s",
                        "note": "n",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    seen = []
    real = scan.judge_week

    def spy(*args, **kwargs):
        seen.append(kwargs.get("skip_weeks", frozenset()))
        return real(*args, **kwargs)

    monkeypatch.setattr(scan, "judge_week", spy)
    monkeypatch.setattr(tools, "judge_week", spy)
    alert = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))
    with open_context(toy_db, toy_config, toy_ctx.context_dir) as ctx:
        assert ctx.skip_weeks  # the calendar is loaded
        scan.scan_stage(baseline_stage(alert, ctx), ctx)
        tools.call_tool(
            alert, ctx, "segment_history", {"dimension": "region", "segment": "north"}, 1
        )
    assert seen and all(s == frozenset() for s in seen)


def test_an_event_is_hidden_before_it_is_public(tmp_path):
    """No hindsight (D-082): the replay sees an entry only from its public date; evals and
    backtests, which pass no date, see every entry."""
    storm = {
        "id": "storm",
        "name": "Storm",
        "start": date(2022, 12, 21),
        "end": date(2022, 12, 26),
        "public_from": date(2022, 12, 19),
        "source": "test",
    }
    holiday = {
        "id": "xmas",
        "name": "Christmas",
        "start": date(2022, 12, 25),
        "end": date(2022, 12, 25),
        "source": "test",
    }
    (tmp_path / "events.yaml").write_text(yaml.safe_dump({"events": [storm, holiday]}))
    assert load_events(tmp_path, as_of=date(2022, 12, 18)) == []
    assert [e.id for e in load_events(tmp_path, as_of=date(2022, 12, 19))] == ["storm"]
    assert [e.id for e in load_events(tmp_path, as_of=date(2022, 12, 25))] == ["storm", "xmas"]
    assert len(load_events(tmp_path)) == 2


def test_open_context_filters_events_by_its_day(toy_db, toy_daily_config, tmp_path):
    storm = {
        "id": "storm",
        "name": "Storm",
        "start": date(2024, 6, 20),
        "end": date(2024, 6, 22),
        "public_from": date(2024, 6, 18),
        "source": "test",
    }
    (tmp_path / "events.yaml").write_text(yaml.safe_dump({"events": [storm]}))
    with open_context(toy_db, toy_daily_config, tmp_path, as_of=date(2024, 6, 17)) as ctx:
        assert ctx.events == []
    with open_context(toy_db, toy_daily_config, tmp_path) as ctx:
        assert [e.id for e in ctx.events] == ["storm"]
