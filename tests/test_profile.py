"""The column profile and shortlist (D-091): code decides which columns may be scanned."""

from datetime import date, timedelta

import duckdb
import pytest

from agent.config import MetricConfig
from agent.period import Period
from agent.profile import MAX_DISTINCT, profile_columns, shortlist

WEEK = date(2018, 3, 5)
PERIOD = Period("week")


def _metric(**changes) -> MetricConfig:
    fields = {
        "name": "sales",
        "version": 1,
        "valid_from": date(2017, 1, 2),
        "kind": "sum",
        "source": "facts",
        "date_column": "day",
        "numerator": "SUM(amount)",
        "filter": "flag = 1",
        "dimensions": ["state"],
        "depends_on": ["facts"],
    }
    return MetricConfig(**{**fields, **changes})


@pytest.fixture
def con():
    """Every column a reason to be kept or dropped. 10 rows a day over the history, and a
    week of rows in WEEK itself carrying a value of `band` the history never has."""
    c = duckdb.connect()
    c.execute(
        "CREATE TABLE facts (day DATE, order_id VARCHAR, state VARCHAR, city VARCHAR, "
        "state_copy VARCHAR, status VARCHAR, note VARCHAR, amount DOUBLE, flag INTEGER, "
        "band VARCHAR)"
    )
    rows, i = [], 0
    first = WEEK - PERIOD.history
    for d in range((WEEK - first).days + 7):
        day = first + timedelta(days=d)
        for _ in range(10):
            state = "S" + str((i % 6) // 2)
            rows.append(
                (
                    day,
                    f"o{i}",
                    state,
                    "C" + str(i % 6),  # each city is in one state: it rolls up into it
                    state,  # a near-copy of state
                    "ok",  # one value
                    "n" if i % 5 == 0 else None,  # 80% empty
                    float(i % 7),
                    1,
                    "new" if day >= WEEK else "B" + str(i % 4),
                )
            )
            i += 1
    c.executemany("INSERT INTO facts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    yield c
    c.close()


def test_shortlist_keeps_usable_columns_and_says_why_others_left(con):
    assert [p.name for p in shortlist(con, _metric(), WEEK, PERIOD)] == ["state", "band"]
    why = {p.name: p.dropped for p in profile_columns(con, _metric(), WEEK, PERIOD)}
    assert why["order_id"] == "identifier"
    assert why["status"] == "constant"
    assert why["note"] == "mostly empty"
    assert why["city"] == "rolls up into state"
    assert why["state_copy"] == "rolls up into state"  # a near-copy: the first in view order stays
    assert why["state"] is None and why["band"] is None


def test_the_metrics_own_columns_are_never_shortlisted(con):  # Review Focus 3
    why = {p.name: p.dropped for p in profile_columns(con, _metric(), WEEK, PERIOD)}
    assert why["day"] == why["amount"] == why["flag"] == "metric"
    ratio = _metric(kind="ratio", numerator="SUM(flag)", denominator="COUNT(*)", filter=None)
    assert "flag" not in [p.name for p in shortlist(con, ratio, WEEK, PERIOD)]


def test_the_alert_week_is_never_profiled(con):  # Review Focus 2
    band = next(p for p in profile_columns(con, _metric(), WEEK, PERIOD) if p.name == "band")
    assert "new" not in band.examples and band.distinct == 4
    assert band.examples == ["B0", "B1", "B2", "B3"]  # the most common first, then by name


def test_a_column_with_too_many_values_is_dropped():
    c = duckdb.connect()
    c.execute("CREATE TABLE facts (day DATE, amount DOUBLE, flag INTEGER, wide VARCHAR)")
    day = WEEK - timedelta(days=7)
    values = [(day, 1.0, 1, f"w{i % (MAX_DISTINCT + 1)}") for i in range(2 * (MAX_DISTINCT + 1))]
    c.executemany("INSERT INTO facts VALUES (?, ?, ?, ?)", values)
    (wide,) = [p for p in profile_columns(c, _metric(), WEEK, PERIOD) if p.name == "wide"]
    assert wide.distinct == MAX_DISTINCT + 1 and wide.dropped == "too many values"


def test_a_nearly_constant_column_does_not_swallow_the_shortlist():  # final review I1
    """A flag on 99.5% of rows was the coarsest column every other one 'rolled up into'."""
    c = duckdb.connect()
    c.execute(
        "CREATE TABLE facts (day DATE, amount DOUBLE, flag INTEGER, state VARCHAR, "
        "channel VARCHAR, currency VARCHAR)"
    )
    day, rows = WEEK - timedelta(days=7), []
    for i in range(1000):
        rows.append(
            (day, 1.0, 1, "S" + str(i % 6), "C" + str((i // 6) % 3), "EUR" if i < 5 else "USD")
        )
    c.executemany("INSERT INTO facts VALUES (?, ?, ?, ?, ?, ?)", rows)
    why = {p.name: p.dropped for p in profile_columns(c, _metric(), WEEK, PERIOD)}
    assert why["currency"] == "nearly constant"
    assert why["state"] is None and why["channel"] is None
