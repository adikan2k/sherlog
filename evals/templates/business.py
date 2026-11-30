"""Templates: business changes and the control case.

two_dim_drop      one cell (a segment of one dimension AND of another) loses part of
                  its business. B1 ranks one dimension at a time, so it can name each
                  half but not the cell.
mix_shift         a rate moves only because the blend of segments moved: some segments
                  lose business, late and on-time alike, so their own rates stay put.
nothing_happened  no change at all; the right answer is "no real change".
"""

from datetime import timedelta

from agent.metrics import MISSING, segment_totals
from agent.record import Alert
from evals.recipes import Labels, WherePair
from evals.templates.base import (
    Applied,
    DrawEnv,
    DrawError,
    Template,
    fact_keys,
    remove_facts,
    same_outside_week,
    segment_condition,
)
from evals.templates.segment_drop import FRACTION_RANGE, MIN_SEGMENT_SHARE


def _week(env: DrawEnv, metric: str):
    weeks = env.weeks(metric)
    if not weeks:
        raise DrawError(f"no week a case may be planted in for {metric}")
    return env.rng.choice(weeks)


def _owners(env: DrawEnv, dimensions: list[str]) -> list[str]:
    owners = []
    for dimension in dimensions:
        owner = env.owners["dimensions"][dimension]
        if owner not in owners:
            owners.append(owner)
    return owners


# --- two-dimension drop --------------------------------------------------------------


def draw_two_dim(env: DrawEnv) -> tuple[Alert, dict]:
    names = [name for name, m in env.config.metrics.items() if m.kind != "ratio"]
    metric = env.config.metrics[env.rng.choice(names)]
    week = _week(env, metric.name)
    dim_a, dim_b = env.rng.sample(metric.dimensions, 2)
    facts = env.eval_config.facts[metric.source]
    key = ", ".join(facts.key)
    filter_sql = f"AND ({metric.filter})" if metric.filter else ""
    rows = env.base_con.execute(
        f"SELECT COALESCE(CAST({dim_a} AS VARCHAR), '{MISSING}'), "
        f"COALESCE(CAST({dim_b} AS VARCHAR), '{MISSING}'), COUNT(DISTINCT ({key})) "
        f"FROM {metric.source} WHERE {metric.date_column} >= DATE '{week}' "
        f"AND {metric.date_column} < DATE '{week + timedelta(days=7)}' {filter_sql} "
        f"GROUP BY 1, 2 ORDER BY 1, 2"
    ).fetchall()
    total = sum(n for _, _, n in rows)
    cells = [
        (a, b)
        for a, b, n in rows
        if MISSING not in (a, b) and total and n / total >= MIN_SEGMENT_SHARE
    ]
    if not cells:
        raise DrawError(f"no {dim_a} x {dim_b} cell holds 5% of {metric.name} in {week}")
    seg_a, seg_b = env.rng.choice(cells)
    params = {
        "dimension_a": dim_a,
        "segment_a": seg_a,
        "dimension_b": dim_b,
        "segment_b": seg_b,
        "fraction": round(env.rng.uniform(*FRACTION_RANGE), 2),
    }
    return Alert(metric=metric.name, week_start=week), params


def _cell(params: dict) -> dict[str, str]:
    return {params["dimension_a"]: params["segment_a"], params["dimension_b"]: params["segment_b"]}


def apply_two_dim(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    metric = env.config.metrics[alert.metric]
    facts = env.eval_config.facts[metric.source]
    keys = fact_keys(con, metric, facts, alert.week_start, _cell(params))
    chosen = sorted(env.rng.sample(keys, round(params["fraction"] * len(keys))))
    planted = set(_cell(params))
    correlated = remove_facts(con, metric, facts, chosen, planted=planted)
    labels = Labels(
        cause_type="internal_business_change",
        owner=_owners(env, [params["dimension_a"], params["dimension_b"]]),
        where=[WherePair(dimension=d, segment=s) for d, s in _cell(params).items()],
        correlated=correlated,
        why="unknown",
    )
    return Applied(labels=labels)


def verify_two_dim(case_con, base_con, alert, params, env) -> bool:
    metric = env.config.metrics[alert.metric]
    facts = env.eval_config.facts[metric.source]
    was = len(fact_keys(base_con, metric, facts, alert.week_start, _cell(params)))
    now = len(fact_keys(case_con, metric, facts, alert.week_start, _cell(params)))
    dropped_enough = was > 0 and (was - now) / was >= params["fraction"] / 2
    return dropped_enough and same_outside_week(case_con, base_con, metric, alert.week_start)


# --- mix shift -----------------------------------------------------------------------


def _target(env: DrawEnv) -> dict:
    targets = env.eval_config.targets.get("mix_shift", [])
    if not targets:
        raise DrawError("no targets configured for mix_shift")
    return targets[0]


def draw_mix(env: DrawEnv) -> tuple[Alert, dict]:
    target = _target(env)
    metric = env.config.metrics[target["metric"]]
    week = _week(env, metric.name)
    dimension = env.rng.choice(metric.dimensions)
    segments, _ = segment_totals(env.base_con, metric, dimension, week, week + timedelta(days=7))
    num = sum(n for n, _ in segments.values())
    den = sum(d or 0 for _, d in segments.values())
    if not den:
        raise DrawError(f"no {metric.name} in {week}")
    overall = num / den
    side = env.rng.choice(["below", "above"])
    candidates = sorted(
        name
        for name, (n, d) in segments.items()
        if name != MISSING
        and d
        and d / den >= MIN_SEGMENT_SHARE
        and ((n / d < overall) if side == "below" else (n / d > overall))
    )
    if not candidates:
        raise DrawError(f"no {dimension} segment {side} the overall rate in {week}")
    chosen = sorted(env.rng.sample(candidates, min(len(candidates), env.rng.randint(1, 2))))
    params = {
        "dimension": dimension,
        "segments": chosen,
        "fraction": round(env.rng.uniform(0.5, 0.9), 2),
    }
    return Alert(metric=metric.name, week_start=week), params


def apply_mix(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    target = _target(env)
    metric = env.config.metrics[alert.metric]
    facts = env.eval_config.facts[metric.source]
    column, dimension = target["stratify_by"], params["dimension"]
    chosen = []
    for segment in params["segments"]:
        # The same fraction of each stratum (late and on-time), so the segment's own rate holds.
        strata = con.execute(
            f"SELECT DISTINCT {column} FROM {metric.source} WHERE {segment_condition(dimension)} "
            f"ORDER BY 1",
            [segment],
        ).fetchall()
        for (value,) in strata:
            keys = fact_keys(
                con, metric, facts, alert.week_start, {dimension: segment}, {column: value}
            )
            chosen += env.rng.sample(keys, round(params["fraction"] * len(keys)))
    correlated = remove_facts(con, metric, facts, sorted(set(chosen)), planted={dimension})
    labels = Labels(
        cause_type="internal_business_change",
        owner=_owners(env, [dimension]),
        where=[WherePair(dimension=dimension, segment=s) for s in params["segments"]],
        correlated=correlated,
        mechanism="mix",
        why="unknown",
    )
    return Applied(labels=labels)


def verify_mix(case_con, base_con, alert, params, env) -> bool:
    """Each planted segment's rate holds within the tolerance; the overall rate does not."""
    target = _target(env)
    metric = env.config.metrics[alert.metric]
    tolerance = target["rate_tolerance_points"] / 100
    week, end = alert.week_start, alert.week_start + timedelta(days=7)
    before, _ = segment_totals(base_con, metric, params["dimension"], week, end)
    after, _ = segment_totals(case_con, metric, params["dimension"], week, end)

    def rate(segments, name=None):
        if name is not None:
            n, d = segments.get(name, (0.0, 0.0))
            return n / d if d else None
        d = sum(d or 0 for _, d in segments.values())
        return sum(n for n, _ in segments.values()) / d if d else None

    for name in params["segments"]:
        r0, r1 = rate(before, name), rate(after, name)
        if r0 is None or r1 is None or abs(r1 - r0) > tolerance:
            return False
    return abs(rate(after) - rate(before)) > tolerance


# --- nothing happened ----------------------------------------------------------------


def draw_nothing(env: DrawEnv) -> tuple[Alert, dict]:
    metric = env.rng.choice(list(env.config.metrics))
    return Alert(metric=metric, week_start=_week(env, metric)), {}


def apply_nothing(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    return Applied(labels=Labels(cause_type="no_real_change", owner=[], why="none"))


def verify_nothing(case_con, base_con, alert, params, env) -> bool:
    metric = env.config.metrics[alert.metric]
    week = alert.week_start
    same_week = segment_totals(case_con, metric, metric.dimensions[0], week, week + timedelta(7))
    base_week = segment_totals(base_con, metric, metric.dimensions[0], week, week + timedelta(7))
    return same_week[0] == base_week[0] and same_outside_week(case_con, base_con, metric, week)


TWO_DIM_DROP = Template("two_dim_drop", "material", draw_two_dim, apply_two_dim, verify_two_dim)
MIX_SHIFT = Template("mix_shift", "material", draw_mix, apply_mix, verify_mix)
# No band check: its week is already under 10% off its baseline (see eligible_weeks).
NOTHING_HAPPENED = Template("nothing_happened", None, draw_nothing, apply_nothing, verify_nothing)


# --- two causes at once ---------------------------------------------------------------


def draw_two_causes(env: DrawEnv) -> tuple[Alert, dict]:
    names = [name for name, m in env.config.metrics.items() if m.kind != "ratio"]
    metric = env.config.metrics[env.rng.choice(names)]
    week = _week(env, metric.name)
    drops = []
    for dimension in env.rng.sample(metric.dimensions, 2):
        segments, _ = segment_totals(
            env.base_con, metric, dimension, week, week + timedelta(days=7)
        )
        total = sum(num for num, _ in segments.values())
        big = sorted(
            name
            for name, (num, _) in segments.items()
            if name != MISSING and total and num / total >= MIN_SEGMENT_SHARE
        )
        if not big:
            raise DrawError(f"no segment of {dimension} holds 5% of {metric.name} in {week}")
        drops.append(
            {
                "dimension": dimension,
                "segment": env.rng.choice(big),
                "fraction": round(env.rng.uniform(*FRACTION_RANGE), 2),
            }
        )
    return Alert(metric=metric.name, week_start=week), {"drops": drops}


def apply_two_causes(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    metric = env.config.metrics[alert.metric]
    facts = env.eval_config.facts[metric.source]
    planted = {d["dimension"] for d in params["drops"]}
    correlated = []
    for drop in params["drops"]:
        keys = fact_keys(con, metric, facts, alert.week_start, {drop["dimension"]: drop["segment"]})
        chosen = sorted(env.rng.sample(keys, round(drop["fraction"] * len(keys))))
        for pair in remove_facts(con, metric, facts, chosen, planted=planted):
            if pair not in correlated:
                correlated.append(pair)
    labels = Labels(
        cause_type="internal_business_change",
        owner=_owners(env, [d["dimension"] for d in params["drops"]]),
        where=[WherePair(dimension=d["dimension"], segment=d["segment"]) for d in params["drops"]],
        correlated=correlated,
        why="unknown",
    )
    return Applied(labels=labels)


def verify_two_causes(case_con, base_con, alert, params, env) -> bool:
    metric = env.config.metrics[alert.metric]
    week, end = alert.week_start, alert.week_start + timedelta(days=7)
    for drop in params["drops"]:
        before, _ = segment_totals(base_con, metric, drop["dimension"], week, end)
        after, _ = segment_totals(case_con, metric, drop["dimension"], week, end)
        was = before.get(drop["segment"], (0.0, None))[0]
        now = after.get(drop["segment"], (0.0, None))[0]
        if not was or (was - now) / was < drop["fraction"] / 2:
            return False
    return same_outside_week(case_con, base_con, metric, week)


TWO_CAUSES = Template(
    "two_causes", "material", draw_two_causes, apply_two_causes, verify_two_causes
)
