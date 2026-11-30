import pytest

from agent.adtributor import (
    RatioCell,
    explained_shares,
    js_surprise,
    rank_additive,
    rank_ratio,
    ratio_parts,
)


def test_js_surprise_zero_when_shares_equal():
    assert js_surprise(0.3, 0.3) == 0


def test_js_surprise_handles_zero():
    assert js_surprise(0.0, 0.2) > 0 and js_surprise(0.2, 0.0) > 0
    assert js_surprise(0.0, 0.0) == 0


def test_js_surprise_is_symmetric():
    assert js_surprise(0.5, 0.2) == pytest.approx(js_surprise(0.2, 0.5))


def test_single_segment_drop_is_ranked_first():
    dims = {
        "region": {"north": (100, 40), "south": (60, 60), "east": (40, 40)},
        "channel": {"web": (130, 91), "app": (70, 49)},  # the same -60, spread evenly over channel
    }
    r = rank_additive(dims)
    assert (r[0].dimension, r[0].segment) == ("region", "north")
    assert r[0].explained_share == pytest.approx(1.0)
    assert r[0].surprise > 0
    # channel shares did not move, so its segments have no surprise and come after
    assert [(i.dimension, i.surprise) for i in r[1:]] == [("channel", 0.0), ("channel", 0.0)]


def test_within_a_dimension_largest_share_first():
    dims = {"region": {"north": (100, 70), "south": (100, 50), "east": (100, 100)}}
    assert [i.segment for i in rank_additive(dims)] == ["south", "north"]


def test_segments_below_ten_percent_are_dropped():
    # east explains 5% of the drop: too small to be named
    dims = {"region": {"north": (100, 5), "east": (100, 95), "south": (100, 100)}}
    assert [i.segment for i in rank_additive(dims)] == ["north"]


def test_shares_within_a_dimension_sum_to_one():
    shares = explained_shares({"north": (100, 40), "south": (60, 70), "east": (40, 30)})
    assert sum(shares.values()) == pytest.approx(1.0)
    assert shares["south"] == pytest.approx(-10 / 60)  # south rose while the total fell


def test_no_change_returns_empty():  # Review Focus 5
    assert rank_additive({"region": {"north": (10, 10)}}) == []


def test_segment_new_in_alert_week():  # Review Focus 3
    r = rank_additive({"region": {"north": (100, 60), "new": (0, 5)}})
    assert r[0].segment == "north"


def test_segment_gone_in_alert_week():  # Review Focus 3
    r = rank_additive({"region": {"north": (100, 100), "old": (20, 0)}})
    assert [(i.segment, i.explained_share) for i in r] == [("old", 1.0)]


def test_a_rise_is_attributed_too():
    r = rank_additive({"region": {"north": (100, 200), "south": (100, 105)}})
    assert r[0].segment == "north" and r[0].explained_share == pytest.approx(100 / 105)


# --- ratio metrics: mix against within -------------------------------------------------


def test_parts_sum_to_the_change():
    cells = {"north": RatioCell(20, 100, 30, 100), "south": RatioCell(5, 100, 5, 50)}
    r0, r1 = 25 / 200, 35 / 150
    parts = ratio_parts(cells)
    assert sum(w + m for w, m in parts.values()) == pytest.approx(r1 - r0)


def test_pure_within_shift():  # north's rate doubles, shares unchanged
    items, mech = rank_ratio(
        {"region": {"north": RatioCell(20, 100, 40, 100), "south": RatioCell(5, 100, 5, 100)}}
    )
    assert mech == "within" and items[0].segment == "north" and items[0].mechanism == "within"
    assert items[0].explained_share == pytest.approx(1.0)


def test_pure_mix_shift():  # every rate unchanged, the low-rate segment shrinks
    items, mech = rank_ratio(
        {"region": {"north": RatioCell(20, 100, 20, 100), "south": RatioCell(5, 100, 1, 20)}}
    )
    assert mech == "mix" and {i.mechanism for i in items} == {"mix"}
    parts = ratio_parts({"north": RatioCell(20, 100, 20, 100), "south": RatioCell(5, 100, 1, 20)})
    assert parts["north"] == (0.0, pytest.approx(0.025))
    assert parts["south"] == (0.0, pytest.approx(0.025))


def test_segment_absent_from_baseline():  # Review Focus 3: den0 == 0
    cells = {"north": RatioCell(20, 100, 20, 100), "new": RatioCell(0, 0, 5, 20)}
    parts = ratio_parts(cells)
    assert sum(w + m for w, m in parts.values()) == pytest.approx(25 / 120 - 0.2)
    items, _ = rank_ratio({"region": cells})
    assert items[0].segment == "new"


def test_segment_absent_from_alert_week():  # Review Focus 3: den1 == 0
    cells = {"north": RatioCell(20, 100, 30, 100), "old": RatioCell(5, 50, 0, 0)}
    parts = ratio_parts(cells)
    assert sum(w + m for w, m in parts.values()) == pytest.approx(0.3 - 25 / 150)


def test_no_ratio_change_returns_none():  # Review Focus 5
    assert rank_ratio({"region": {"north": RatioCell(10, 100, 20, 200)}}) == ([], None)


def test_mechanism_comes_from_the_top_dimension():
    dims = {
        "region": {"north": RatioCell(20, 100, 20, 100), "south": RatioCell(5, 100, 1, 20)},
        "channel": {"web": RatioCell(15, 100, 12, 70), "app": RatioCell(10, 100, 9, 50)},
    }
    items, mech = rank_ratio(dims)
    assert items[0].dimension == "region" and mech == "mix"
