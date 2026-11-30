from datetime import timedelta

from agent.record import Alert, Investigation
from agent.validate import validate_stage
from tests.toy import DROP_NORTH_70, WED, WEEK25


def run(ctx, metric="sales"):
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=WEEK25))
    return validate_stage(inv, ctx)


def failed(ctx, metric="sales"):
    return [c for c in run(ctx, metric).checks if not c.passed]


def test_clean_week_passes_everything(toy_ctx):
    checks = run(toy_ctx).checks
    # Week 2 added time_of_day and precision (D-030)
    assert [c.check for c in checks] == [
        "pipeline_log",
        "completeness",
        "duplicates",
        "units",
        "time_of_day",
        "precision",
    ]
    assert all(c.passed for c in checks)


def test_missing_day_fails_completeness(broken):
    c = failed(broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [WED]))
    assert {x.check for x in c} == {"completeness"}
    assert c[0].table == "sales" and c[0].pipeline == "load_sales" and c[0].dates == [WED]


def test_failed_run_fails_pipeline_log(broken):
    edit = {"pipeline": "load_sales", "run_date": WED.isoformat(), "set": {"status": "failed"}}
    c = failed(broken("SELECT 1", pipeline_edits=[edit]))
    assert [x.check for x in c] == ["pipeline_log"] and c[0].dates == [WED]


def test_duplicate_load_fails_duplicates(broken):
    sql = "INSERT INTO sales SELECT * FROM sales WHERE CAST(sold_at AS DATE) = ?"
    c = failed(broken(sql, [WED]))
    assert [x.check for x in c] == ["duplicates"] and c[0].dates == [WED]
    assert "21" in c[0].detail or "20" in c[0].detail  # how many key values repeat


def test_times_100_fails_units(broken):
    c = failed(broken("UPDATE sales SET amount = amount * 100 WHERE sold_at >= ?", [WED]))
    assert [x.check for x in c] == ["units"]
    assert c[0].dates == [WED + timedelta(days=i) for i in range(5)]  # Wednesday to Sunday


def test_units_also_catch_a_division(broken):
    c = failed(broken("UPDATE sales SET amount = amount / 100 WHERE sold_at >= ?", [WED]))
    assert [x.check for x in c] == ["units"]


def test_half_of_one_region_gone_passes_completeness(broken):
    # a business-sized dip is not a data bug
    assert failed(broken(DROP_NORTH_70)) == []


def test_ratio_metric_is_checked_too(broken):
    c = failed(broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = ?", [WED]), "late_share")
    assert [x.check for x in c] == ["completeness"]


def test_every_check_has_runnable_evidence(toy_ctx):
    for c in run(toy_ctx).checks:
        for q in c.evidence.queries:
            toy_ctx.con.execute(q).fetchall()
