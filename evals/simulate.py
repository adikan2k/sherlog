"""The simulated company context (decision D-017).

The real dataset comes with no change log, no pipeline log and no owners, so
this module makes them up, reproducibly from a seed, and says so: every line it
writes carries "simulated": true.

  background_changelog  80 unrelated entries, committed to context/<dataset>/
  pipeline_log          one row per pipeline per day, built from the database
                        being investigated, so it always agrees with it
  build_context         writes the three files a run reads into one folder
"""

import json
import random
import shutil
from collections.abc import Sequence
from datetime import datetime, time, timedelta
from pathlib import Path

import duckdb

from agent.config import DatasetConfig
from agent.corpus import corpus_docs
from agent.period import Period
from agent.retrieve import INDEX_FILE, build_index

KINDS = ["pipeline_deploy", "schema_change", "definition_change", "dashboard_edit"]
KIND_WEIGHTS = [4, 3, 1, 2]

# Harmless changes: each touches something real, none changes any number.
SUMMARIES = {
    "pipeline_deploy": [
        "Upgraded the loader's runtime to a new minor version",
        "Moved the nightly run to a new worker pool",
        "Added a retry on connection timeouts",
        "Tidied the log output",
        "Bumped a client library to a patch release",
    ],
    "schema_change": [
        "Added an index to speed up lookups",
        "Added a nullable audit column",
        "Renamed an internal staging column",
        "Updated column comments",
    ],
    "definition_change": [
        "Reworded the metric description; logic unchanged",
        "Linked the definition to the data dictionary",
        "Added an owner contact to the definition",
    ],
    "dashboard_edit": [
        "Changed chart colours",
        "Moved a tile on the weekly dashboard",
        "Fixed a typo in a chart title",
        "Added a filter control; the default view is unchanged",
    ],
}


def _last_day(config: DatasetConfig):
    """The last day of data: the Sunday that ends the last full week, for weekly data."""
    return Period(config.grain).end(config.data_end)


def _pick_object(kind: str, config: DatasetConfig, owners: dict, rng: random.Random):
    """(object, team) for an entry of this kind; the team is the object's owner."""
    if kind == "pipeline_deploy":
        name = rng.choice(sorted(config.pipelines))
        return f"pipeline:{name}", owners["pipelines"][name]
    if kind == "schema_change":
        name = rng.choice(sorted(config.tables))
        return f"table:{name}", owners["tables"][name]
    metric = rng.choice(sorted(config.metrics))
    if kind == "definition_change":
        return f"metric:{metric}", owners["metrics"][metric]
    dashboard = f"{metric}_{Period(config.grain).t('dashboard_suffix')}"
    team = owners.get("dashboards", {}).get(dashboard, owners["metrics"][metric])
    return f"dashboard:{dashboard}", team


def background_changelog(config: DatasetConfig, owners: dict, seed: int, n: int = 80) -> list[dict]:
    """n unrelated change-log entries spread over the data period, sorted by date."""
    rng = random.Random(f"{seed}:changelog")
    days = (_last_day(config) - config.data_start).days + 1
    entries = []
    for _ in range(n):
        kind = rng.choices(KINDS, weights=KIND_WEIGHTS)[0]
        obj, team = _pick_object(kind, config, owners, rng)
        entries.append(
            {
                "date": (config.data_start + timedelta(days=rng.randrange(days))).isoformat(),
                "kind": kind,
                "object": obj,
                "summary": rng.choice(SUMMARIES[kind]),
                "team": team,
                "simulated": True,
            }
        )
    entries.sort(key=lambda e: (e["date"], e["kind"], e["object"], e["summary"]))
    return [{"id": f"CHG-{i:04d}", **e} for i, e in enumerate(entries, start=1)]


def pipeline_log(con: duckdb.DuckDBPyConnection, config: DatasetConfig, seed: int) -> list[dict]:
    """One run per pipeline per day, from data_start to the end of the last week.

    Rows loaded are counted from the database itself. A day with no rows still
    gets a run, with 0 rows, as a scheduled job would. Start and finish times
    are made up from the seed.
    """
    runs = []
    for name, pipeline in config.pipelines.items():
        rng = random.Random(f"{seed}:{name}")
        counts = dict(
            con.execute(
                f"SELECT load_date, COUNT(*) FROM ({pipeline.rows_sql}) GROUP BY 1"
            ).fetchall()
        )
        day = config.data_start
        while day <= _last_day(config):
            rows = counts.get(day, 0)
            started = datetime.combine(day, time(2, 0)) + timedelta(minutes=rng.randint(0, 45))
            finished = started + timedelta(seconds=30 + rows // 5 + rng.randint(0, 60))
            runs.append(
                {
                    "pipeline": name,
                    "table": pipeline.table,
                    "run_date": day.isoformat(),
                    "status": "success",
                    "rows_loaded": rows,
                    "started_at": started.isoformat(),
                    "finished_at": finished.isoformat(),
                    "simulated": True,
                }
            )
            day += timedelta(days=1)
    return runs


def write_jsonl(path: Path, rows: Sequence[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row) + "\n" for row in rows)


def read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def build_context(
    con: duckdb.DuckDBPyConnection,
    config: DatasetConfig,
    src_dir: Path,
    out_dir: Path,
    seed: int,
    extra_changes: Sequence[dict] = (),
    pipeline_edits: Sequence[dict] = (),
    index_config: DatasetConfig | None = None,
) -> None:
    """Write owners.yaml, changelog.jsonl, pipeline_runs.jsonl and the document index
    (docs.sqlite) into out_dir.

    extra_changes are a planted case's own change-log entries. Each pipeline
    edit is {"pipeline", "run_date", "set": {field: value}} and changes one run.
    index_config is the world's own config when it differs from `config` (a case's
    planted definition version): its definitions are the ones indexed (D-056).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    build_index(corpus_docs(index_config or config), out_dir / INDEX_FILE)
    shutil.copy(src_dir / "owners.yaml", out_dir / "owners.yaml")
    if (src_dir / "events.yaml").is_file():  # the real event calendar (D-044)
        shutil.copy(src_dir / "events.yaml", out_dir / "events.yaml")

    changes = read_jsonl(src_dir / "changelog.jsonl") + list(extra_changes)
    # Renumber everything by date, so a planted entry's id looks like any other's
    # (final review, finding 2). Ties sort the way background_changelog sorts.
    changes.sort(key=lambda e: (e["date"], e["kind"], e["object"], e["summary"]))
    changes = [{**e, "id": f"CHG-{i:04d}"} for i, e in enumerate(changes, start=1)]
    write_jsonl(out_dir / "changelog.jsonl", changes)

    runs = pipeline_log(con, config, seed)
    index = {(r["pipeline"], r["run_date"]): r for r in runs}
    for edit in pipeline_edits:
        key = (edit["pipeline"], edit["run_date"])
        if key not in index:
            raise ValueError(f"no pipeline run to edit for {key}")
        index[key].update(edit["set"])
    write_jsonl(out_dir / "pipeline_runs.jsonl", runs)
