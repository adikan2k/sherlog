import json
from datetime import date

from agent.changes import changes_stage, load_changelog
from agent.context import RunContext
from agent.record import Alert, Investigation

WEEK = date(2024, 6, 24)


def entry(id_, day, obj, kind="pipeline_deploy"):
    return {
        "id": id_,
        "date": day,
        "kind": kind,
        "object": obj,
        "summary": "test entry",
        "team": "shop-data",
        "simulated": True,
    }


def run(toy_ctx, tmp_path, entries, metric="sales"):
    folder = tmp_path / "ctx"
    folder.mkdir()
    (folder / "changelog.jsonl").write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    ctx = RunContext(con=toy_ctx.con, config=toy_ctx.config, context_dir=folder)
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=WEEK))
    return changes_stage(inv, ctx).changes


def test_hit_inside_window(toy_ctx, tmp_path):
    hits = run(toy_ctx, tmp_path, [entry("CHG-1", "2024-06-26", "table:sales")])
    assert [h.id for h in hits] == ["CHG-1"]
    assert hits[0].date == date(2024, 6, 26) and hits[0].team == "shop-data"


def test_window_edges(toy_ctx, tmp_path):
    entries = [
        entry("first-day", "2024-06-10", "table:sales"),  # 14 days before the Monday
        entry("last-day", "2024-06-30", "table:sales"),  # the Sunday
        entry("too-early", "2024-06-09", "table:sales"),  # 15 days before
        entry("too-late", "2024-07-01", "table:sales"),  # the next Monday
    ]
    assert {h.id for h in run(toy_ctx, tmp_path, entries)} == {"first-day", "last-day"}


def test_entry_for_another_object_is_ignored(toy_ctx, tmp_path):
    entries = [
        entry("x", "2024-06-26", "table:returns"),
        entry("y", "2024-06-26", "metric:takings"),
    ]
    assert run(toy_ctx, tmp_path, entries) == []


def test_pipeline_entry_matches_through_its_table(toy_ctx, tmp_path):
    hits = run(toy_ctx, tmp_path, [entry("p", "2024-06-25", "pipeline:load_sales")])
    assert [h.id for h in hits] == ["p"]


def test_metric_entry_matches_its_own_metric(toy_ctx, tmp_path):
    e = entry("m", "2024-06-25", "metric:sales", kind="definition_change")
    assert [h.id for h in run(toy_ctx, tmp_path, [e])] == ["m"]


def test_hits_are_newest_first(toy_ctx, tmp_path):
    entries = [entry("old", "2024-06-12", "table:sales"), entry("new", "2024-06-27", "table:sales")]
    assert [h.id for h in run(toy_ctx, tmp_path, entries)] == ["new", "old"]


def test_business_entry_is_kept_whatever_its_object(toy_ctx, tmp_path):  # D-062
    entries = [
        entry("b", "2024-06-20", "business:promotions", kind="business_change"),
        entry("late", "2024-07-02", "business:promotions", kind="business_change"),
        entry("other", "2024-06-20", "business:promotions"),  # not a business entry
    ]
    assert [h.id for h in run(toy_ctx, tmp_path, entries)] == ["b"]


def test_no_changelog_file_means_no_hits(toy_ctx, tmp_path):
    assert load_changelog(tmp_path / "nowhere") == []


def test_no_change_log_entry_after_the_alert_day_reaches_an_investigation(toy_daily_ctx, tmp_path):
    """No hindsight (D-082): at daily grain, an entry dated after the alert day is not read."""
    day = date(2024, 6, 26)
    folder = tmp_path / "ctx"
    folder.mkdir()
    entries = [
        entry("CHG-1", "2024-06-26", "table:sales"),
        entry("CHG-2", "2024-06-27", "table:sales"),
    ]
    (folder / "changelog.jsonl").write_text("\n".join(json.dumps(e) for e in entries) + "\n")
    ctx = RunContext(con=toy_daily_ctx.con, config=toy_daily_ctx.config, context_dir=folder)
    inv = Investigation(dataset="toy_daily", alert=Alert(metric="sales", week_start=day))
    assert [h.id for h in changes_stage(inv, ctx).changes] == ["CHG-1"]
