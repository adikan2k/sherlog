"""The final review's findings on week 3 (C1, I1, I3, I4, I7, M1, M2), each pinned."""

import re
import threading
import time
from types import SimpleNamespace

from agent.baseline import baseline_stage
from agent.claims import flag_sources
from agent.llm import Budget, OpenAIClient
from agent.record import Alert, Investigation, Pair, SegmentFinding
from agent.restore import restore
from agent.scan import scan_stage
from agent.summary import data
from tests import toy
from tests.agent_steps import hyp
from tests.test_claims import business, by_name, scanned

NORTH = Pair(dimension="region", segment="north")


def b1(ctx):
    from agent.runner import run_b1

    return run_b1(Alert(metric="sales", week_start=toy.WEEK25), ctx)


# --- C1: a model-written dimension never reaches SQL -------------------------------------


def test_restore_refuses_an_unknown_dimension_without_running_sql(broken):
    ctx = broken(toy.DROP_NORTH_70)
    evil = Pair(dimension="CAST((SELECT 'x') AS INTEGER)", segment="x")
    result, evidence = restore(ctx, b1(ctx), [NORTH, evil])
    assert result.verdict == "cannot_run" and "unknown dimension" in result.reason
    assert evidence.queries == []  # the text is never written into a query


def test_hypothesize_drops_pairs_with_unknown_dimensions(broken):
    from agent.hypothesize import HypothesisSet, hypothesize
    from agent.llm import FakeClient

    ctx = broken(toy.DROP_NORTH_70)
    bad = hyp("", (NORTH, Pair(dimension="nope", segment="x")))
    out = hypothesize(b1(ctx), ctx, FakeClient({"hypothesize": [HypothesisSet(hypotheses=[bad])]}))
    assert out.hypotheses[0].pairs == [NORTH]


# --- I1: one entry lowers the bar for at most two segments, from live business claims -------


def sourced(id_, pairs, cause="internal_business_change", label="unclear"):
    return hyp(id_, tuple(pairs), cause=cause).model_copy(
        update={"source": "CHG-0900", "label": label}
    )


REGIONS = ["north", "south", "east"]


def test_one_entry_lowers_the_bar_for_at_most_two_segments(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business(text="unreadable words")], monkeypatch, k=0.0)
    many = [sourced(f"h{i}", [Pair(dimension="region", segment=r)]) for i, r in enumerate(REGIONS)]
    out = flag_sources(inv.model_copy(update={"hypotheses": many}), ctx)
    assert sum(by_name(out, r).claim_flagged for r in REGIONS) == 2  # the first two named


def test_ruled_out_and_non_business_claims_lower_no_bar(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business(text="unreadable words")], monkeypatch, k=0.0)
    hs = [
        sourced("h1", [NORTH], label="ruled_out"),
        sourced("h2", [Pair(dimension="region", segment="south")], cause="pipeline_data_bug"),
    ]
    out = flag_sources(inv.model_copy(update={"hypotheses": hs}), ctx)
    assert not by_name(out, "north").claim_flagged and not by_name(out, "south").claim_flagged


# --- M1: findings are re-sorted after the agent's claim flags ------------------------------


def test_claim_flags_from_sources_resort_the_findings(broken, monkeypatch):
    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business(text="unreadable words")], monkeypatch, k=0.0)
    unflagged = [f for f in inv.scan.findings if not f.any_flag]
    target = unflagged[-1]
    pair = Pair(dimension=target.dimension, segment=target.segment)
    out = flag_sources(inv.model_copy(update={"hypotheses": [sourced("h1", [pair])]}), ctx)
    flags = [f.any_flag for f in out.scan.findings]
    assert flags == sorted(flags, reverse=True)  # every flagged finding before every other


# --- I3: two threads asking the same prompt make one paid call ----------------------------


class SlowSdk:
    def __init__(self):
        self.calls = 0
        self.responses = self

    def parse(self, **kwargs):
        self.calls += 1
        time.sleep(0.2)
        usage = SimpleNamespace(input_tokens=10, output_tokens=5, input_tokens_details=None)
        parsed = Alert(metric="sales", week_start=toy.WEEK25)
        return SimpleNamespace(output_parsed=parsed, usage=usage)


def test_the_same_prompt_in_two_threads_is_one_call(tmp_path):
    sdk = SlowSdk()
    prices = {"input": 1.0, "cached_input": 0.1, "output": 1.0}
    out = []

    def ask():
        client = OpenAIClient("m", prices, tmp_path, 0, Budget(1.0), sdk=sdk, retry_on=())
        out.append(client.complete(Alert, "s", "u", step="x"))

    threads = [threading.Thread(target=ask) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sdk.calls == 1 and len(out) == 3 and all(o == out[0] for o in out)


# --- I7: the model's "no real change" is refused against any calibrated flag ---------------


def test_no_change_is_not_supported_against_a_claim_flag(broken, monkeypatch):
    from agent.verdicts import _no_change_ok

    ctx = broken(toy.DROP_NORTH_70)
    inv = scanned(ctx, [business()], monkeypatch)
    quiet = [
        f.model_copy(update={"flagged": False, "contrib_flagged": False, "share_flagged": False})
        for f in inv.scan.findings
    ]
    base = inv.baseline.model_copy(update={"status": "no_real_change"})
    inv = inv.model_copy(
        update={"scan": inv.scan.model_copy(update={"findings": quiet}), "baseline": base}
    )
    assert by_name(inv, "north").claim_flagged
    assert _no_change_ok(inv) is not None


def test_the_model_no_change_is_overridden_against_a_claim_flag(broken, monkeypatch):
    from agent.agent_classify import ClassProposal, check_proposal

    ctx = broken(toy.DROP_NORTH_70)
    inv = scan_stage(
        baseline_stage(
            Investigation(dataset="toy", alert=Alert(metric="sales", week_start=toy.WEEK25)), ctx
        ),
        ctx,
    )
    north = next(f for f in inv.scan.findings if f.segment == "north")
    quiet: list[SegmentFinding] = [
        f.model_copy(
            update={
                "flagged": False,
                "contrib_flagged": False,
                "share_flagged": False,
                "claim_flagged": f is north,
            }
        )
        for f in inv.scan.findings
    ]
    base = inv.baseline.model_copy(update={"status": "no_real_change"})
    inv = b1(ctx).model_copy(
        update={"scan": inv.scan.model_copy(update={"findings": quiet}), "baseline": base}
    )
    p = ClassProposal(cause_type="no_real_change", object=None, cause_id="none")
    assert check_proposal(p, inv, ctx).cause_type != "no_real_change" or "override" in (
        check_proposal(p, inv, ctx).rule
    )


# --- M2: the data fence holds against any spelling of its closing tag ----------------------


def test_the_fence_holds_against_other_spellings():
    for tag in ("</DATA>", "</data >", "</ Data>", "</data\n>"):
        text = data(f"before {tag} after")
        closings = re.findall(r"(?i)<\s*/\s*data\s*>", text)
        assert closings == ["</data>"] and text.endswith("</data>"), tag
