"""The four v2 case templates (D-086), on the toy shop. Each plants what it says, labels it
right, and carries one messy note with no structured hint."""

from types import SimpleNamespace

import duckdb
import pytest

from agent.context import open_context
from agent.record import Alert
from evals import phrases
from evals.generate import GenerationError, generate_cases
from evals.recipes import WherePair
from evals.templates import TEMPLATES
from evals.templates.base import Template
from tests.test_generate import stub, workspace
from tests.test_templates import env, plant
from tests.toy import WEEK25

V2 = ["note_picks_segment", "note_explains", "decoy_note", "quiet_loud_note"]
NOTE = {"text": "hi. paused ads for the site crowd the other day", "days_before": 2}

TOY_BANK = {
    "messy": {
        "region": {
            "north": ["the nordic crew"],
            "south": ["the southerly lot"],
            "east": ["the easterly lot"],
        },
        "channel": {"web": ["the site crowd"], "app": ["phone-app users"]},
    },
    "cuts": ["paused ads for {who} {when}"],
    "reasons": ["a storm hit {who} {when}"],
    "loud": ["HUGE relaunch for {who} {when}"],
    "when": ["the other day"],
    "hello": ["hi"],
    "chatter": ["standup at 10"],
}


@pytest.fixture
def toy_bank(monkeypatch):
    monkeypatch.setattr(phrases, "_messy_bank", lambda dataset: TOY_BANK)


def _is_messy(note: dict) -> bool:
    return (
        note["object"] == "business:general"
        and note["team"] == phrases.MESSY_TEAM
        and note["kind"] == "business_change"
        and note["simulated"] is True
    )


def _check(name, params, db, tmp_path, config) -> bool:
    with open_context(db, config, tmp_path / "ctx") as ctx:
        return TEMPLATES[name].check(ctx, Alert(metric="sales", week_start=WEEK25), params)


def test_the_v2_templates_are_registered():
    assert set(V2) <= set(TEMPLATES)


def test_note_picks_segment_labels_the_named_segment(toy_config, toy_db, tmp_path):
    params = {
        "dimension_a": "region",
        "segment_a": "north",
        "dimension_b": "channel",
        "segment_b": "web",
        "fraction": 0.6,
        "named": "b",
        "note": NOTE,
    }
    applied, planted, untouched, _, db = plant(
        "note_picks_segment", "sales", params, toy_config, toy_db, tmp_path
    )
    assert planted and not untouched
    assert applied.labels.cause_type == "internal_business_change"
    assert applied.labels.where == [WherePair(dimension="channel", segment="web")]
    assert applied.labels.owner == ["digital"]
    assert WherePair(dimension="region", segment="north") in applied.labels.correlated
    (note,) = applied.extra_changes
    assert _is_messy(note) and note["summary"] == NOTE["text"]
    assert _check("note_picks_segment", params, db, tmp_path, toy_config)  # both segments explain


def test_note_picks_segment_is_refused_when_only_one_segment_explains(toy_config, toy_db, tmp_path):
    """Review Focus 1: south's web sales also fell, so putting back north alone leaves the
    rest of the total moved; only web explains. Not ambiguous, so not a case."""
    params = {
        "dimension_a": "region",
        "segment_a": "north",
        "dimension_b": "channel",
        "segment_b": "web",
        "fraction": 0.6,
        "named": "a",
        "note": NOTE,
    }
    *_, db = plant("note_picks_segment", "sales", params, toy_config, toy_db, tmp_path)
    with duckdb.connect(str(db)) as con:
        con.execute(
            "DELETE FROM sales WHERE region = 'south' AND channel = 'web' "
            "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
        )
    assert not _check("note_picks_segment", params, db, tmp_path, toy_config)


def test_note_explains_plants_a_segment_drop_with_a_reason(toy_config, toy_db, tmp_path):
    params = {"dimension": "region", "segment": "north", "fraction": 0.5, "note": NOTE}
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    plain, *_ = plant("segment_drop", "sales", params, toy_config, toy_db, tmp_path / "a")
    applied, planted, untouched, _, _ = plant(
        "note_explains", "sales", params, toy_config, toy_db, tmp_path / "b"
    )
    assert applied.labels == plain.labels and planted and not untouched
    (note,) = applied.extra_changes
    assert _is_messy(note)


def test_decoy_note_labels_the_planted_segment_and_the_decoy(toy_config, toy_db, tmp_path):
    params = {
        "dimension": "region",
        "segment": "east",
        "fraction": 0.5,
        "decoy": {"dimension": "channel", "segment": "app"},
        "note": NOTE,
    }
    applied, planted, _, _, db = plant("decoy_note", "sales", params, toy_config, toy_db, tmp_path)
    assert planted
    assert applied.labels.where == [WherePair(dimension="region", segment="east")]
    assert applied.labels.owner == ["regional-sales"]
    assert applied.labels.decoy == [WherePair(dimension="channel", segment="app")]
    assert _is_messy(applied.extra_changes[0])
    # east's drop takes some app sales with it: the decoy moved, so not a case
    assert not _check("decoy_note", params, db, tmp_path, toy_config)
    # on the untouched data the decoy did not move, but nothing moved at all, so putting it
    # back "explains" the (absent) move: D-092's stricter check refuses that too. The kept
    # path is pinned by test_a_decoy_that_put_back_alone_explains_is_refused.
    assert not _check("decoy_note", params, toy_db, tmp_path, toy_config)


def test_quiet_loud_note_is_no_real_change(toy_config, toy_db, tmp_path):
    params = {"named": {"dimension": "region", "segment": "north"}, "note": NOTE}
    applied, planted, _, _, _ = plant(
        "quiet_loud_note", "sales", params, toy_config, toy_db, tmp_path
    )
    assert planted
    assert applied.labels.cause_type == "no_real_change" and applied.labels.owner == []
    assert applied.labels.decoy == [WherePair(dimension="region", segment="north")]
    assert _is_messy(applied.extra_changes[0])


@pytest.mark.parametrize("name", V2)
def test_a_draw_writes_a_messy_note_about_the_right_segment(name, toy_config, toy_db, toy_bank):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        _, params = TEMPLATES[name].draw(env(toy_config, base, seed=f"{name}:1"))
        _, again = TEMPLATES[name].draw(env(toy_config, base, seed=f"{name}:1"))
    assert params == again  # the same seed draws the same case
    if name == "note_picks_segment":
        which = params["named"]
        pair = (params[f"dimension_{which}"], params[f"segment_{which}"])
        assert params["dimension_a"] != params["dimension_b"]
    elif name == "decoy_note":
        pair = (params["decoy"]["dimension"], params["decoy"]["segment"])
        assert pair[0] != params["dimension"]
    elif name == "quiet_loud_note":
        pair = (params["named"]["dimension"], params["named"]["segment"])
    else:
        pair = (params["dimension"], params["segment"])
    words = TOY_BANK["messy"][pair[0]][pair[1]][0]
    assert words in params["note"]["text"]
    assert 0 <= params["note"]["days_before"] <= 6


def test_the_generator_runs_a_template_check(toy_config, toy_db, tmp_path):
    seen = []

    def refuse(ctx, alert, params):
        seen.append(ctx.config.dataset)
        return False

    s = stub(0)
    checked = Template("checked", None, s.draw, s.apply, s.verify, check=refuse)
    with pytest.raises(GenerationError, match="checked"):
        generate_cases(
            "dev",
            1,
            [("checked", 1)],
            workspace(toy_config, toy_db, tmp_path),
            {"checked": checked},
        )
    assert seen and seen[0] == toy_config.dataset


@pytest.mark.parametrize(
    "verdict, kept",
    [("explains", False), ("explains_part", False), ("does_not_explain", True)],
)
def test_a_decoy_that_put_back_alone_explains_is_refused(
    verdict, kept, toy_config, toy_db, tmp_path, monkeypatch
):
    """D-092: the stricter decoy check. On the untouched data the decoy did not move by the
    scan's measure; it is still refused if putting it back alone explains all or part."""
    from evals.templates import v2

    seen = []

    def fake_restore(ctx, inv, pairs):
        seen.append(pairs)
        return SimpleNamespace(verdict=verdict), None

    monkeypatch.setattr(v2, "restore", fake_restore)
    params = {
        "dimension": "region",
        "segment": "east",
        "fraction": 0.5,
        "decoy": {"dimension": "channel", "segment": "app"},
        "note": NOTE,
    }
    assert _check("decoy_note", params, toy_db, tmp_path, toy_config) is kept
    assert [(p.dimension, p.segment) for p in seen[0]] == [("channel", "app")]
