from datetime import date

from agent.period import check_start
from agent.record import Alert, Investigation


def test_a_weekly_alert_on_a_sunday_is_refused_where_it_enters():  # Review Focus 1
    assert "2018-05-14" in check_start("week", date(2018, 5, 20))  # names that week's Monday


def test_alert_accepts_a_monday():
    assert Alert(metric="orders", week_start=date(2018, 5, 21)).week_start == date(2018, 5, 21)


def test_a_new_investigation_is_empty():
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=date(2024, 6, 24)))
    assert inv.baseline is None and inv.checks == [] and inv.routing is None
