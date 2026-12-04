"""Template: one segment of one dimension loses part of its business in one week.

Example: 60% of one state's purchases that week disappear. The
right answer is an internal business change in that segment, owned by that
dimension's team. There is no supporting document, so the cause is "unknown".
"""

from datetime import timedelta

from agent.metrics import MISSING, segment_totals, weekly_series
from agent.record import Alert
from evals.recipes import Labels, WherePair
from evals.templates.base import Applied, DrawEnv, DrawError, Template, fact_keys, remove_facts

MIN_SEGMENT_SHARE = 0.05  # only segments with at least 5% of the week are planted in
FRACTION_RANGE = (0.3, 0.8)


def draw(env: DrawEnv, dimensions: list[str] | None = None) -> tuple[Alert, dict]:
    """A metric, a week and a big segment of one of `dimensions` (default: the metric's own)."""
    metrics = [name for name, m in env.config.metrics.items() if m.kind != "ratio"]
    metric = env.config.metrics[env.rng.choice(metrics)]
    weeks = env.weeks(metric.name)
    if not weeks:
        raise DrawError(f"no week a case may be planted in for {metric.name}")
    week = env.rng.choice(weeks)
    dimension = env.rng.choice(dimensions if dimensions is not None else metric.dimensions)

    segments, _ = segment_totals(env.base_con, metric, dimension, week, week + timedelta(days=7))
    total = sum(num for num, _ in segments.values())
    big = sorted(
        name
        for name, (num, _) in segments.items()
        if name != MISSING and total and num / total >= MIN_SEGMENT_SHARE
    )
    if not big:
        raise DrawError(f"no segment of {dimension} holds 5% of {metric.name} in {week}")
    params = {
        "dimension": dimension,
        "segment": env.rng.choice(big),
        "fraction": round(env.rng.uniform(*FRACTION_RANGE), 2),
    }
    return Alert(metric=metric.name, week_start=week), params


def apply(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    metric = env.config.metrics[alert.metric]
    facts = env.eval_config.facts[metric.source]
    dimension, segment = params["dimension"], params["segment"]
    keys = fact_keys(con, metric, facts, alert.week_start, {dimension: segment})
    chosen = sorted(env.rng.sample(keys, round(params["fraction"] * len(keys))))
    correlated = remove_facts(con, metric, facts, chosen, planted={dimension})
    labels = Labels(
        cause_type="internal_business_change",
        owner=[env.owners["dimensions"][dimension]],
        where=[WherePair(dimension=dimension, segment=segment)],
        correlated=correlated,
        why="unknown",
    )
    return Applied(labels=labels)


def verify(case_con, base_con, alert: Alert, params: dict, env: DrawEnv) -> bool:
    """The segment fell by at least half the planted fraction, and no other week changed."""
    metric = env.config.metrics[alert.metric]
    week = alert.week_start
    end = week + timedelta(days=7)
    before, _ = segment_totals(base_con, metric, params["dimension"], week, end)
    after, _ = segment_totals(case_con, metric, params["dimension"], week, end)
    was = before.get(params["segment"], (0.0, None))[0]
    now = after.get(params["segment"], (0.0, None))[0]
    if not was or (was - now) / was < params["fraction"] / 2:
        return False

    first, last = week - timedelta(weeks=8), week + timedelta(weeks=8)
    base_series, _ = weekly_series(base_con, metric, first, last)
    case_series, _ = weekly_series(case_con, metric, first, last)
    return all(base_series[w].num == case_series[w].num for w in base_series if w != week)


TEMPLATE = Template(name="segment_drop", expect="material", draw=draw, apply=apply, verify=verify)
