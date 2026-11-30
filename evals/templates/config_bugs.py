"""Templates where the number is wrong, or means something new, because of the config.

  dashboard bugs      dropped_filter, double_count_join, wrong_date_column
                      The metric's saved dashboard query is replaced, from the alert
                      week's Monday, by a broken one. The data does not change.
  definition changes  freight_excluded, counting_rule_changed, currency_changed
                      The metric gets a new version from the alert week's Monday, and
                      its dashboard is updated to match (as a BI team would).

Each writes a matching change-log entry, worded like the harmless background ones so
it does not stand out. The SQL of each change is dataset-specific and lives in the eval
config's targets, never here. A case is kept only when the number readers see differs
from the correct one by at least 10% in the alert week (DESIGN-WEEK2 10.2): verify()
checks exactly that.
"""

from datetime import date, timedelta

from agent.config import MetricConfig
from agent.metrics import weekly_series
from agent.record import Alert
from evals.recipes import Labels
from evals.simulate import SUMMARIES
from evals.templates.base import Applied, DrawEnv, DrawError, Template, change_entry

MIN_REPORTED_GAP = 0.10

DASHBOARD_BUGS = ["dropped_filter", "double_count_join", "wrong_date_column"]
DEFINITION_CHANGES = ["freight_excluded", "counting_rule_changed", "currency_changed"]


def _target(name: str, params: dict, env: DrawEnv) -> dict:
    return env.eval_config.targets[name][params["target"]]


def _sql(target: dict, params: dict) -> str:
    return target["sql"].replace("{switch}", f"DATE '{params['switch']}'")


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
        # the change goes live on the alert week's Monday, like a weekly deploy
        return Alert(metric=metric, week_start=week), {"target": index, "switch": week.isoformat()}

    return draw


def _gap(correct: float | None, reported: float | None) -> float:
    if not correct or reported is None:
        return 0.0
    return abs(reported - correct) / abs(correct)


def _dashboard_value(con, sql: str, week: date) -> float | None:
    end = week + timedelta(days=7)
    run = sql.replace("{start}", f"DATE '{week.isoformat()}'").replace(
        "{end}", f"DATE '{end.isoformat()}'"
    )
    rows = dict(con.execute(run).fetchall())
    return rows.get(week)


def dashboard_bug(name: str) -> Template:
    def apply(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
        target = _target(name, params, env)
        metric = target["metric"]
        dashboard = f"{metric}_weekly"
        owner = env.owners["dashboards"][dashboard]
        entry = change_entry(
            env,
            date.fromisoformat(params["switch"]),
            "dashboard_edit",
            f"dashboard:{dashboard}",
            env.rng.choice(SUMMARIES["dashboard_edit"]),
            owner,
        )
        labels = Labels(
            cause_type="dashboard_logic_bug", owner=[owner], where_object=dashboard, why=name
        )
        return Applied(
            labels=labels,
            extra_changes=[entry],
            config_patch={"dashboards": {metric: _sql(target, params)}},
        )

    def verify(case_con, base_con, alert: Alert, params: dict, env: DrawEnv) -> bool:
        target = _target(name, params, env)
        week = alert.week_start
        metric = env.config.metrics[target["metric"]]
        correct = weekly_series(case_con, metric, week, week)[0][week].value
        reported = _dashboard_value(case_con, _sql(target, params), week)
        return _gap(correct, reported) >= MIN_REPORTED_GAP

    return Template(name, None, _draw(name), apply, verify)


def _new_version(target: dict, params: dict) -> dict:
    return {"version": 2, "valid_from": params["switch"], **target["version"]}


def definition_change(name: str) -> Template:
    def apply(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
        target = _target(name, params, env)
        metric = target["metric"]
        owner = env.owners["metrics"][metric]
        entry = change_entry(
            env,
            date.fromisoformat(params["switch"]),
            "definition_change",
            f"metric:{metric}",
            env.rng.choice(SUMMARIES["definition_change"]),
            owner,
        )
        labels = Labels(
            cause_type="definition_change", owner=[owner], where_object=metric, why=name
        )
        patch = {
            "metrics": {metric: {"versions": [_new_version(target, params)]}},
            "dashboards": {metric: _sql(target, params)},
        }
        return Applied(labels=labels, extra_changes=[entry], config_patch=patch)

    def verify(case_con, base_con, alert: Alert, params: dict, env: DrawEnv) -> bool:
        target = _target(name, params, env)
        week = alert.week_start
        old = env.config.metrics[target["metric"]]
        new = MetricConfig.model_validate(
            old.model_dump() | {"versions": [_new_version(target, params)]}
        )
        before = weekly_series(case_con, old, week, week)[0][week].value
        after = weekly_series(case_con, new, week, week)[0][week].value
        return _gap(before, after) >= MIN_REPORTED_GAP

    return Template(name, None, _draw(name), apply, verify)


TEMPLATES = [dashboard_bug(n) for n in DASHBOARD_BUGS] + [
    definition_change(n) for n in DEFINITION_CHANGES
]
