"""The v2 report's two extra tables (D-086), computed from the run's saved scores."""

from scripts.v2_extra import owner_by_top_segment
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
