from datetime import date

import pytest
from pydantic import ValidationError

from agent.record import Alert, Investigation


def test_alert_rejects_a_sunday():  # Review Focus 1
    with pytest.raises(ValidationError, match="2018-05-14"):  # the message names that week's Monday
        Alert(metric="orders", week_start=date(2018, 5, 20))


def test_alert_accepts_a_monday():
    assert Alert(metric="orders", week_start=date(2018, 5, 21)).week_start == date(2018, 5, 21)


def test_a_new_investigation_is_empty():
    inv = Investigation(dataset="toy", alert=Alert(metric="sales", week_start=date(2024, 6, 24)))
    assert inv.baseline is None and inv.checks == [] and inv.routing is None
