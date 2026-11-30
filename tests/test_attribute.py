from agent.attribute import attribute_stage
from agent.baseline import baseline_stage
from agent.record import Alert, Investigation
from tests import toy


def run_through_attribute(ctx, metric):
    inv = Investigation(dataset="toy", alert=Alert(metric=metric, week_start=toy.WEEK25))
    return attribute_stage(baseline_stage(inv, ctx), ctx)


def test_stage_finds_the_toy_drop(broken):  # 70% of north rows gone in week 25
    inv = run_through_attribute(broken(toy.DROP_NORTH_70), metric="sales")
    first = inv.attribution.ranked[0]
    assert (first.dimension, first.segment) == ("region", "north")
    assert inv.attribution.direction_agrees
    assert inv.attribution.note is None


def test_stage_works_on_a_sum_metric(broken):
    inv = run_through_attribute(broken(toy.DROP_NORTH_70), metric="takings")
    assert (inv.attribution.ranked[0].dimension, inv.attribution.ranked[0].segment) == (
        "region",
        "north",
    )


def test_stage_runs_even_when_nothing_moved(toy_ctx):
    # Week 2 (D-032): attribution always runs; B1+'s answer decides whether to name a segment
    assert run_through_attribute(toy_ctx, "sales").attribution is not None


def test_stage_evidence_names_the_function_and_reruns(broken):
    ctx = broken(toy.DROP_NORTH_70)
    inv = run_through_attribute(ctx, metric="sales")
    evidence = inv.attribution.evidence
    assert [e.label.split(":")[0] for e in evidence] == ["region", "channel"]
    for e in evidence:
        assert e.function == "agent.adtributor.rank_additive"
        assert len(e.queries) == 2  # baseline weeks, alert week
        for q in e.queries:
            ctx.con.execute(q).fetchall()


def test_stage_calls_mix_on_the_toy(broken):
    inv = run_through_attribute(broken(toy.MIX_SHIFT_70), metric="late_share")
    assert inv.baseline.status == "moved"
    assert inv.attribution.mechanism == "mix"
    assert inv.attribution.ranked[0].dimension == "region"
    assert inv.attribution.note is None
    assert inv.attribution.evidence[0].function == "agent.adtributor.rank_ratio"


def test_ratio_stage_finds_a_within_shift(broken):
    # every on-time north sale in week 25 becomes late: north's own rate jumps
    sql = (
        "UPDATE sales SET late = true WHERE region = 'north' "
        "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
    )
    inv = run_through_attribute(broken(sql), metric="late_share")
    assert inv.attribution.mechanism == "within"
    assert (inv.attribution.ranked[0].dimension, inv.attribution.ranked[0].segment) == (
        "region",
        "north",
    )


# --- final review, finding 4: no ranking when the segments disagree with the headline -----


def test_no_ranking_when_the_gap_points_the_other_way(broken):
    from agent.baseline import baseline_stage
    from agent.classify import classify_stage
    from agent.record import Alert, Investigation
    from agent.route import route_stage

    ctx = broken(toy.DROP_NORTH_70)
    inv = baseline_stage(
        Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25)), ctx
    )
    # pretend the headline said the number rose, while every segment fell
    inv = inv.model_copy(update={"baseline": inv.baseline.model_copy(update={"change": 0.3})})
    inv = attribute_stage(inv, ctx)
    assert not inv.attribution.direction_agrees
    assert inv.attribution.ranked == [] and "different directions" in inv.attribution.note
    routed = route_stage(classify_stage(inv, ctx), ctx)
    assert routed.routing.owners == ["sales-analytics"]  # the metric's owner, not a segment's
