from datetime import date

from agent.classify import classify_stage
from agent.record import (
    Alert,
    BaselineResult,
    ChangeHit,
    CheckResult,
    Evidence,
    Investigation,
)

WEEK = date(2024, 6, 24)
NO_EVIDENCE = Evidence(label="test", queries=[])


def baseline(status):
    return BaselineResult(
        status=status,
        value=1.0,
        baseline=1.0,
        change=0.0,
        change_as="relative",
        centre=0.0,
        spread=0.1,
        low=-0.3,
        high=0.3,
        distance=0.0,
        n_history=20,
        evidence=[],
    )


def check(passed, table="sales", kind="completeness"):
    return CheckResult(
        check=kind,
        passed=passed,
        table=table,
        pipeline="load_sales",
        dates=[] if passed else [WEEK],
        detail="",
        evidence=NO_EVIDENCE,
    )


def investigation(status="moved", checks=(), changes=()):
    return Investigation(
        dataset="toy",
        alert=Alert(metric="sales", week_start=WEEK),
        baseline=baseline(status),
        checks=list(checks),
        changes=list(changes),
    )


def classify(inv, ctx):
    return classify_stage(inv, ctx).classification


def test_failed_check_wins_even_inside_the_band(toy_ctx):
    inv = investigation("no_real_change", checks=[check(True), check(False, kind="duplicates")])
    c = classify(inv, toy_ctx)
    assert (c.cause_type, c.object, c.rule) == ("pipeline_data_bug", "sales", "check_failed")


def test_first_failed_check_names_the_table(toy_ctx):
    inv = investigation(checks=[check(False, table="first"), check(False, table="second")])
    assert classify(inv, toy_ctx).object == "first"


def test_inside_band_and_clean_is_no_real_change(toy_ctx):
    c = classify(investigation("no_real_change", checks=[check(True)]), toy_ctx)
    assert (c.cause_type, c.rule) == ("no_real_change", "inside_band")


def test_outside_band_is_business_change(toy_ctx):
    c = classify(investigation("moved", checks=[check(True)]), toy_ctx)
    assert (c.cause_type, c.object, c.rule) == ("internal_business_change", None, "outside_band")


def test_too_little_history_has_no_cause_type(toy_ctx):
    c = classify(investigation("too_little_history"), toy_ctx)
    assert (c.cause_type, c.rule) == (None, "too_little_history")


def test_changelog_hit_alone_never_makes_a_data_bug(toy_ctx):
    hit = ChangeHit(
        id="CHG-1",
        date=WEEK,
        kind="pipeline_deploy",
        object="pipeline:load_sales",
        summary="",
        team="shop-data",
    )
    c = classify(investigation("moved", checks=[check(True)], changes=[hit]), toy_ctx)
    assert c.cause_type == "internal_business_change"
