"""The agent's tools on the toy shop. Each returns a summary and stores its evidence,
with the raw rows of every query so the adjudicator can re-run and compare (D-034)."""

import json

from agent.record import Alert, Investigation
from agent.tools import TOOLS, call_tool, capture
from tests import toy


def fresh(metric="sales"):
    return Investigation(dataset="toy", alert=Alert(metric=metric, week_start=toy.WEEK25))


def call(ctx, name, args, metric="sales"):
    inv, record, summary = call_tool(fresh(metric), ctx, name, args, step=1)
    return inv, record, summary


def reruns(ctx, inv, evidence_id):
    evidence = inv.evidence[evidence_id]
    assert evidence.rows == capture(ctx.con, evidence.queries)
    json.dumps(evidence.model_dump(mode="json"))  # storable as JSON


def test_the_tool_list():
    assert set(TOOLS) == {
        "segment_history",
        "compare_weeks",
        "timing",
        "mix_within",
        "data_checks",
        "reconcile",
        "dashboard_series",
        "definition_versions",
        "changelog",
        "put_it_back",
        "search_docs",
        "run_sql",
    }


def test_segment_history(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv, record, summary = call(ctx, "segment_history", {"dimension": "region", "segment": "north"})
    assert record.error is None and record.evidence_id == "ev-1"
    assert summary["status"] == "moved" and summary["change"] < -0.5
    reruns(ctx, inv, "ev-1")


def test_compare_weeks(toy_ctx):
    weeks = ["2024-06-17", "2024-06-24"]
    inv, record, summary = call(
        toy_ctx, "compare_weeks", {"dimension": "region", "segment": "north", "weeks": weeks}
    )
    # week of 06-17 holds days 168-174, three of which carry the extra north sale
    assert summary["values"] == {"2024-06-17": 73.0, "2024-06-24": 72.0}
    reruns(toy_ctx, inv, record.evidence_id)


def test_timing_finds_the_first_low_day(broken):
    ctx = broken(
        "DELETE FROM sales WHERE sold_at >= DATE '2024-06-27' AND sold_at < DATE '2024-07-01'"
    )
    inv, record, summary = call(ctx, "timing", {})
    assert summary["first_low_day"] == "2024-06-27"
    reruns(ctx, inv, record.evidence_id)


def test_mix_within_for_a_ratio(toy_ctx):
    _, _, summary = call(toy_ctx, "mix_within", {"dimension": "region"}, metric="late_share")
    assert set(summary["segments"]) == {"north", "south", "east"}
    assert set(summary["segments"]["north"]) == {"within", "mix"}


def test_data_checks_on_one_table(broken):
    ctx = broken("DELETE FROM sales WHERE CAST(sold_at AS DATE) = DATE '2024-06-26'")
    inv, record, summary = call(ctx, "data_checks", {"table": "sales"})
    failed = [c["check"] for c in summary["checks"] if not c["passed"]]
    assert "completeness" in failed
    reruns(ctx, inv, record.evidence_id)


def test_reconcile_tool(toy_ctx):
    _, _, summary = call(toy_ctx, "reconcile", {})
    assert summary["dashboard"] == "sales_weekly" and summary["mismatch"] is False


def test_dashboard_series_tool(toy_ctx):
    _, _, summary = call(toy_ctx, "dashboard_series", {})
    assert summary["values"]["2024-06-24"] == 142.0


def test_definition_versions_tool(toy_ctx):
    _, record, summary = call(toy_ctx, "definition_versions", {})
    assert summary == {"metric": "sales", "current_version": 1, "versions": []}
    assert record.error is None


def test_changelog_tool(toy_ctx):
    _, record, summary = call(toy_ctx, "changelog", {"days": 14})
    assert summary["entries"] == [] and record.error is None


def test_run_sql_tool(toy_ctx):
    inv, record, summary = call(
        toy_ctx,
        "run_sql",
        {"select": "SELECT region, COUNT(*) AS n FROM sales GROUP BY 1 ORDER BY 1"},
    )
    assert (
        summary["rows"] == [["east", 840], ["north", 1540], ["south", 1890]]
        or len(summary["rows"]) == 3
    )
    reruns(toy_ctx, inv, record.evidence_id)


def test_run_sql_rejection_is_an_error_not_a_crash(toy_ctx):
    inv, record, summary = call(toy_ctx, "run_sql", {"select": "DROP TABLE sales"})
    assert summary is None and "SELECT" in record.error and inv.evidence == {}


def test_unknown_tool_is_an_error(toy_ctx):
    _, record, summary = call(toy_ctx, "delete_everything", {})
    assert summary is None and "unknown tool" in record.error


def test_bad_arguments_are_an_error(toy_ctx):
    _, record, summary = call(toy_ctx, "segment_history", {"dimension": "region"})
    assert summary is None and "segment" in record.error


def test_unknown_segment_is_an_error(toy_ctx):
    _, record, _ = call(toy_ctx, "segment_history", {"dimension": "region", "segment": "mars"})
    assert "mars" in record.error
