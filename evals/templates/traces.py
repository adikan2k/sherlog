"""Templates: business changes that leave a written trace, and red-herring traces (D-063).

A traced template plants exactly what its untraced template plants and adds one simulated
`business_change` entry, dated 0 to 6 days before the alert week, that names the planted
segment(s) in one of two forms (evals/phrases.py). The labels do not change.

red_herring_trace  a quiet week with an entry about a big segment that did not move;
                   the right answer is "no real change".
"""

from collections.abc import Callable
from datetime import timedelta

from agent.metrics import MISSING, segment_totals
from agent.record import Alert
from evals.phrases import describe, draw_trace, entry
from evals.templates import business, segment_drop
from evals.templates.base import Applied, DrawEnv, DrawError, Template

Pairs = Callable[[dict], list[tuple[str, str]]]


def traced(base: Template, name: str, named: Pairs) -> Template:
    def draw(env: DrawEnv) -> tuple[Alert, dict]:
        alert, params = base.draw(env)
        return alert, {**params, "trace": draw_trace(env.rng)}

    def apply(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
        applied = base.apply(con, alert, params, env)
        pairs = named(params)
        trace = params["trace"]
        note = entry(
            alert.week_start,
            pairs[0][0],
            describe(pairs, trace, env.config),
            trace["days_before"],
            env.owners,
        )
        return applied.model_copy(update={"extra_changes": [*applied.extra_changes, note]})

    return Template(name=name, expect=base.expect, draw=draw, apply=apply, verify=base.verify)


SEGMENT_DROP_TRACED = traced(
    segment_drop.TEMPLATE, "segment_drop_traced", lambda p: [(p["dimension"], p["segment"])]
)
TWO_DIM_TRACED = traced(
    business.TWO_DIM_DROP,
    "two_dim_traced",
    lambda p: [(p["dimension_a"], p["segment_a"]), (p["dimension_b"], p["segment_b"])],
)
MIX_SHIFT_TRACED = traced(
    business.MIX_SHIFT, "mix_shift_traced", lambda p: [(p["dimension"], s) for s in p["segments"]]
)
TWO_CAUSES_TRACED = traced(  # the first cause only: the second must come from the data
    business.TWO_CAUSES,
    "two_causes_traced",
    lambda p: [(p["drops"][0]["dimension"], p["drops"][0]["segment"])],
)


def _draw_herring(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = business.NOTHING_HAPPENED.draw(env)
    metric = env.config.metrics[alert.metric]
    dimension = env.rng.choice(metric.dimensions)
    week = alert.week_start
    segments, _ = segment_totals(env.base_con, metric, dimension, week, week + timedelta(days=7))
    size = {n: (d if metric.kind == "ratio" else v) or 0 for n, (v, d) in segments.items()}
    total = sum(size.values())
    big = sorted(n for n, x in size.items() if n != MISSING and total and x / total >= 0.05)
    if not big:
        raise DrawError(f"no segment of {dimension} holds 5% of {metric.name} in {week}")
    named = {"dimension": dimension, "segment": env.rng.choice(big)}
    return alert, {**params, "named": named, "trace": draw_trace(env.rng)}


def _apply_herring(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    applied = business.NOTHING_HAPPENED.apply(con, alert, params, env)
    pair = (params["named"]["dimension"], params["named"]["segment"])
    trace = params["trace"]
    note = entry(
        alert.week_start,
        pair[0],
        describe([pair], trace, env.config),
        trace["days_before"],
        env.owners,
    )
    return applied.model_copy(update={"extra_changes": [*applied.extra_changes, note]})


RED_HERRING_TRACE = Template(
    name="red_herring_trace",
    expect=business.NOTHING_HAPPENED.expect,
    draw=_draw_herring,
    apply=_apply_herring,
    verify=business.NOTHING_HAPPENED.verify,
)

TEMPLATES = [
    SEGMENT_DROP_TRACED,
    TWO_DIM_TRACED,
    MIX_SHIFT_TRACED,
    TWO_CAUSES_TRACED,
    RED_HERRING_TRACE,
]
