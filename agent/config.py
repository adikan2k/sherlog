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


class TableConfig(BaseModel):
    """One raw CSV file and the table it is loaded into."""

    file: str
    expected_rows: int | None = None  # checked at load time when given
    primary_key: list[str] | None = None  # checked for uniqueness when given
    types: dict[str, str] = {}  # column -> SQL type, for columns the CSV reader should not guess


class PipelineConfig(BaseModel):
    """How one table gets loaded day by day. Used by the data checks and the pipeline log."""

    table: str
    rows_sql: str  # a SELECT returning the table's rows plus a `load_date` DATE column
    numeric_columns: list[str] = []  # columns whose typical size is checked for unit changes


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
        return self


class DatasetConfig(BaseModel):
    """Everything Sherlog knows about one dataset."""

    dataset: str
    data_start: date  # the Monday of the first full week of data
    data_end: date  # the Monday of the last full week of data
    tables: dict[str, TableConfig]
    views: dict[str, str] = {}  # view name -> SELECT statement
    pipelines: dict[str, PipelineConfig] = {}
    metrics: dict[str, MetricConfig] = {}

    @model_validator(mode="after")
    def _check_references(self):
        for label, day in (("data_start", self.data_start), ("data_end", self.data_end)):
            if day.weekday() != 0:
                raise ValueError(f"{label} {day} must be a Monday")
        if self.data_start > self.data_end:
            raise ValueError("data_start must not be after data_end")
        for name, pipeline in self.pipelines.items():
            if pipeline.table not in self.tables:
                raise ValueError(f"pipeline {name}: unknown table {pipeline.table}")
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
