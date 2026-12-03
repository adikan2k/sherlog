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
