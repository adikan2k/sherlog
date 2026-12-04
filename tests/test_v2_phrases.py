"""The v2 cases' messy change notes (D-086). B1+'s keyword rule (D-062) must read none of
them, and a note carries no structured hint: no dimension in its object, no owner as its
team."""

import random
from datetime import date

import pytest
import yaml

from agent import paths
from agent.config import load_config
from agent.links import linked_pairs
from evals.phrases import messy_actions, messy_note, messy_phrase, messy_text, messy_words
from tests.test_traces import seg


def olist():
    return load_config(paths.dataset_dir("olist"))


def _every_segment(config) -> list:
    """A finding for every segment any phrase file or alias list names, in every dimension
    that could hold it: the keyword rule then has every name to look for."""
    old = yaml.safe_load(
        (paths.repo_root() / "evals/datasets/olist_phrases.yaml").read_text(encoding="utf-8")
    )
    names = {str(s) for kind in old["paraphrases"].values() for s in kind}
    names |= {str(s) for d in messy_words(config).values() for s in d}
    names |= {s for d in config.aliases.values() for s in d}
    dims = sorted({d for m in config.metrics.values() for d in m.dimensions})
    return [seg(d, s) for d in dims for s in sorted(names)]


MESSY = [
    (d, s, words)
    for d, segments in messy_words(olist()).items()
    for s, forms in segments.items()
    for words in forms
]


def test_there_is_a_messy_form_for_both_kinds_of_state_and_every_other_dimension():
    words = messy_words(olist())
    assert set(words) == {
        "customer_state",
        "seller_state",
        "payment_type",
        "product_category",
        "price_band",
    }
    assert set(words["customer_state"]) == set(words["seller_state"])
    assert all(len(forms) >= 2 for d in words.values() for forms in d.values())


@pytest.mark.parametrize(("dimension", "segment", "words"), MESSY)
def test_the_keyword_rule_reads_no_messy_phrase(dimension, segment, words):
    config = olist()
    found = _every_segment(config)
    for kind in ("cuts", "reasons", "loud"):
        for action in messy_actions(config, kind):
            text = action.format(who=words, when="the other day")
            assert linked_pairs(text, found, config) == [], text


def test_the_keyword_rule_reads_no_whole_messy_note():
    config = olist()
    found = _every_segment(config)
    rng = random.Random(7)
    for _ in range(300):
        dimension = rng.choice(sorted(messy_words(config)))
        segment = rng.choice(sorted(messy_words(config)[dimension]))
        who = messy_phrase(dimension, segment, rng, config)
        kind = rng.choice(["cuts", "reasons", "loud"])
        text = messy_text(rng.choice(messy_actions(config, kind)), who, rng, config)
        assert who in text
        assert linked_pairs(text, found, config) == [], text


def test_a_messy_note_names_no_dimension_and_no_owner():
    owners = yaml.safe_load(
        (paths.context_src_dir("olist") / "owners.yaml").read_text(encoding="utf-8")
    )
    note = messy_note(date(2018, 5, 21), "x", 2)
    assert note["object"] == "business:general"
    assert note["team"] not in set(owners["dimensions"].values())
    assert note["kind"] == "business_change"
    assert note["simulated"] is True
    assert note["date"] == "2018-05-19"
    assert note["summary"] == "x"


def test_messy_phrase_comes_from_the_case_seed():
    config = olist()
    a = messy_phrase("seller_state", "SP", random.Random(3), config)
    b = messy_phrase("seller_state", "SP", random.Random(3), config)
    assert a == b
    assert a in messy_words(config)["seller_state"]["SP"]


def test_a_segment_with_no_messy_form_is_refused():
    with pytest.raises(KeyError):
        messy_phrase("seller_state", "AC", random.Random(1), olist())


# --- olist_wide (D-091): Olist's phrases plus the four cause columns ----------------------

WIDE_CAUSES = ("installments_band", "review_score", "weight_band", "freight_band")


def olist_wide():
    return load_config(paths.dataset_dir("olist_wide"))


def _every_wide_segment(config) -> list:
    """`_every_segment`, with the cause columns scanned too, as the scan and pick rows do."""
    found = _every_segment(config)
    names = sorted({s.segment for s in found})
    return found + [seg(d, s) for d in WIDE_CAUSES for s in names]


WIDE_MESSY = [
    (d, s, words)
    for d, segments in messy_words(olist_wide()).items()
    for s, forms in segments.items()
    for words in forms
]


def test_olist_wide_has_olists_messy_forms_and_every_cause_column_segment():
    wide, base = messy_words(olist_wide()), messy_words(olist())
    assert {d: v for d, v in wide.items() if d not in WIDE_CAUSES} == base
    assert set(wide["installments_band"]) == {"1", "2-3", "4-6", "7-10", "11+"}
    assert set(wide["review_score"]) == {"1", "2", "3", "4", "5"}
    assert set(wide["weight_band"]) == {"0-300g", "300g-1kg", "1-3kg", "3-10kg", "10kg+"}
    assert set(wide["freight_band"]) == {"0-10", "10-15", "15-20", "20-30", "30+"}
    forms = [f for d in WIDE_CAUSES for fs in wide[d].values() for f in fs]
    assert all(len(fs) >= 2 for d in WIDE_CAUSES for fs in wide[d].values())
    assert not any(c.isdigit() for f in forms for c in f)


@pytest.mark.parametrize(("dimension", "segment", "words"), WIDE_MESSY)
def test_the_keyword_rule_reads_no_olist_wide_phrase(dimension, segment, words):
    config = olist_wide()
    found = _every_wide_segment(config)
    for kind in ("cuts", "reasons", "loud"):
        for action in messy_actions(config, kind):
            text = action.format(who=words, when="the other day")
            assert linked_pairs(text, found, config) == [], text


def test_the_keyword_rule_reads_no_whole_olist_wide_note():
    config = olist_wide()
    found = _every_wide_segment(config)
    words = messy_words(config)
    rng = random.Random(11)
    for _ in range(300):
        dimension = rng.choice(sorted(words))
        segment = rng.choice(sorted(words[dimension]))
        who = messy_phrase(dimension, segment, rng, config)
        kind = rng.choice(["cuts", "reasons", "loud"])
        text = messy_text(rng.choice(messy_actions(config, kind)), who, rng, config)
        assert linked_pairs(text, found, config) == [], text
