from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from agent.config import MetricConfig, MetricVersion, resolve, versions_in
from agent.metrics import segment_totals, weekly_series
from tests.toy import TOY_START, WEEK25


def with_versions(m: MetricConfig, *versions: MetricVersion) -> MetricConfig:
    return MetricConfig.model_validate(
        m.model_dump() | {"versions": [v.model_dump() for v in versions]}
    )


HALF = MetricVersion(version=2, valid_from=date(2024, 6, 26), numerator="SUM(amount) / 2")


def test_resolve_picks_the_version_in_force(toy_config):
    m = with_versions(toy_config.metrics["takings"], HALF)
    assert resolve(m, date(2024, 6, 25)).numerator == "SUM(amount)"
    later = resolve(m, date(2024, 6, 26))
    assert later.numerator == "SUM(amount) / 2" and later.version == 2
    assert later.filter == m.filter  # a field the version leaves out stays as it was


def test_versions_must_follow_valid_from(toy_config):
    early = MetricVersion(version=2, valid_from=date(2023, 1, 1), numerator="SUM(amount)")
    with pytest.raises(ValidationError, match="valid_from"):
        with_versions(toy_config.metrics["takings"], early)
    v3 = MetricVersion(version=3, valid_from=date(2024, 3, 1), numerator="SUM(amount)")
    with pytest.raises(ValidationError, match="order"):
        with_versions(toy_config.metrics["takings"], HALF, v3)


def test_versions_in_window(toy_config):
    m = with_versions(toy_config.metrics["takings"], HALF)
    assert versions_in(m, date(2024, 6, 1), date(2024, 6, 30)) == [HALF]
    assert versions_in(m, date(2024, 7, 1), date(2024, 7, 31)) == []


def test_series_steps_at_a_version_change(toy_ctx):
    m = with_versions(toy_ctx.config.metrics["takings"], HALF)
    week26 = WEEK25 + timedelta(weeks=1)
    series, evidence = weekly_series(toy_ctx.con, m, WEEK25 - timedelta(weeks=1), week26)
    assert series[WEEK25].value == 1420  # week 25 starts on Monday 06-24, before v2
    assert series[week26].value == 1420 / 2  # 142 sales x 10, halved by v2
    assert evidence.result["versions"] == {
        (WEEK25 - timedelta(weeks=1)).isoformat(): 1,
        WEEK25.isoformat(): 1,
        week26.isoformat(): 2,
    }


def test_series_evidence_names_versions_and_reruns(toy_ctx):
    m = with_versions(toy_ctx.config.metrics["takings"], HALF)
    week26 = WEEK25 + timedelta(weeks=1)
    _, evidence = weekly_series(toy_ctx.con, m, WEEK25, week26)
    assert len(evidence.queries) == 2
    for q in evidence.queries:
        toy_ctx.con.execute(q).fetchall()


def test_segment_totals_use_the_version_at_start(toy_ctx):
    m = with_versions(toy_ctx.config.metrics["takings"], HALF)
    week26 = WEEK25 + timedelta(weeks=1)
    seg, _ = segment_totals(toy_ctx.con, m, "region", week26, week26 + timedelta(days=7))
    full, _ = segment_totals(
        toy_ctx.con, toy_ctx.config.metrics["takings"], "region", week26, week26 + timedelta(days=7)
    )
    assert seg["north"][0] == full["north"][0] / 2


def test_no_versions_behaves_as_week_1(toy_ctx):
    series, evidence = weekly_series(
        toy_ctx.con, toy_ctx.config.metrics["sales"], TOY_START, TOY_START
    )
    assert series[TOY_START].value == 143 and "versions" not in evidence.result
