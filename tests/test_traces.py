"""Business changes that leave a written trace, red herrings, and harmless business entries
(D-063). The traces are simulated; B1+'s rule (D-062) must read the names form and must
not read the paraphrase form."""

from datetime import timedelta

import pytest
import yaml

from agent import paths
from agent.config import load_config
from agent.links import linked_pairs
from agent.record import SegmentFinding
from evals.phrases import (
    CUTS,
    HARMLESS,
    _draw_background,
    background_business,
    dimensions_of,
    paraphrases,
    phrase,
)
from evals.simulate import background_changelog
from evals.templates import TEMPLATES
from tests.test_templates import plant
from tests.toy import WEEK25

TRACED = [
    "segment_drop_traced",
    "two_dim_traced",
    "mix_shift_traced",
    "two_causes_traced",
    "red_herring_trace",
]


def olist():
    return load_config(paths.dataset_dir("olist"))


def seg(dimension, segment):
    return SegmentFinding(
        dimension=dimension,
        segment=segment,
        value=1,
        baseline=1,
        change=0,
        low=0,
        high=0,
        distance=0,
        status="normal",
        impact=0,
        flagged=False,
    )


def test_traced_templates_are_registered():
    assert set(TRACED) <= set(TEMPLATES)


def test_traced_drop_plants_the_same_and_adds_one_business_entry(toy_config, toy_db, tmp_path):
    params = {
        "dimension": "region",
        "segment": "north",
        "fraction": 0.5,
        "trace": {"form": "names", "action": CUTS[0], "variant": 0, "days_before": 2},
    }
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    plain, *_ = plant("segment_drop", "sales", params, toy_config, toy_db, tmp_path / "a")
    applied, planted, untouched, _, _ = plant(
        "segment_drop_traced", "sales", params, toy_config, toy_db, tmp_path / "b"
    )
    assert applied.labels == plain.labels and planted and not untouched
    (entry,) = applied.extra_changes
    assert entry["kind"] == "business_change" and entry["simulated"] is True
    assert entry["date"] == (WEEK25 - timedelta(days=2)).isoformat()
    assert entry["team"] == "regional-sales" and "north" in entry["summary"]
    assert entry["summary"].startswith(CUTS[0])


def test_two_causes_trace_names_the_first_cause_only(toy_config, toy_db, tmp_path):
    params = {
        "drops": [
            {"dimension": "region", "segment": "north", "fraction": 0.5},
            {"dimension": "channel", "segment": "app", "fraction": 0.5},
        ],
        "trace": {"form": "names", "action": CUTS[1], "variant": 0, "days_before": 0},
    }
    applied, *_ = plant("two_causes_traced", "sales", params, toy_config, toy_db, tmp_path)
    text = applied.extra_changes[0]["summary"]
    assert "north" in text and "app" not in text


def test_red_herring_names_a_segment_that_did_not_move(toy_config, toy_db, tmp_path):
    params = {
        "named": {"dimension": "region", "segment": "south"},
        "trace": {"form": "names", "action": CUTS[2], "variant": 0, "days_before": 3},
    }
    applied, planted, _, _, _ = plant(
        "red_herring_trace", "sales", params, toy_config, toy_db, tmp_path
    )
    assert applied.labels.cause_type == "no_real_change" and planted
    assert "south" in applied.extra_changes[0]["summary"]


DIMS = {
    "olist": ["customer_state", "seller_state", "payment_type", "product_category", "price_band"],
    "online_retail": ["market", "customer_type", "basket_value", "basket_size"],  # D-076
}
BANKS = [(name, key) for name in sorted(DIMS) for key in sorted(paraphrases(name))]


def test_every_real_dataset_has_a_phrase_bank():
    assert {name for name, _ in BANKS} == set(DIMS)
    # online_retail: a paraphrase for both big markets, both customer types, two bands
    retail = {key for name, key in BANKS if name == "online_retail"}
    assert {
        ("market", "United Kingdom"),
        ("market", "Europe"),
        ("customer_type", "registered"),
        ("customer_type", "guest"),
    } <= retail
    assert sum(kind in ("basket_value", "basket_size") for kind, _ in retail) >= 2


@pytest.mark.parametrize(("name", "key"), BANKS)
def test_b1plus_cannot_read_a_paraphrase(name, key):
    config = load_config(paths.dataset_dir(name))
    kind, segment = key
    dims = dimensions_of(name, kind, DIMS[name])
    found = [seg(d, segment) for d in dims]
    assert dims
    for variant in range(len(paraphrases(name)[key])):
        for d in dims:
            text = f"{CUTS[0]} {phrase(d, segment, 'paraphrase', variant, config)}"
            assert linked_pairs(text, found, config) == [], text


@pytest.mark.parametrize(("name", "key"), BANKS)
def test_b1plus_reads_the_names_form(name, key):
    config = load_config(paths.dataset_dir(name))
    kind, segment = key
    for d in dimensions_of(name, kind, DIMS[name]):
        text = f"{CUTS[0]} {phrase(d, segment, 'names', 0, config)}"
        got = {(p.dimension, p.segment) for p in linked_pairs(text, [seg(d, segment)], config)}
        assert got == {(d, segment)}, text


def test_background_gains_harmless_business_entries_and_keeps_the_old_ones():
    config = olist()
    owners = yaml.safe_load((paths.context_src_dir("olist") / "owners.yaml").read_text())
    old = background_changelog(config, owners, seed=7)
    drawn = _draw_background(config, owners, seed=7)
    extra = background_business(config, owners, seed=7)
    assert len(extra) == 60 and all(e["kind"] == "business_change" for e in extra)
    assert all(any(e["summary"].startswith(h) for h in HARMLESS) for e in extra)
    assert extra == background_business(config, owners, seed=7)  # reproducible
    assert {form for _, form, _ in drawn} == {"names", "paraphrase"}
    assert all("form" not in e for e in extra)  # the log never says which form it is
    assert len(old) == 80
