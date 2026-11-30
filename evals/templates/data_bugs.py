"""Templates: three pipeline / data bugs (gameplan section 4).

  missing_day     one day of one table never loaded; that day's run failed
  duplicate_load  one day of one table loaded twice; the run was re-run
  unit_change     amounts multiplied by 100 from one day on (reais to centavos)

Each writes a matching change-log entry, as a real deploy would. The right
answer is "the number is wrong", on that table, owned by the pipeline's team.
Which metric, pipeline and columns each targets comes from the eval config.
"""

from datetime import date, timedelta

from agent.record import Alert
from evals.recipes import Labels
from evals.templates.base import (
    Applied,
    DrawEnv,
    DrawError,
    Template,
    change_entry,
    count_loaded,
    pipeline_rows,
)


def _draw(name: str):
    def draw(env: DrawEnv) -> tuple[Alert, dict]:
        targets = env.eval_config.targets.get(name, [])
        if not targets:
            raise DrawError(f"no targets configured for {name}")
        index = env.rng.randrange(len(targets))
        metric = targets[index]["metric"]
        weeks = env.weeks(metric)
        if not weeks:
            raise DrawError(f"no week a case may be planted in for {metric}")
        week = env.rng.choice(weeks)
        day = week + timedelta(days=env.rng.randrange(7))
        return Alert(metric=metric, week_start=week), {"target": index, "day": day.isoformat()}

    return draw


def _setup(name: str, params: dict, env: DrawEnv):
    target = env.eval_config.targets[name][params["target"]]
    pipeline = target["pipeline"]
    table = env.config.pipelines[pipeline].table
    key = ", ".join(env.config.tables[table].primary_key)
    return target, pipeline, table, key, date.fromisoformat(params["day"])


def _labels(table: str, check: str, owner: str, why: str) -> Labels:
    return Labels(
        cause_type="pipeline_data_bug",
        owner=[owner],
        where_table=table,
        where_check=check,
        why=why,
    )


# --- missing day ---------------------------------------------------------------------


def apply_missing(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    _, pipeline, table, key, day = _setup("missing_day", params, env)
    keys = pipeline_rows(con, env.config, pipeline, day, day)
    con.execute(f"DELETE FROM {table} WHERE ({key}) IN ({keys})")
    owner = env.owners["pipelines"][pipeline]
    deploy = change_entry(
        env,
        day - timedelta(days=1),
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Deployed a new loader version",
        owner,
    )
    edit = {"pipeline": pipeline, "run_date": day.isoformat(), "set": {"status": "failed"}}
    return Applied(
        labels=_labels(table, "completeness", owner, "missing_load"),
        extra_changes=[deploy],
        pipeline_edits=[edit],
    )


def verify_missing(case_con, base_con, alert, params, env) -> bool:
    _, pipeline, _, _, day = _setup("missing_day", params, env)
    return (
        count_loaded(base_con, env.config, pipeline, day) > 0
        and count_loaded(case_con, env.config, pipeline, day) == 0
    )


# --- duplicate load ------------------------------------------------------------------


def apply_duplicate(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    _, pipeline, table, key, day = _setup("duplicate_load", params, env)
    keys = pipeline_rows(con, env.config, pipeline, day, day)
    con.execute(f"INSERT INTO {table} SELECT * FROM {table} WHERE ({key}) IN ({keys})")
    owner = env.owners["pipelines"][pipeline]
    rerun = change_entry(
        env,
        day,
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Re-ran the nightly load after a timeout",
        owner,
    )
    return Applied(
        labels=_labels(table, "duplicates", owner, "duplicate_load"), extra_changes=[rerun]
    )


def verify_duplicate(case_con, base_con, alert, params, env) -> bool:
    _, pipeline, _, _, day = _setup("duplicate_load", params, env)
    before = count_loaded(base_con, env.config, pipeline, day)
    return before > 0 and count_loaded(case_con, env.config, pipeline, day) == 2 * before


# --- unit change ---------------------------------------------------------------------


def apply_units(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    target, pipeline, table, key, day = _setup("unit_change", params, env)
    last = env.config.data_end + timedelta(days=6)  # the change stays in place once deployed
    keys = pipeline_rows(con, env.config, pipeline, day, last)
    factor = target["factor"]
    sets = ", ".join(f"{column} = {column} * {factor}" for column in target["columns"])
    con.execute(f"UPDATE {table} SET {sets} WHERE ({key}) IN ({keys})")
    owner = env.owners["pipelines"][pipeline]
    deploy = change_entry(
        env,
        day,
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Switched amount fields to integer centavos",
        owner,
    )
    return Applied(labels=_labels(table, "units", owner, "unit_change"), extra_changes=[deploy])


def verify_units(case_con, base_con, alert, params, env) -> bool:
    target, pipeline, _, _, day = _setup("unit_change", params, env)
    p = env.config.pipelines[pipeline]
    column = target["columns"][0]
    sql = (
        f"SELECT quantile_cont({column}, 0.5) FROM ({p.rows_sql}) "
        f"WHERE load_date = DATE '{day.isoformat()}'"
    )
    before = base_con.execute(sql).fetchone()[0]
    after = case_con.execute(sql).fetchone()[0]
    return bool(before) and after / before >= target["factor"] / 2


MISSING_DAY = Template("missing_day", None, _draw("missing_day"), apply_missing, verify_missing)
DUPLICATE_LOAD = Template(
    "duplicate_load", None, _draw("duplicate_load"), apply_duplicate, verify_duplicate
)
UNIT_CHANGE = Template("unit_change", None, _draw("unit_change"), apply_units, verify_units)


# --- partial day: the afternoon and evening of one day never loaded -------------------


def apply_partial(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    _, pipeline, table, key, day = _setup("partial_day", params, env)
    p = env.config.pipelines[pipeline]
    afternoon = (
        f"SELECT {key} FROM ({p.rows_sql}) "
        f"WHERE load_date = DATE '{day.isoformat()}' AND hour({p.time_column}) >= 12"
    )
    con.execute(f"DELETE FROM {table} WHERE ({key}) IN ({afternoon})")
    owner = env.owners["pipelines"][pipeline]
    deploy = change_entry(
        env,
        day,
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Moved the nightly run to a new worker pool",
        owner,
    )
    return Applied(
        labels=_labels(table, "time_of_day", owner, "partial_load"), extra_changes=[deploy]
    )


def verify_partial(case_con, base_con, alert, params, env) -> bool:
    _, pipeline, _, _, day = _setup("partial_day", params, env)
    p = env.config.pipelines[pipeline]
    sql = (
        f"SELECT COUNT(*) FROM ({p.rows_sql}) "
        f"WHERE load_date = DATE '{day.isoformat()}' AND hour({p.time_column}) >= 12"
    )
    return base_con.execute(sql).fetchone()[0] > 0 and case_con.execute(sql).fetchone()[0] == 0


# --- timezone shift: every timestamp from one day on is a few hours late ----------------


def apply_timezone(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    target, pipeline, table, key, day = _setup("timezone_shift", params, env)
    last = env.config.data_end + timedelta(days=6)
    keys = pipeline_rows(con, env.config, pipeline, day, last)
    column, hours = target["column"], int(target["hours"])
    con.execute(
        f"UPDATE {table} SET {column} = {column} + INTERVAL {hours} HOUR WHERE ({key}) IN ({keys})"
    )
    owner = env.owners["pipelines"][pipeline]
    deploy = change_entry(
        env,
        day,
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Upgraded the loader's runtime to a new minor version",
        owner,
    )
    return Applied(
        labels=_labels(table, "time_of_day", owner, "timezone_shift"), extra_changes=[deploy]
    )


def verify_timezone(case_con, base_con, alert, params, env) -> bool:
    """Rows from the shift on sit later in the day: the share before 6am rose."""
    target, _, table, _, day = _setup("timezone_shift", params, env)
    column = target["column"]
    end = alert.week_start + timedelta(days=7)
    sql = (
        f"SELECT AVG(CASE WHEN hour({column}) < 6 THEN 1.0 ELSE 0.0 END) FROM {table} "
        f"WHERE {column} >= DATE '{day.isoformat()}' AND {column} < DATE '{end.isoformat()}'"
    )
    before = base_con.execute(sql).fetchone()[0] or 0.0
    after = case_con.execute(sql).fetchone()[0] or 0.0
    return after - before >= 0.05


# --- truncation: amounts cut to whole units from one day on ---------------------------


def apply_truncation(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    target, pipeline, table, key, day = _setup("truncation", params, env)
    last = env.config.data_end + timedelta(days=6)
    keys = pipeline_rows(con, env.config, pipeline, day, last)
    sets = ", ".join(f"{c} = floor({c})" for c in target["columns"])
    con.execute(f"UPDATE {table} SET {sets} WHERE ({key}) IN ({keys})")
    owner = env.owners["pipelines"][pipeline]
    deploy = change_entry(
        env,
        day,
        "pipeline_deploy",
        f"pipeline:{pipeline}",
        "Bumped a client library to a patch release",
        owner,
    )
    return Applied(labels=_labels(table, "precision", owner, "truncation"), extra_changes=[deploy])


def verify_truncation(case_con, base_con, alert, params, env) -> bool:
    target, pipeline, _, _, day = _setup("truncation", params, env)
    p = env.config.pipelines[pipeline]
    column = target["columns"][0]
    sql = (
        f"SELECT AVG(CASE WHEN {column} <> floor({column}) THEN 1.0 ELSE 0.0 END) "
        f"FROM ({p.rows_sql}) WHERE load_date = DATE '{day.isoformat()}'"
    )
    before = base_con.execute(sql).fetchone()[0] or 0.0
    after = case_con.execute(sql).fetchone()[0] or 0.0
    return before >= 0.2 and after == 0.0


PARTIAL_DAY = Template("partial_day", None, _draw("partial_day"), apply_partial, verify_partial)
TIMEZONE_SHIFT = Template(
    "timezone_shift", None, _draw("timezone_shift"), apply_timezone, verify_timezone
)
TRUNCATION = Template("truncation", None, _draw("truncation"), apply_truncation, verify_truncation)
