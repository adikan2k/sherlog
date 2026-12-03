"""Reads a dataset's two YAML files into checked Python objects (decision D-016).

Everything that is specific to one dataset lives in those files: table names,
joins, date columns, metric definitions. The rest of the code only ever sees
the objects defined here, so it never names a table or a column itself.
"""

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, model_validator

from agent.period import Grain


class TableConfig(BaseModel):
    """One raw CSV file and the table it is loaded into, or a landing folder of Parquet files
    that the table is a view over (D-082: data that arrives a day at a time)."""

    file: str  # for a landing table, a glob relative to the landing folder
    source: Literal["csv", "landing"] = "csv"
    expected_rows: int | None = None  # checked at load time when given
    primary_key: list[str] | None = None  # checked for uniqueness when given
    types: dict[str, str] = {}  # column -> SQL type, for columns the CSV reader should not guess


class ReplayConfig(BaseModel):
    """How a replay lands this dataset a day at a time (D-082)."""

    table: str  # a landing table
    day_column: str  # the archive's DATE column that places a row on a day


class PipelineConfig(BaseModel):
    """How one table gets loaded day by day. Used by the data checks and the pipeline log."""

    table: str
    rows_sql: str  # a SELECT returning the table's rows plus a `load_date` DATE column
    numeric_columns: list[str] = []  # columns whose typical size is checked for unit changes
    time_column: str | None = None  # a TIMESTAMP column of rows_sql, for the time-of-day check


class MetricVersion(BaseModel):
    """A later definition of a metric (decision D-027). A field left as None is unchanged."""

    version: int
    valid_from: date  # the first day this version is in force
    numerator: str | None = None
    denominator: str | None = None
    filter: str | None = None


class MetricConfig(BaseModel):
    """One metric: an aggregate (or one aggregate divided by another) over a view."""

    name: str
    version: int
    valid_from: date
    kind: Literal["count", "sum", "ratio"]
    source: str  # the view to read from
    date_column: str  # the DATE column of that view that places a row in a week
    numerator: str  # an aggregate expression, for example COUNT(*)
    denominator: str | None = None  # only for a ratio
    filter: str | None = None  # an optional WHERE condition
    change_as: Literal["relative", "points"] = "relative"
    dimensions: list[str]  # columns of the view the metric may be cut by
    depends_on: list[str]  # tables the metric is built from
    versions: list[MetricVersion] = []  # later definitions, oldest first
    contrib_k: float | None = (
        None  # the contribution test's threshold, set on clean data (D-045); None = off
    )
    share_k: float | None = None  # the share-shift test's threshold, set the same way (D-057)
    claim_k: float | None = None  # the bar for a segment a business entry names (D-064)
    lead_k: float | None = None  # the bar for the agent's one written lead (D-071)

    @model_validator(mode="after")
    def _check_shape(self):
        if self.kind == "ratio" and not self.denominator:
            raise ValueError(f"metric {self.name}: a ratio needs a denominator")
        if self.kind != "ratio" and self.denominator:
            raise ValueError(f"metric {self.name}: only a ratio may have a denominator")
        if self.change_as == "points" and self.kind != "ratio":
            raise ValueError(f"metric {self.name}: change_as points is only for a ratio")
        if not self.dimensions:
            raise ValueError(f"metric {self.name}: needs at least one dimension")
        previous = self.valid_from
        for v in self.versions:
            if v.valid_from <= self.valid_from:
                raise ValueError(f"metric {self.name}: version {v.version} valid_from is too early")
            if v.valid_from < previous:
                raise ValueError(f"metric {self.name}: versions must be in date order")
            previous = v.valid_from
        return self


def resolve(m: MetricConfig, day: date) -> MetricConfig:
    """The metric as defined on `day`: its fields with every version in force applied."""
    fields = {}
    for v in m.versions:
        if v.valid_from > day:
            break
        fields["version"] = v.version
        for name in ("numerator", "denominator", "filter"):
            value = getattr(v, name)
            if value is not None:
                fields[name] = value
    return m.model_copy(update=fields) if fields else m


def versions_in(m: MetricConfig, first: date, last: date) -> list[MetricVersion]:
    """Versions that take effect from `first` to `last`, both included."""
    return [v for v in m.versions if first <= v.valid_from <= last]


class DatasetConfig(BaseModel):
    """Everything Sherlog knows about one dataset."""

    dataset: str
    grain: Grain = "week"  # what an alert is about: a week or a day (D-080)
    data_start: date  # the Monday of the first full week of data; for days, the first full day
    data_end: date  # the Monday of the last full week of data; for days, the last full day
    tables: dict[str, TableConfig]
    views: dict[str, str] = {}  # view name -> SELECT statement
    pipelines: dict[str, PipelineConfig] = {}
    metrics: dict[str, MetricConfig] = {}
    # set for a daily dataset by its own backtest (D-080); None keeps BAND_K and SCAN_BAND_K
    band_k: float | None = None
    scan_band_k: float | None = None
    # a flagged segment must move the total by this many of its spreads (D-083); None: no rule
    scan_min_push: float | None = None
    false_alarm_budget: float = 0.10  # the most quiet periods a test may flag
    # dimension -> segment -> other names it is written as (D-062: the state names)
    aliases: dict[str, dict[str, list[str]]] = {}
    replay: ReplayConfig | None = None  # set only for a dataset that can be replayed (D-082)

    @model_validator(mode="after")
    def _check_references(self):
        for label, day in (("data_start", self.data_start), ("data_end", self.data_end)):
            if self.grain == "week" and day.weekday() != 0:
                raise ValueError(f"{label} {day} must be a Monday")
        if self.data_start > self.data_end:
            raise ValueError("data_start must not be after data_end")
        for name, pipeline in self.pipelines.items():
            if pipeline.table not in self.tables:
                raise ValueError(f"pipeline {name}: unknown table {pipeline.table}")
        if self.replay is not None:
            table = self.tables.get(self.replay.table)
            if table is None or table.source != "landing":
                raise ValueError(f"replay: {self.replay.table} is not a landing table")
            if not any(p.table == self.replay.table for p in self.pipelines.values()):
                raise ValueError(f"replay: no pipeline loads {self.replay.table}")
        for name, metric in self.metrics.items():
            if metric.source not in self.views:
                raise ValueError(f"metric {name}: unknown view {metric.source}")
            for table in metric.depends_on:
                if table not in self.tables:
                    raise ValueError(f"metric {name}: depends on unknown table {table}")
        return self


def load_config(dataset_dir: Path) -> DatasetConfig:
    """Read dataset.yaml and, if present, metrics.yaml from a dataset folder."""
    data = yaml.safe_load((dataset_dir / "dataset.yaml").read_text(encoding="utf-8"))
    metrics_file = dataset_dir / "metrics.yaml"
    metrics = {}
    if metrics_file.is_file():
        metrics = yaml.safe_load(metrics_file.read_text(encoding="utf-8")).get("metrics") or {}
    # In the file a metric's name is its key; copy it into the body so the object knows its name.
    data["metrics"] = {name: {"name": name, **body} for name, body in metrics.items()}
    return DatasetConfig.model_validate(data)
