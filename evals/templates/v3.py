"""Templates for the v3 test: who picks the columns to scan (D-091).

The dataset's eval config names its cause columns (`v3_cause_columns`): columns of the
metric's view that are on no metric's hand list, so B1+ on the hand list cannot see a drop
planted in one. Drawing, labelling and checking a case use a wider config whose metrics may
be cut by their hand columns and every cause column; the case itself, and the agent, keep
the dataset's own config.

new_column         a drop in a segment of a cause column, with no note
new_column_note    the same, with a messy note giving a reason for it
hand_column        a drop in a segment of a hand column (segment_drop)
decoy_column_note  a drop in one cause column, and a messy note about a segment of another
                   cause column, with another owner, that did not move
quiet_week         a quiet week and a loud note (quiet_loud_note's plant): nothing moved

A cause column must be on the code's shortlist (agent/profile.py) for the drawn metric and
week, or the draw is refused: a case no row may scan would test nothing.
"""

import dataclasses
from datetime import timedelta

from agent.config import DatasetConfig
from agent.metrics import MISSING, segment_totals
from agent.period import Period
from agent.pick import with_columns
from agent.profile import shortlist
from agent.record import Alert
from evals.phrases import messy_words
from evals.recipes import WherePair
from evals.templates import business, segment_drop, v2
from evals.templates.base import Applied, DrawEnv, DrawError, Template


def wide_config(config: DatasetConfig, columns: list[str]) -> DatasetConfig:
    """A copy whose every metric may also be cut by `columns`, after its own."""
    metrics = {
        name: m.model_copy(
            update={"dimensions": [*m.dimensions, *(c for c in columns if c not in m.dimensions)]}
        )
        for name, m in config.metrics.items()
    }
    return config.model_copy(update={"metrics": metrics})


def _wide(env: DrawEnv) -> DrawEnv:
    return dataclasses.replace(
        env, config=wide_config(env.config, env.eval_config.v3_cause_columns)
    )


def _shortlisted(env: DrawEnv, alert: Alert) -> set[str]:
    metric = env.config.metrics[alert.metric]
    period = Period(env.config.grain)
    return {p.name for p in shortlist(env.base_con, metric, alert.week_start, period)}


def _draw_cause(env: DrawEnv) -> tuple[Alert, dict, set[str]]:
    """A segment drop in a cause column on the shortlist; also the shortlist itself."""
    causes = env.eval_config.v3_cause_columns
    if not causes:
        raise DrawError("the eval config names no v3 cause columns")
    alert, params = segment_drop.draw(_wide(env), dimensions=causes)
    metric, week, dimension = alert.metric, alert.week_start, params["dimension"]
    if dimension in env.config.metrics[metric].dimensions:
        raise DrawError(f"{dimension} is on {metric}'s hand list, so not a new column")
    kept = _shortlisted(env, alert)
    if dimension not in kept:
        raise DrawError(f"{dimension} is not on {metric}'s shortlist in {week}")
    return alert, params, kept


def draw_new(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params, _ = _draw_cause(env)
    return alert, params


def apply_new(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    """segment_drop's plant; correlated segments are looked for in every cause column too."""
    return segment_drop.apply(con, alert, params, _wide(env))


def verify_new(case_con, base_con, alert: Alert, params: dict, env: DrawEnv) -> bool:
    return segment_drop.verify(case_con, base_con, alert, params, _wide(env))


# --- with a note giving the reason ------------------------------------------------------


def draw_new_note(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = draw_new(env)
    note = v2._note(env, params["dimension"], params["segment"], "reasons")
    return alert, {**params, "note": note}


def apply_new_note(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    return v2._with_note(apply_new(con, alert, params, env), alert, params)


# --- a decoy note about another cause column -------------------------------------------


def draw_decoy(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params, kept = _draw_cause(env)
    wide = _wide(env).config.metrics[alert.metric]
    hand = env.config.metrics[alert.metric].dimensions
    week = alert.week_start
    owners = env.owners["dimensions"]
    words = messy_words(env.config)
    candidates = []
    for d in env.eval_config.v3_cause_columns:
        if d == params["dimension"] or d in hand or d not in kept:
            continue
        if owners[d] == owners[params["dimension"]]:
            continue
        segments, _ = segment_totals(env.base_con, wide, d, week, week + timedelta(days=7))
        total = sum(num for num, _ in segments.values())
        candidates += [
            (d, s)
            for s, (num, _) in sorted(segments.items())
            if s != MISSING
            and s in words.get(d, {})
            and total
            and num / total >= segment_drop.MIN_SEGMENT_SHARE
        ]
    if not candidates:
        raise DrawError(f"no decoy cause column for {params['dimension']} in {week}")
    d, s = env.rng.choice(candidates)
    return alert, {
        **params,
        "decoy": {"dimension": d, "segment": s},
        "note": v2._note(env, d, s, "cuts"),
        "cause_columns": list(env.eval_config.v3_cause_columns),
    }


def apply_decoy(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    applied = apply_new(con, alert, params, env)
    return v2._with_note(applied, alert, params, decoy=[WherePair(**params["decoy"])])


def check_decoy(ctx, alert: Alert, params: dict) -> bool:
    """v2's check (the decoy is inside its band, with no flag), scanning the hand columns
    and every cause column."""
    hand = ctx.config.metrics[alert.metric].dimensions
    columns = [*hand, *(c for c in params["cause_columns"] if c not in hand)]
    return v2.check_decoy(with_columns(ctx, alert.metric, columns), alert, params)


NEW_COLUMN = Template("new_column", "material", draw_new, apply_new, verify_new)
NEW_COLUMN_NOTE = Template("new_column_note", "material", draw_new_note, apply_new_note, verify_new)
HAND_COLUMN = Template("hand_column", "material", segment_drop.draw, apply_new, verify_new)
DECOY_COLUMN_NOTE = Template(
    "decoy_column_note", "material", draw_decoy, apply_decoy, verify_new, check=check_decoy
)
QUIET_WEEK = Template(
    "quiet_week",
    business.NOTHING_HAPPENED.expect,
    v2.draw_loud,
    v2.apply_loud,
    business.NOTHING_HAPPENED.verify,
)

TEMPLATES = [NEW_COLUMN, NEW_COLUMN_NOTE, HAND_COLUMN, DECOY_COLUMN_NOTE, QUIET_WEEK]
