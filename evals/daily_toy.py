"""Ten daily cases on the toy shop (decision D-080): one per kind of cause, each a small
change to a copy of the toy data, with the answer it should get. SIMULATED, like the shop.
They check that the daily path works end to end; they are not scored cases.
"""

import dataclasses
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

import duckdb
from pydantic import BaseModel

from agent.calendar import Event
from agent.config import DatasetConfig
from agent.context import RunContext, open_context
from agent.record import Alert, CauseType
from evals.simulate import build_context

DAY = date(2024, 6, 26)  # a Wednesday, 25 weeks into the data
BEFORE = DAY - timedelta(days=1)


class Expect(BaseModel):
    cause_type: CauseType
    owner: list[str]
    why: str = "unknown"  # a cause id from semantic/causes.yaml, when the cause was planted
    dimension: str | None = None  # the segment that should be named, for a business cause
    segment: str | None = None
    first_low_day: date | None = None  # what the timing tool should say of that segment


class DailyCase(BaseModel):
    name: str
    alert: Alert
    expect: Expect
    sql: str | None = None  # run on a writable copy of the database
    dashboard: tuple[str, str] | None = None  # text replaced in the metric's dashboard query
    event: Event | None = None  # a calendar event the run knows of


def _on(first: date, last: date) -> str:
    return f"CAST(sold_at AS DATE) BETWEEN DATE '{first.isoformat()}' AND DATE '{last.isoformat()}'"


def _case(name: str, cause: CauseType, owner: list[str], metric: str = "sales", **kw) -> DailyCase:
    where = {k: kw.pop(k) for k in ("dimension", "segment", "first_low_day", "why") if k in kw}
    return DailyCase(
        name=name,
        alert=Alert(metric=metric, week_start=DAY),
        expect=Expect(cause_type=cause, owner=owner, **where),
        **kw,
    )


# Twenty sales a day are too few to tell a shift in mix from noise, so the mix-shift case first
# makes the shop ten times busier, with each region's late share the same every day.
BUSIER = """
INSERT INTO sales SELECT sale_id + n * 1000000, sold_at, region, channel, amount, late
FROM sales, range(1, 10) AS t(n);
UPDATE sales SET late = steady.late FROM (
    SELECT sale_id, row_number() OVER (PARTITION BY region, CAST(sold_at AS DATE) ORDER BY sale_id)
        % CASE region WHEN 'north' THEN 5 ELSE 20 END = 0 AS late
    FROM sales
) AS steady WHERE sales.sale_id = steady.sale_id;
"""
NORTH_70 = "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 AND "


def daily_cases() -> list[DailyCase]:
    business: CauseType = "internal_business_change"
    today = _on(DAY, DAY)
    north = {"dimension": "region", "segment": "north"}
    return [
        _case(
            "one_segment",
            business,
            ["regional-sales"],
            sql=NORTH_70 + today,
            first_low_day=DAY,
            **north,
        ),
        _case(
            "one_segment_since_the_day_before",
            business,
            ["regional-sales"],
            sql=NORTH_70 + _on(BEFORE, DAY),
            first_low_day=BEFORE,
            **north,
        ),
        _case(
            "two_dimensions",
            business,
            ["regional-sales"],
            sql=f"DELETE FROM sales WHERE region = 'north' AND channel = 'web' AND {today}",
            **north,
        ),
        _case(
            "missing_day",
            "pipeline_data_bug",
            ["shop-data"],
            sql=f"DELETE FROM sales WHERE {today}",
            why="missing_load",
        ),
        _case(
            "duplicate_day",
            "pipeline_data_bug",
            ["shop-data"],
            sql=f"INSERT INTO sales SELECT * FROM sales WHERE {today}",
            why="duplicate_load",
        ),
        _case(
            "unit_change",
            "pipeline_data_bug",
            ["shop-data"],
            "takings",
            sql=f"UPDATE sales SET amount = amount * 100 WHERE {today}",
            why="unit_change",
        ),
        _case(
            "mix_shift",
            business,
            ["regional-sales"],
            "late_share",
            # 70% of south gone, late and on time alike: north, late most, weighs more
            sql=BUSIER + "DELETE FROM sales WHERE region = 'south' "
            f"AND (sale_id + sale_id // 1000000) % 10 < 7 AND {today}",
            dimension="region",
            segment="south",
        ),
        _case(
            "dashboard_filter",
            "dashboard_logic_bug",
            ["shop-bi"],
            dashboard=("GROUP BY 1", f"AND NOT ({today} AND region = 'north')\nGROUP BY 1"),
        ),
        _case(
            "event_day",
            "external_event",
            ["sales-analytics"],
            sql=f"DELETE FROM sales WHERE sale_id % 10 < 5 AND {today}",
            event=Event(id="toy-day", name="SIMULATED toy event", start=DAY, end=DAY, source="toy"),
        ),
        _case("quiet_day", "no_real_change", [], why="none"),
    ]


@contextmanager
def open_case(
    case: DailyCase, db: Path, config: DatasetConfig, dataset_dir: Path, folder: Path
) -> Iterator[RunContext]:
    """Build the case in `folder` from a copy of `db` and open it read-only."""
    folder.mkdir(parents=True)
    copy = folder / "case.duckdb"
    shutil.copy(db, copy)
    dashboards = folder / "dashboards"
    shutil.copytree(dataset_dir / "dashboards", dashboards)
    if case.dashboard:
        path = dashboards / f"{case.alert.metric}.sql"
        path.write_text(path.read_text(encoding="utf-8").replace(*case.dashboard), encoding="utf-8")
    with duckdb.connect(str(copy)) as con:
        if case.sql:
            con.execute(case.sql)
        build_context(con, config, dataset_dir / "context", folder / "context", seed=1)
    with open_context(copy, config, folder / "context", dashboards) as ctx:
        yield dataclasses.replace(ctx, events=[case.event]) if case.event else ctx
