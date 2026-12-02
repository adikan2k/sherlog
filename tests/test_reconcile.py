import shutil

import pytest

from agent.config import load_config
from agent.context import RunContext, open_context
from agent.metrics import weekly_series
from agent.paths import base_db, dashboards_dir, dataset_dir
from agent.reconcile import dashboard_series, reconcile_stage
from agent.record import Alert, Investigation
from tests import toy


def run(ctx, metric="late_share"):
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=toy.WEEK25))
    return reconcile_stage(inv, ctx).reconcile


def with_dashboard(ctx, tmp_path, metric, sql):
    folder = tmp_path / "dash"
    shutil.copytree(toy.TOY_DIR / "dashboards", folder)
    (folder / f"{metric}.sql").write_text(sql, encoding="utf-8")
    return RunContext(
        con=ctx.con, config=ctx.config, context_dir=ctx.context_dir, dashboards_dir=folder
    )


def assert_matches_everywhere(ctx):
    for name, metric in ctx.config.metrics.items():
        official, _ = weekly_series(ctx.con, metric, ctx.config.data_start, ctx.config.data_end)
        reported, _ = dashboard_series(ctx, name, ctx.config.data_start, ctx.config.data_end)
        for week, value in official.items():
            if value.value is None:
                assert reported.get(week) is None, (name, week)
            else:
                assert reported[week] == pytest.approx(value.value, rel=1e-9), (name, week)


def test_toy_dashboards_match_official_everywhere(toy_ctx):
    assert_matches_everywhere(toy_ctx)


@pytest.mark.olist
@pytest.mark.skipif(not base_db("olist").exists(), reason="Olist database not loaded")
def test_olist_dashboards_match_official_everywhere(tmp_path):
    config = load_config(dataset_dir("olist"))
    with open_context(base_db("olist"), config, tmp_path, dashboards_dir("olist")) as ctx:
        assert_matches_everywhere(ctx)


@pytest.mark.skipif(
    not base_db("online_retail").exists(), reason="Online Retail database not loaded"
)
def test_online_retail_dashboards_match_official_everywhere(tmp_path):  # D-076
    config = load_config(dataset_dir("online_retail"))
    folder = dashboards_dir("online_retail")
    assert sorted(p.stem for p in folder.glob("*.sql")) == sorted(config.metrics)
    with open_context(base_db("online_retail"), config, tmp_path, folder) as ctx:
        assert_matches_everywhere(ctx)


def test_clean_week_has_no_mismatch(toy_ctx):
    r = run(toy_ctx)
    assert r.dashboard == "late_share_weekly" and not r.mismatch
    assert r.gap_alert == pytest.approx(0.0)


def test_dropped_filter_dashboard_mismatches(toy_ctx, tmp_path):
    # from week 25 the dashboard counts every sale as late
    sql = (
        (toy.TOY_DIR / "dashboards" / "late_share.sql")
        .read_text()
        .replace("WHEN late THEN", "WHEN late OR CAST(sold_at AS DATE) >= DATE '2024-06-24' THEN")
    )
    r = run(with_dashboard(toy_ctx, tmp_path, "late_share", sql))
    assert r.mismatch and r.gap_alert > 1.0 and r.max_gap_before == pytest.approx(0.0)


def test_a_constant_old_gap_is_not_a_new_mismatch(toy_ctx, tmp_path):
    sql = (
        (toy.TOY_DIR / "dashboards" / "sales.sql")
        .read_text()
        .replace("CAST(COUNT(*) AS DOUBLE)", "CAST(COUNT(*) * 1.05 AS DOUBLE)")
    )
    r = run(with_dashboard(toy_ctx, tmp_path, "sales", sql), metric="sales")
    assert r.gap_alert == pytest.approx(0.05) and not r.mismatch


def test_no_dashboard_means_no_reconcile(toy_ctx):
    ctx = RunContext(con=toy_ctx.con, config=toy_ctx.config, context_dir=toy_ctx.context_dir)
    assert run(ctx) is None


def test_reconcile_evidence_reruns(toy_ctx):
    r = run(toy_ctx)
    assert r.evidence.function == "agent.reconcile.gap"
    for q in r.evidence.queries:
        toy_ctx.con.execute(q).fetchall()
