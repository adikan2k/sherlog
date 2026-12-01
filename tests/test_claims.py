"""The claim test (D-064): a segment a written business entry names gets a lower bar.
B1+ links entries by its keyword rule; the agent by a hypothesis's `source`."""

from datetime import timedelta

from agent.baseline import baseline_stage
from agent.claims import claim_stat, flag_sources
from agent.record import Alert, ChangeHit, Investigation, Pair, ProposedHypothesis, SegmentFinding
from agent.scan import scan_stage
from agent.summary import summarize
from tests import toy
from tests.test_share import finding

NORTH = Pair(dimension="region", segment="north")


def business(id_="CHG-0900", text="Ended the free-shipping promotion for north", days=2):
    return ChangeHit(
        id=id_,
        date=toy.WEEK25 - timedelta(days=days),
        kind="business_change",
        object="business:region",
        summary=text,
        team="regional-sales",
    )


def scanned(ctx, changes, monkeypatch, k=0.5):
    monkeypatch.setattr(ctx.config.metrics["sales"], "claim_k", k)
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25))
    inv = baseline_stage(inv, ctx).model_copy(update={"changes": changes})
    return scan_stage(inv, ctx)


def by_name(inv, segment):
    return next(f for f in inv.scan.findings if f.segment == segment)


def test_claim_stat_is_the_strongest_evidence():
    f = finding("a", 0.1, 2.0).model_copy(update={"distance": 1.0, "contrib_distance": 3.0})
    assert claim_stat(f) == 3.0
    empty = SegmentFinding.model_validate(
        finding("b", None, None).model_dump() | {"distance": None, "contrib_distance": None}
    )
    assert claim_stat(empty) is None


def test_b1plus_flags_a_segment_an_entry_names(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    north = by_name(scanned(ctx, [business()], monkeypatch), "north")
    assert north.claim_flagged and north.claim_source == "CHG-0900" and north.any_flag


def test_an_unnamed_segment_is_not_claim_flagged(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business()], monkeypatch)
    assert not by_name(inv, "south").claim_flagged


def test_a_segment_below_the_bar_is_not_claim_flagged(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    assert not by_name(scanned(ctx, [business()], monkeypatch, k=1e9), "north").claim_flagged


def test_no_bar_means_no_claim_flags(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    assert not by_name(scanned(ctx, [business()], monkeypatch, k=None), "north").claim_flagged


def test_a_technical_entry_lowers_no_bar(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    tech = business().model_copy(update={"kind": "pipeline_deploy", "object": "pipeline:x"})
    assert not by_name(scanned(ctx, [tech], monkeypatch), "north").claim_flagged


def hyp(source, pairs=(NORTH,)):
    return ProposedHypothesis(
        id="h1",
        cause_type="internal_business_change",
        object=None,
        pairs=list(pairs),
        cause_id="unknown",
        claim="the promotion ended",
        test_plan=[],
        starts_on=None,
        source=source,
    )


def test_the_agent_source_flags_the_pairs_it_names(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    # the paraphrase B1+ cannot read: only the model's source links it
    inv = scanned(ctx, [business(text="Ended free shipping for the northern stores")], monkeypatch)
    assert not by_name(inv, "north").claim_flagged
    inv = inv.model_copy(update={"hypotheses": [hyp("CHG-0900")]})
    north = by_name(flag_sources(inv, ctx), "north")
    assert north.claim_flagged and north.claim_source == "CHG-0900"


def test_a_source_that_is_not_a_business_entry_flags_nothing(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business(text="nothing readable")], monkeypatch)
    for source in ("CHG-9999", None):
        out = flag_sources(inv.model_copy(update={"hypotheses": [hyp(source)]}), ctx)
        assert not by_name(out, "north").claim_flagged


def test_the_summary_shows_the_claim_flag(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business()], monkeypatch)
    assert "named in CHG-0900, CLAIM-FLAGGED" in summarize(inv, ctx)


def test_b1plus_lead_flags_a_linked_segment_below_claim_k(broken, monkeypatch):  # D-071
    from agent.claims import flag_linked_lead

    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "lead_k", 0.5)
    inv = scanned(ctx, [business()], monkeypatch, k=1e9)
    assert not by_name(inv, "north").claim_flagged
    north = next(f for f in flag_linked_lead(inv, ctx) if f.segment == "north")
    assert north.claim_flagged and north.claim_source == "CHG-0900"


def test_b1plus_lead_needs_the_segment_to_close_the_gap(broken, monkeypatch):  # D-071
    from agent.claims import flag_linked_lead

    ctx = broken(toy.DROP_NORTH_70)
    monkeypatch.setattr(ctx.config.metrics["sales"], "lead_k", 0.5)
    south_entry = business(text="Ended the free-shipping promotion for south")
    inv = scanned(ctx, [south_entry], monkeypatch, k=1e9)
    assert not by_name(inv, "south").claim_flagged
    south = next(f for f in flag_linked_lead(inv, ctx) if f.segment == "south")
    assert not south.claim_flagged
