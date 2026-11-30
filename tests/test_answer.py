"""B1+'s six rules, its structured answer, and scoring that reads only the answer (D-032)."""

from agent.answer import answer_stage
from agent.attribute import attribute_stage
from agent.baseline import baseline_stage
from agent.classify import classify_stage
from agent.config import DatasetConfig
from agent.context import RunContext
from agent.record import (
    Alert,
    Answer,
    Attribution,
    Evidence,
    Investigation,
    Pair,
    RankedItem,
    ReconcileResult,
    ScanResult,
    SegmentFinding,
)
from agent.route import route_stage
from evals.recipes import Labels
from evals.score import score_case
from tests.test_classify import check, investigation
from tests.test_recipes import a_case
from tests.toy import WEEK25

EV = Evidence(label="t", queries=[])


def finding(dimension, segment, flagged=True, distance=5.0):
    return SegmentFinding(
        dimension=dimension,
        segment=segment,
        value=1,
        baseline=2,
        change=-0.5,
        low=-0.1,
        high=0.1,
        distance=distance,
        status="moved" if flagged else "no_real_change",
        impact=0.1,
        flagged=flagged,
    )


def mismatch(flag=True):
    return ReconcileResult(
        dashboard="sales_weekly",
        official={},
        reported={},
        gap_alert=0.3 if flag else 0.0,
        max_gap_before=0.0,
        mismatch=flag,
        evidence=EV,
    )


def ranked(*pairs):
    items = [
        RankedItem(dimension=d, segment=s, explained_share=0.5, surprise=0.1) for d, s in pairs
    ]
    return Attribution(ranked=items, mechanism=None, direction_agrees=True, note=None, evidence=[])


def b1plus(inv, ctx):
    return answer_stage(route_stage(classify_stage(inv, ctx), ctx), ctx)


def with_version(ctx, metric="sales", valid_from="2024-06-26"):
    data = ctx.config.model_dump()
    data["metrics"][metric]["versions"] = [
        {"version": 2, "valid_from": valid_from, "numerator": "COUNT(*) * 2"}
    ]
    return RunContext(
        con=ctx.con,
        config=DatasetConfig.model_validate(data),
        context_dir=ctx.context_dir,
        dashboards_dir=ctx.dashboards_dir,
    )


def test_rule_order_data_bug_beats_dashboard(toy_ctx):
    inv = investigation("moved", checks=[check(False)]).model_copy(update={"reconcile": mismatch()})
    out = b1plus(inv, toy_ctx)
    assert (out.classification.cause_type, out.classification.rule) == (
        "pipeline_data_bug",
        "check_failed",
    )
    assert out.answer.object == "sales" and out.answer.pairs == []


def test_dashboard_mismatch_rule(toy_ctx):
    inv = investigation("no_real_change", checks=[check(True)])
    out = b1plus(inv.model_copy(update={"reconcile": mismatch()}), toy_ctx)
    assert (out.classification.cause_type, out.answer.object) == (
        "dashboard_logic_bug",
        "sales_weekly",
    )
    assert out.answer.owners == ["shop-bi"]


def test_new_definition_rule(toy_ctx):
    out = b1plus(investigation("moved", checks=[check(True)]), with_version(toy_ctx))
    assert (out.classification.cause_type, out.answer.object) == ("definition_change", "sales")
    assert out.answer.owners == ["sales-analytics"]


def test_flagged_segment_inside_total_band_is_business_change(toy_ctx):
    scan = ScanResult(findings=[finding("channel", "web")], evidence=[])
    inv = investigation("no_real_change", checks=[check(True)]).model_copy(update={"scan": scan})
    out = b1plus(inv, toy_ctx)
    assert out.classification.cause_type == "internal_business_change"
    assert out.answer.pairs[0] == Pair(dimension="channel", segment="web")
    assert out.answer.owners == ["digital"] and out.answer.cause_id == "unknown"


def test_quiet_everywhere_is_no_real_change(toy_ctx):
    scan = ScanResult(findings=[finding("channel", "web", flagged=False)], evidence=[])
    inv = investigation("no_real_change", checks=[check(True)]).model_copy(update={"scan": scan})
    out = b1plus(inv, toy_ctx)
    assert out.answer.cause_type == "no_real_change"
    assert out.answer.pairs == [] and out.answer.cause_id == "none"


def test_b1plus_pairs_order(toy_ctx):
    scan = ScanResult(
        findings=[finding("region", "east", distance=9.0), finding("channel", "web", distance=4.0)],
        evidence=[],
    )
    attribution = ranked(("region", "north"), ("region", "east"), ("channel", "app"))
    inv = investigation("moved", checks=[check(True)]).model_copy(
        update={"scan": scan, "attribution": attribution}
    )
    pairs = [(p.dimension, p.segment) for p in b1plus(inv, toy_ctx).answer.pairs]
    assert pairs == [("region", "east"), ("channel", "web"), ("region", "north")]


def test_route_dashboard_and_definition(toy_ctx):
    inv = investigation("moved", checks=[check(True)])
    dash = b1plus(inv.model_copy(update={"reconcile": mismatch()}), toy_ctx)
    assert dash.routing.owners == ["shop-bi"]
    assert b1plus(inv, with_version(toy_ctx)).routing.owners == ["sales-analytics"]


def labels(**changes):
    fields = {
        "cause_type": "internal_business_change",
        "owner": ["regional-sales"],
        "where": [Pair(dimension="region", segment="north")],
        "why": "unknown",
    }
    return Labels(**(fields | changes))


def answered(**fields):
    base = {
        "cause_type": "internal_business_change",
        "object": None,
        "pairs": [Pair(dimension="region", segment="north")],
        "cause_id": "unknown",
        "mechanism": None,
        "owners": ["regional-sales"],
        "confidence": None,
        "text": None,
    }
    return investigation().model_copy(update={"answer": Answer(**(base | fields))})


def test_scorer_reads_only_the_answer():
    inv = answered().model_copy(update={"attribution": ranked(("channel", "web"))})
    s = score_case(a_case(labels=labels()), inv)
    assert s.cause_type_ok and s.where_top1 and s.owner_ok and s.why_ok is None


def test_where_object_scoring():
    lab = labels(
        cause_type="dashboard_logic_bug",
        owner=["shop-bi"],
        where=[],
        where_object="sales_weekly",
        why="dropped_filter",
    )
    right = answered(
        cause_type="dashboard_logic_bug", object="sales_weekly", pairs=[], owners=["shop-bi"]
    )
    wrong = answered(
        cause_type="dashboard_logic_bug", object="takings_weekly", pairs=[], owners=["shop-bi"]
    )
    assert score_case(a_case(labels=lab), right).where_top1
    assert not score_case(a_case(labels=lab), wrong).where_top1


def test_false_cause_needs_confidence():
    named = answered(cause_id="dropped_filter", confidence="high")
    s = score_case(a_case(labels=labels()), named)
    assert s.false_cause and s.why_ok is False
    timid = answered(cause_id="dropped_filter", confidence="low")
    assert not score_case(a_case(labels=labels()), timid).false_cause


def test_abstention_is_wrong_and_counted():
    s = score_case(a_case(labels=labels()), answered(cause_type=None, pairs=[], owners=["a", "b"]))
    assert s.abstained and not s.cause_type_ok and not s.where_top1 and not s.owner_ok


def test_attribution_runs_inside_the_band(toy_ctx):
    alert = Alert(metric="sales", week_start=WEEK25)
    inv = baseline_stage(Investigation(dataset="toy", alert=alert), toy_ctx)
    assert inv.baseline.status == "no_real_change"
    assert attribute_stage(inv, toy_ctx).attribution is not None
