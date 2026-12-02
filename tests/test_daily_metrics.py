"""Day buckets and period ends (D-080, plan task 2): a daily dataset's queries cover one day,
and a weekly dataset's are byte for byte what they were."""

import json
from datetime import date, timedelta

import pytest

from agent.baseline import baseline_stage
from agent.changes import changes_stage
from agent.claims import lead_timing_ok
from agent.corpus import corpus_docs
from agent.metrics import _week_query, weekly_segments, weekly_series
from agent.period import WEEKLY, Period
from agent.record import Alert, Evidence, Investigation, Pair, ToolCall
from agent.report import render_report
from agent.restore import restore
from agent.retrieve import build_index, search
from agent.runner import run_b1
from agent.validate import validate_stage
from tests.test_retrieve import OLIST, with_revenue_v2
from tests.toy import WED, WEEK25

DAY = Period("day")
ONE_DAY = "DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'"


def inv_on(day, metric="sales"):
    return Investigation(dataset="toy_daily", alert=Alert(metric=metric, week_start=day))


def rows_on(ctx, day):
    return ctx.con.execute("SELECT COUNT(*) FROM sale_facts WHERE sold_on = ?", [day]).fetchall()[
        0
    ][0]


def test_daily_series_has_one_value_per_day(toy_daily_ctx):
    m = toy_daily_ctx.config.metrics["sales"]
    series, ev = weekly_series(toy_daily_ctx.con, m, WED - timedelta(weeks=4), WED, DAY)
    days = [WED - timedelta(weeks=i) for i in (4, 3, 2, 1, 0)]
    assert list(series) == days
    assert [series[d].value for d in days] == [rows_on(toy_daily_ctx, d) for d in days]
    assert "date_trunc('day'" in ev.queries[0]
    fetched = toy_daily_ctx.con.execute(ev.queries[0]).fetchall()
    assert len(fetched) == 5  # the same weekday only, not every day of five weeks


def test_daily_series_sums_only_that_day(toy_daily_ctx, broken_daily):
    ctx = broken_daily(ONE_DAY)
    m = ctx.config.metrics["sales"]
    for day, expected in (
        (WED, 0),
        (WED - timedelta(days=1), rows_on(toy_daily_ctx, date(2024, 6, 25))),
    ):
        series, _ = weekly_series(ctx.con, m, day, day, DAY)
        assert series[day].value == expected


def test_daily_segments_are_per_day_too(toy_daily_ctx):
    m = toy_daily_ctx.config.metrics["sales"]
    segments, _ = weekly_segments(
        toy_daily_ctx.con, m, "region", WED - timedelta(weeks=1), WED, DAY
    )
    assert sum(s[WED].num for s in segments.values()) == rows_on(toy_daily_ctx, WED)


def test_weekly_queries_are_byte_identical(toy_ctx):
    m = toy_ctx.config.metrics["sales"]
    first = date(2024, 6, 17)
    assert _week_query(m, first, WEEK25) == (
        "SELECT CAST(date_trunc('week', sold_on) AS DATE) AS week_start, COUNT(*) AS num, "
        "NULL AS den FROM sale_facts WHERE sold_on >= DATE '2024-06-17' "
        "AND sold_on < DATE '2024-07-01' GROUP BY 1 ORDER BY 1"
    )
    assert _week_query(m, first, WEEK25, WEEKLY) == _week_query(m, first, WEEK25)
    _, ev = weekly_segments(toy_ctx.con, m, "region", first, WEEK25)
    assert ev.queries[0] == (
        "SELECT CAST(date_trunc('week', sold_on) AS DATE) AS week_start, "
        "COALESCE(CAST(region AS VARCHAR), '(missing)') AS segment, COUNT(*) AS num, NULL AS den "
        "FROM sale_facts WHERE sold_on >= DATE '2024-06-17' AND sold_on < DATE '2024-07-01' "
        "GROUP BY 1, 2 ORDER BY 1, 2"
    )


def test_the_change_window_ends_with_the_period(toy_ctx, toy_daily_ctx):
    entry = {
        "id": "CHG-9999",
        "date": "2024-06-27",
        "kind": "business_change",
        "object": "business:region",
        "summary": "SIMULATED",
        "team": "digital",
    }
    found = {}
    for ctx, start in ((toy_ctx, WEEK25), (toy_daily_ctx, WED)):
        with open(ctx.context_dir / "changelog.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        hits = changes_stage(inv_on(start), ctx).changes
        found[ctx.period.grain] = "CHG-9999" in [h.id for h in hits]
    assert found == {"week": True, "day": False}  # the day after the alert day is not known yet


@pytest.mark.parametrize(("alert", "bad"), [(WED, [WED]), (date(2024, 6, 27), [])])
def test_daily_checks_look_at_the_alert_day_alone(broken_daily, alert, bad):
    ctx = broken_daily(ONE_DAY)
    checks = {c.check: c for c in validate_stage(inv_on(alert), ctx).checks}
    assert checks["completeness"].dates == bad
    assert list(checks["pipeline_log"].evidence.result) == [alert.isoformat()]


def test_put_back_reads_one_day_for_daily_data(broken_daily):
    ctx = broken_daily(
        "DELETE FROM sales WHERE region = 'north' AND CAST(sold_at AS DATE) = DATE '2024-06-26'"
    )
    inv = baseline_stage(inv_on(WED), ctx)
    result, evidence = restore(ctx, inv, [Pair(dimension="region", segment="north")])
    assert "date_trunc('day'" in evidence.queries[0]
    assert result.observed == rows_on(ctx, WED)
    assert result.restored == pytest.approx(result.baseline, rel=0.1)


def test_search_shows_nothing_written_after_the_alert_day(tmp_path):
    index = tmp_path / "docs.sqlite"
    build_index(corpus_docs(with_revenue_v2(OLIST)), index)  # v2 takes effect on 2018-03-05

    def found(as_of, period):
        hits = search(index, "revenue definition version", as_of=as_of, k=50, period=period)
        return "definition-revenue-v2" in [h.doc_id for h in hits]

    saturday = date(2018, 3, 3)
    assert found(saturday, WEEKLY) and not found(saturday, DAY)
    assert found(date(2018, 3, 5), DAY)


def test_an_entry_dated_after_the_alert_day_is_too_late_for_the_lead():
    args = {"dimension": "region", "segment": "north"}
    call = ToolCall(step=1, tool="timing", args=args, evidence_id="ev-1", error=None, phase="loop")
    timing = Evidence(label="timing", queries=[], result={"first_low_day": None})
    inv = inv_on(WED).model_copy(update={"tool_calls": [call], "evidence": {"ev-1": timing}})
    after = WED + timedelta(days=1)
    assert lead_timing_ok(inv, after, "region", "north")  # inside the week that starts on WED
    assert not lead_timing_ok(inv, after, "region", "north", DAY)


def test_the_report_names_the_alert_day(toy_daily_ctx):
    inv = run_b1(Alert(metric="sales", week_start=WED), toy_daily_ctx)
    assert f"{WED} to {WED} " in render_report(inv, DAY)
