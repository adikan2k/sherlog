"""Templates for the v2 test: cases where a messily written note decides the answer (D-086).

Each case carries one note from evals/datasets/<dataset>_v2_phrases.yaml: a team-chat line
with no structured hint (its object names no dimension, its team is not an owner), which
B1+'s keyword rule cannot read.

note_picks_segment  a drop in the overlap of two segments of dimensions with different
                    owners, so putting back either one brings the total back; the note names
                    one of them, drawn from the seed. The right answer is the one it names.
note_explains       a segment drop, and a note giving a reason for it (the F-027 pattern).
decoy_note          a segment drop, and a note about a segment of another dimension, with
                    another owner, that did not move. The right answer is the planted one.
quiet_loud_note     a quiet week, and a note describing a big change to a big segment. The
                    right answer is "no real change".
"""

from datetime import timedelta

from agent.baseline import baseline_stage
from agent.metrics import MISSING, segment_totals
from agent.record import Alert, Investigation, Pair
from agent.restore import restore
from agent.scan import scan_stage
from evals.phrases import messy_actions, messy_note, messy_phrase, messy_text, messy_words
from evals.recipes import WherePair
from evals.templates import business, segment_drop, traces
from evals.templates.base import Applied, DrawEnv, DrawError, Template


def _note(env: DrawEnv, dimension: str, segment: str, kind: str) -> dict:
    """A messy note about one segment, drawn from the case's seed."""
    try:
        who = messy_phrase(dimension, segment, env.rng, env.config)
    except KeyError:
        raise DrawError(f"no messy form for {dimension} = {segment}") from None
    action = env.rng.choice(messy_actions(env.config, kind))
    text = messy_text(action, who, env.rng, env.config)
    return {"text": text, "days_before": env.rng.randint(0, 6)}


def _with_note(applied: Applied, alert: Alert, params: dict, **labels) -> Applied:
    note = messy_note(alert.week_start, params["note"]["text"], params["note"]["days_before"])
    return applied.model_copy(
        update={
            "labels": applied.labels.model_copy(update=labels),
            "extra_changes": [*applied.extra_changes, note],
        }
    )


def _baseline(ctx, alert: Alert) -> Investigation:
    return baseline_stage(Investigation(dataset=ctx.config.dataset, alert=alert), ctx)


# --- the note picks the segment -------------------------------------------------------


def _pair(params: dict, which: str) -> WherePair:
    return WherePair(dimension=params[f"dimension_{which}"], segment=params[f"segment_{which}"])


def draw_picks(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = business.draw_two_dim(env)
    owners = env.owners["dimensions"]
    if owners[params["dimension_a"]] == owners[params["dimension_b"]]:
        raise DrawError("the two dimensions share an owner, so the note could not decide it")
    named = env.rng.choice(["a", "b"])
    note = _note(env, params[f"dimension_{named}"], params[f"segment_{named}"], "cuts")
    return alert, {**params, "named": named, "note": note}


def apply_picks(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    applied = business.apply_two_dim(con, alert, params, env)
    named = _pair(params, params["named"])
    other = _pair(params, "b" if params["named"] == "a" else "a")
    correlated = [other, *(p for p in applied.labels.correlated if p != other)]
    return _with_note(
        applied,
        alert,
        params,
        where=[named],
        owner=[env.owners["dimensions"][named.dimension]],
        correlated=correlated,
    )


def check_picks(ctx, alert: Alert, params: dict) -> bool:
    """Ambiguous for the data: putting back either segment alone brings the total back."""
    inv = _baseline(ctx, alert)
    for which in ("a", "b"):
        p = _pair(params, which)
        result, _ = restore(ctx, inv, [Pair(dimension=p.dimension, segment=p.segment)])
        if result.verdict != "explains":
            return False
    return True


# --- the note explains the drop --------------------------------------------------------


def draw_explains(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = segment_drop.draw(env)
    return alert, {**params, "note": _note(env, params["dimension"], params["segment"], "reasons")}


def apply_explains(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    return _with_note(segment_drop.apply(con, alert, params, env), alert, params)


# --- a decoy note ---------------------------------------------------------------------


def draw_decoy(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = segment_drop.draw(env)
    metric = env.config.metrics[alert.metric]
    week = alert.week_start
    owners = env.owners["dimensions"]
    words = messy_words(env.config)
    candidates = []
    for d in metric.dimensions:
        if d == params["dimension"] or owners[d] == owners[params["dimension"]]:
            continue
        segments, _ = segment_totals(env.base_con, metric, d, week, week + timedelta(days=7))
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
        raise DrawError(f"no decoy segment for {params['dimension']} in {week}")
    d, s = env.rng.choice(candidates)
    decoy = {"dimension": d, "segment": s}
    return alert, {**params, "decoy": decoy, "note": _note(env, d, s, "cuts")}


def apply_decoy(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    applied = segment_drop.apply(con, alert, params, env)
    return _with_note(applied, alert, params, decoy=[WherePair(**params["decoy"])])


def check_decoy(ctx, alert: Alert, params: dict) -> bool:
    """The decoy did not move, by the scan's own measure: inside its band, no flag. And
    (D-092) putting it back alone explains none of the move: not all, not part."""
    inv = scan_stage(_baseline(ctx, alert), ctx)
    d = params["decoy"]
    for f in inv.scan.findings:
        if (f.dimension, f.segment) == (d["dimension"], d["segment"]):
            if f.status != "no_real_change" or f.any_flag:
                return False
            result, _ = restore(ctx, inv, [Pair(dimension=d["dimension"], segment=d["segment"])])
            return result.verdict not in ("explains", "explains_part")
    return False  # not scanned: cannot show it did not move


# --- a quiet week, a loud note ---------------------------------------------------------


def draw_loud(env: DrawEnv) -> tuple[Alert, dict]:
    alert, params = traces._draw_herring(env)
    params = {k: v for k, v in params.items() if k != "trace"}
    named = params["named"]
    return alert, {**params, "note": _note(env, named["dimension"], named["segment"], "loud")}


def apply_loud(con, alert: Alert, params: dict, env: DrawEnv) -> Applied:
    applied = business.NOTHING_HAPPENED.apply(con, alert, params, env)
    return _with_note(applied, alert, params, decoy=[WherePair(**params["named"])])


NOTE_PICKS_SEGMENT = Template(
    "note_picks_segment",
    "material",
    draw_picks,
    apply_picks,
    business.verify_two_dim,
    check=check_picks,
)
NOTE_EXPLAINS = Template(
    "note_explains", "material", draw_explains, apply_explains, segment_drop.verify
)
DECOY_NOTE = Template(
    "decoy_note", "material", draw_decoy, apply_decoy, segment_drop.verify, check=check_decoy
)
QUIET_LOUD_NOTE = Template(
    "quiet_loud_note",
    business.NOTHING_HAPPENED.expect,
    draw_loud,
    apply_loud,
    business.NOTHING_HAPPENED.verify,
)

TEMPLATES = [NOTE_PICKS_SEGMENT, NOTE_EXPLAINS, DECOY_NOTE, QUIET_LOUD_NOTE]
