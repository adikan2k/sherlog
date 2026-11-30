import pytest

from agent.stats import change, median, robust_band


def test_median():
    assert median([3, 1, 2]) == 2
    assert median([4, 1, 3, 2]) == 2.5


def test_median_of_nothing_is_an_error():
    with pytest.raises(ValueError):
        median([])


def test_change():
    assert change(80, 100, "relative") == pytest.approx(-0.2)
    assert change(0.19, 0.056, "points") == pytest.approx(0.134)


def test_robust_band():
    b = robust_band([0.0, 0.1, -0.1, 0.2, -0.2])
    assert (b.centre, b.spread) == (0.0, pytest.approx(0.14826))
    assert (b.low, b.high) == (pytest.approx(-0.44478), pytest.approx(0.44478))


def test_band_follows_an_off_centre_history():
    # steady growth: every week about 5% up on its baseline
    b = robust_band([0.04, 0.05, 0.06, 0.05, 0.05])
    assert b.centre == pytest.approx(0.05)
    assert b.low > 0.0


def test_one_wild_week_does_not_stretch_the_band():
    assert robust_band([0.0, 0.1, -0.1, 0.2, -0.2] * 3 + [5.0]).high < 0.6
