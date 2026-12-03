"""The v2 report's two extra tables (D-086), computed from the run's saved scores."""

from scripts.v2_extra import named_wrong, owner_by_top_segment, report
from tests.test_eval_runner import kind_score

OWNERS = {"region": "regional-sales", "channel": "digital"}
BUSINESS = "internal_business_change"


def test_a_routed_owner_the_top_segment_does_not_point_to_counts_as_wrong():
    agrees = kind_score(
        "c1", "agent", BUSINESS, BUSINESS, b1_where="region = north", b1_owners=["regional-sales"]
    )
    differs = kind_score(
        "c2", "agent", BUSINESS, BUSINESS, b1_where="channel = web", b1_owners=["regional-sales"]
    )
    out = owner_by_top_segment([agrees, differs], OWNERS)
    assert [s.owner_ok for s in out] == [True, False]
    assert out[0] is agrees  # untouched when the two agree


def test_named_wrong_counts_only_a_named_cause_that_misled():
    quiet = "no_real_change"
    led = kind_score("d1", "agent", BUSINESS, BUSINESS, misled=True)
    silent = kind_score("d1", "b1plus", BUSINESS, quiet, misled=True)  # missed, named nothing
    right = kind_score("d1", "agent", BUSINESS, BUSINESS, misled=False)
    other = kind_score("c1", "agent", BUSINESS, BUSINESS)  # not a decoy or quiet case
    assert [named_wrong(s) for s in (led, silent, right, other)] == [True, False, False, None]


def test_the_report_gives_the_split_under_both_counts_and_named_wrong():
    scores = [
        kind_score("n1", "b1plus", BUSINESS, BUSINESS, earned=False, b1_where="region = north"),
        kind_score(
            "n1",
            "agent",
            BUSINESS,
            BUSINESS,
            earned=False,
            b1_where="channel = web",
            b1_owners=["regional-sales"],
            misled=True,
        ),
        kind_score("n1", "b0", BUSINESS, BUSINESS, earned=False),
        kind_score("n1", "cascade", BUSINESS, BUSINESS, earned=False),
    ]
    text = report(scores, OWNERS)
    assert "## Owner split, counted by the report's top segment (F-029)" in text
    assert "## Named a wrong cause on decoy and quiet cases" in text
    at = text.index("counted by the report's top segment (F-029)")
    assert "| noticed | 1 | 0.00 | 1.00 | -1.00" in text[at:]
