from datetime import date

import yaml

from agent.context import RunContext
from agent.record import Attribution, ChangeHit, Classification, RankedItem
from agent.route import UNOWNED, load_owners, route_stage
from tests.test_classify import investigation

WEEK = date(2024, 6, 24)


def item(dimension, segment, surprise):
    return RankedItem(dimension=dimension, segment=segment, explained_share=0.9, surprise=surprise)


def route(ctx, cause_type, obj=None, ranked=None, changes=()):
    inv = investigation(changes=changes)
    inv = inv.model_copy(
        update={
            "classification": Classification(cause_type=cause_type, object=obj, rule="test"),
            "attribution": None
            if ranked is None
            else Attribution(
                ranked=ranked, mechanism=None, direction_agrees=True, note=None, evidence=[]
            ),
        }
    )
    return route_stage(inv, ctx).routing


def pipeline_hit():
    return ChangeHit(
        id="CHG-7",
        date=WEEK,
        kind="pipeline_deploy",
        object="pipeline:load_sales",
        summary="deploy",
        team="shop-data",
    )


def with_owners(ctx, tmp_path, owners):
    folder = tmp_path / "owners_ctx"
    folder.mkdir()
    (folder / "owners.yaml").write_text(yaml.safe_dump(owners))
    return RunContext(con=ctx.con, config=ctx.config, context_dir=folder)


def test_owners_file_loads(toy_ctx):
    assert load_owners(toy_ctx.context_dir)["dimensions"]["region"] == "regional-sales"


def test_data_bug_goes_to_pipeline_owner_when_changelog_names_it(toy_ctx, tmp_path):
    owners = load_owners(toy_ctx.context_dir)
    owners["pipelines"]["load_sales"] = "pipeline-team"  # differs from the table's owner
    ctx = with_owners(toy_ctx, tmp_path, owners)
    r = route(ctx, "pipeline_data_bug", obj="sales", changes=[pipeline_hit()])
    assert r.owners == ["pipeline-team"]
    assert "CHG-7" in r.reason and "load_sales" in r.reason


def test_data_bug_goes_to_table_owner_otherwise(toy_ctx):
    r = route(toy_ctx, "pipeline_data_bug", obj="sales")
    assert r.owners == ["shop-data"]


def test_business_change_goes_to_dimension_owner(toy_ctx):
    r = route(toy_ctx, "internal_business_change", ranked=[item("region", "north", 0.10)])
    assert r.owners == ["regional-sales"]
    assert "region" in r.reason and "north" in r.reason


def test_two_owners_named_when_close(toy_ctx):
    ranked = [
        item("region", "north", 0.10),
        item("region", "south", 0.09),
        item("channel", "web", 0.085),
    ]
    assert route(toy_ctx, "internal_business_change", ranked=ranked).owners == [
        "regional-sales",
        "digital",
    ]


def test_one_owner_when_not_close(toy_ctx):
    ranked = [item("region", "north", 0.10), item("channel", "web", 0.05)]
    assert route(toy_ctx, "internal_business_change", ranked=ranked).owners == ["regional-sales"]


def test_no_ranking_goes_to_metric_owner(toy_ctx):
    assert route(toy_ctx, "internal_business_change", ranked=[]).owners == ["sales-analytics"]


def test_no_real_change_routes_to_nobody(toy_ctx):
    assert route(toy_ctx, "no_real_change").owners == []


def test_no_cause_type_routes_to_nobody(toy_ctx):
    assert route(toy_ctx, None).owners == []


def test_missing_owner_is_unowned_and_says_which(toy_ctx, tmp_path):
    owners = load_owners(toy_ctx.context_dir)
    del owners["dimensions"]["region"]
    ctx = with_owners(toy_ctx, tmp_path, owners)
    r = route(ctx, "internal_business_change", ranked=[item("region", "north", 0.1)])
    assert r.owners == [UNOWNED] and "region" in r.reason


# --- A segment's own desk (D-082) ----------------------------------------------------------


def with_segment_desk(ctx, tmp_path):
    owners = load_owners(ctx.context_dir)
    owners["teams"] = [*owners.get("teams", []), "north-desk"]
    owners["segments"] = {"region": {"north": "north-desk"}}
    return with_owners(ctx, tmp_path, owners)


def flagged(dimension, segment):
    from agent.record import ScanResult, SegmentFinding

    finding = SegmentFinding(
        dimension=dimension,
        segment=segment,
        value=1.0,
        baseline=2.0,
        change=-0.5,
        low=-0.1,
        high=0.1,
        distance=9.0,
        status="moved",
        impact=0.5,
        flagged=True,
    )
    return ScanResult(findings=[finding], evidence=[])


def test_a_listed_segment_goes_to_its_own_desk(toy_ctx, tmp_path):
    ctx = with_segment_desk(toy_ctx, tmp_path)
    r = route(ctx, "internal_business_change", ranked=[item("region", "north", 0.10)])
    assert r.owners == ["north-desk"]
    inv = investigation().model_copy(
        update={
            "classification": Classification(
                cause_type="internal_business_change", object=None, rule="test"
            ),
            "scan": flagged("region", "north"),
        }
    )
    assert route_stage(inv, ctx).routing.owners == ["north-desk"]


def test_an_unlisted_segment_falls_back_to_its_dimension(toy_ctx, tmp_path):
    ctx = with_segment_desk(toy_ctx, tmp_path)
    r = route(ctx, "internal_business_change", ranked=[item("region", "south", 0.10)])
    assert r.owners == ["regional-sales"]


def test_owners_without_segments_route_as_before(toy_ctx):
    assert "segments" not in load_owners(toy_ctx.context_dir)
    r = route(toy_ctx, "internal_business_change", ranked=[item("region", "north", 0.10)])
    assert r.owners == ["regional-sales"]
