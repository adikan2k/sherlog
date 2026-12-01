"""B1+'s rule that links a change-log entry to the segments it names (D-062)."""

from agent import paths
from agent.config import load_config
from agent.links import linked_pairs
from agent.record import Pair, SegmentFinding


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


OLIST = [seg("customer_state", s) for s in ("SP", "RJ", "MT", "MS", "PA", "PR", "ES")] + [
    seg("seller_state", "SP"),
    seg("payment_type", "credit_card"),
    seg("payment_type", "boleto"),
    seg("product_category", "health_beauty"),
    seg("product_category", "auto"),
    seg("product_category", "(missing)"),
]


def olist():
    return load_config(paths.dataset_dir("olist"))


def pairs(text):
    return {(p.dimension, p.segment) for p in linked_pairs(text, OLIST, olist())}


def test_a_state_name_names_both_state_dimensions():
    assert pairs("Ended free shipping for São Paulo") == {
        ("customer_state", "SP"),
        ("seller_state", "SP"),
    }


def test_accents_and_case_are_ignored_for_names():
    assert ("customer_state", "SP") in pairs("new carrier in sao paulo")


def test_a_code_must_be_a_whole_word_in_its_own_case():
    assert ("customer_state", "SP") in pairs("Courier change for SP and RJ")
    assert pairs("A spa day; esp. for the team; parked in the sp lot") == set()


def test_a_name_inside_a_longer_name_does_not_count():
    assert pairs("Faster delivery to Mato Grosso do Sul") == {("customer_state", "MS")}


def test_para_is_not_found_inside_parana():
    assert pairs("Promotion for Paraná customers") == {("customer_state", "PR")}


def test_codes_written_as_words():
    assert pairs("Raised the credit card fee; health beauty bundle") == {
        ("payment_type", "credit_card"),
        ("product_category", "health_beauty"),
    }


def test_a_word_inside_another_word_does_not_count():
    assert pairs("Automatic retries; espírito santo office") == {("customer_state", "ES")}


def test_only_segments_of_this_scan_are_linked():
    found = [seg("region", "north"), seg("channel", "web")]
    toy = load_config(paths.repo_root() / "tests" / "fixtures" / "toy")
    got = linked_pairs("Paused the north web campaign; south untouched", found, toy)
    assert got == [
        Pair(dimension="region", segment="north"),
        Pair(dimension="channel", segment="web"),
    ]
