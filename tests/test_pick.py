"""The model's pick of columns to scan (D-091), and a run on a chosen list. The model is
always the fake client here."""

from datetime import date

import pytest

from agent.llm import FakeClient
from agent.pick import (
    MAX_PICKS,
    NoUsableColumns,
    PickedColumn,
    PickReply,
    choose_columns,
    clean_picks,
    run_on,
    scan_choice,
    with_columns,
)
from agent.profile import shortlist
from agent.record import Alert, ColumnChoice, Investigation
from agent.tools import call_tool
from tests import toy

ALERT = Alert(metric="sales", week_start=toy.WEEK25)


def pc(name: str) -> PickedColumn:
    return PickedColumn(name=name, category="product", reason=f"why {name}")


def scripted(reply: PickReply) -> FakeClient:
    return FakeClient({"pick": [reply]})


def _short(ctx) -> list[str]:
    metric = ctx.config.metrics[ALERT.metric]
    return [p.name for p in shortlist(ctx.con, metric, ALERT.week_start, ctx.period)]


def test_the_toy_shortlist_is_the_hand_columns_and_is_late(toy_ctx):
    assert _short(toy_ctx) == ["region", "channel", "is_late"]


def test_the_reply_is_cleaned_to_shortlisted_unique_names(toy_ctx):  # Review Focus 1
    reply = PickReply(columns=[pc("is_late"), pc("is_late"), pc("made_up"), pc("region")])
    choice = choose_columns(ALERT, toy_ctx, scripted(reply))
    assert choice.how == "pick" and not choice.fallback
    assert choice.columns == ["is_late", "region"]
    assert choice.reasons == {"is_late": "why is_late", "region": "why region"}


def test_at_most_max_picks_are_kept_in_the_models_order():
    names = [f"c{i}" for i in range(MAX_PICKS + 3)]
    reply = PickReply(columns=[pc(n) for n in reversed(names)])
    kept = clean_picks(reply, names)
    assert [c.name for c in kept] == list(reversed(names))[:MAX_PICKS]


def test_nothing_usable_falls_back_to_the_whole_shortlist(toy_ctx):
    choice = choose_columns(ALERT, toy_ctx, scripted(PickReply(columns=[pc("made_up")])))
    assert choice.how == "pick" and choice.fallback
    assert choice.columns == _short(toy_ctx) and choice.reasons == {}


def test_the_pick_prompt_holds_the_change_log_and_the_shortlist_only(toy_ctx):
    llm = scripted(PickReply(columns=[pc("region")]))
    choose_columns(ALERT, toy_ctx, llm)
    assert [c["step"] for c in llm.calls] == ["pick"]
    user = llm.calls[0]["user"]
    assert all(name in user for name in _short(toy_ctx))
    assert "<data>" in user and "sales" in user
    for dropped in ("sale_id", "amount"):  # an identifier, and a constant column
        assert dropped not in user, dropped


def test_scan_choice_is_every_shortlisted_column(toy_ctx):
    choice = scan_choice(ALERT, toy_ctx)
    assert choice == ColumnChoice(how="scan", columns=_short(toy_ctx))


def test_a_run_on_a_choice_scans_only_those_columns_and_records_it(toy_ctx):
    original = list(toy_ctx.config.metrics[ALERT.metric].dimensions)
    inv = run_on(ALERT, toy_ctx, ColumnChoice(how="scan", columns=["is_late"]))
    assert inv.scan.findings and {f.dimension for f in inv.scan.findings} == {"is_late"}
    assert inv.columns == ColumnChoice(how="scan", columns=["is_late"])
    assert toy_ctx.config.metrics[ALERT.metric].dimensions == original  # untouched


@pytest.mark.parametrize("dimension, refused", [("is_late", False), ("region", True)])
def test_tools_accept_the_chosen_columns_only(toy_ctx, dimension, refused):  # Review Focus 5
    swapped = with_columns(toy_ctx, ALERT.metric, ["is_late"])
    inv = Investigation(dataset=swapped.config.dataset, alert=ALERT)
    segment = "1" if dimension == "is_late" else "north"
    _, call, _ = call_tool(
        inv, swapped, "segment_history", {"dimension": dimension, "segment": segment}, step=1
    )
    assert (call.error is not None) == refused
    if refused:
        assert "unknown dimension region" in call.error


def test_saved_runs_without_a_column_choice_still_load():
    inv = Investigation(dataset="toy", alert=ALERT)
    again = Investigation.model_validate_json(inv.model_dump_json(exclude={"columns"}))
    assert again.columns is None


def test_no_usable_column_fails_loudly_instead_of_scanning_nothing(toy_ctx):  # final review
    """Before the data starts every column is empty, so the shortlist is empty: a run must
    not quietly scan no column and report no change, and the model must not be asked."""
    early = Alert(metric="sales", week_start=date(2020, 1, 6))
    llm = scripted(PickReply(columns=[pc("region")]))
    with pytest.raises(NoUsableColumns):
        scan_choice(early, toy_ctx)
    with pytest.raises(NoUsableColumns):
        choose_columns(early, toy_ctx, llm)
    assert llm.calls == []
    with pytest.raises(NoUsableColumns):
        with_columns(toy_ctx, "sales", [])
