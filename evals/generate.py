"""Seeds -> case files (decisions D-012, D-022).

For each case in the plan, a template draws parameters from the case's own
seed, the case is built, and it must pass its self-check:
  - the template's verify() says the change is really there, and
  - a business change is material, measured two ways (decision D-025, amended after
    the final review): the planted change moved the week at least 10% against the
    untouched data, AND the built week is at least 10% off its own baseline (the
    median of the 4 weeks before), which is what any detector actually sees.
    Whether B1's noise band notices is never asked: that is B1's result.
A draw that fails is thrown away and drawn again with the next seed, up to
MAX_REDRAWS times; the case file records how many redraws it took.

Cases may only be planted in eligible weeks: weeks with room for history,
outside every real-event window, and quiet on the untouched data: under 10% off
their own baseline, every data check passing. B1's band is not consulted, so the
"nothing happened" controls are not chosen by the detector they test.
"""

import json
import random
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

from agent.baseline import baseline_stage, judge_week
from agent.config import DatasetConfig, load_config
from agent.context import open_context
from agent.metrics import weekly_series
from agent.record import Alert, Investigation
from agent.validate import validate_stage
from evals.build import base_fingerprint, materialise, recipe_hash, setup_digest
from evals.recipes import Case, EvalConfig, Labels
from evals.simulate import build_context
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, DrawError, simple_weeks

MAX_REDRAWS = 100  # 40 (D-063 ruling) ran out on a held-out mix_shift_traced draw (F-022)
MATERIAL_CHANGE = 0.10  # a planted business change moves the week's total at least 10%


def is_material(before: float, after: float, observed: float | None) -> bool:
    """Planted effect (after against before, same week) and observed change (the built
    week against its own baseline, as a fraction) must both be at least MATERIAL_CHANGE."""
    return (
        bool(before)
        and abs(after / before - 1) >= MATERIAL_CHANGE
        and observed is not None
        and abs(observed) >= MATERIAL_CHANGE
    )


def observed_change(values: dict, week: date, change_as: str, data_start: date) -> float | None:
    """The week against the median of its 4 earlier weeks, always as a fraction."""
    r = judge_week(values, week, change_as, data_start)
    if r.value is None or not r.baseline:
        return None
    return r.value / r.baseline - 1


QUIET_TEMPLATES = ("nothing_happened", "quiet_loud_note", "quiet_week")  # D-092


def case_key(template: str, alert: Alert, params: dict) -> tuple[str, str, date, str]:
    """What makes two cases the same case: template, metric, week and planted change
    (F-022). A quiet week has no planted change, so its key is its metric and week, whatever
    its note: two quiet cases on one week are the same case (D-092)."""
    if template in QUIET_TEMPLATES:
        return "quiet", alert.metric, alert.week_start, ""
    return template, alert.metric, alert.week_start, json.dumps(params, sort_keys=True)


class GenerationError(RuntimeError):
    """A template could not produce a case that passes its self-check."""


@dataclass
class Workspace:
    config: DatasetConfig
    eval_config: EvalConfig
    owners: dict
    base_db: Path
    context_src: Path
    out_root: Path  # where built cases are cached
    config_src: Path | None = None  # default: semantic/<dataset>
    dashboards_src: Path | None = None  # default: dashboards/<dataset>
    _eligible: dict[str, list[date]] = field(default_factory=dict)
    _base_ready: bool = False


def _base_context(ws: Workspace) -> Path:
    """The simulated context of the untouched data, rebuilt once per workspace (per run),
    so it can never be stale (final review, finding 1)."""
    folder = ws.out_root / "_base" / "context"
    if not ws._base_ready:
        ws._base_ready = True
        with duckdb.connect(str(ws.base_db), read_only=True) as con:
            build_context(con, ws.config, ws.context_src, folder, seed=ws.eval_config.context_seed)
    return folder


def eligible_weeks(ws: Workspace, metric: str) -> list[date]:
    """Weeks a case on this metric may be planted in (see the module docstring)."""
    if metric in ws._eligible:
        return ws._eligible[metric]
    m = ws.config.metrics[metric]
    weeks = []
    with open_context(ws.base_db, ws.config, _base_context(ws)) as ctx:
        series, _ = weekly_series(ctx.con, m, ws.config.data_start, ws.config.data_end)
        values = {w: v.value for w, v in series.items()}
        for week in simple_weeks(ws.config, ws.eval_config):
            change = observed_change(values, week, m.change_as, ws.config.data_start)
            if change is None or abs(change) >= MATERIAL_CHANGE:
                continue
            inv = Investigation(
                dataset=ws.config.dataset, alert=Alert(metric=metric, week_start=week)
            )
            if all(c.passed for c in validate_stage(inv, ctx).checks):
                weeks.append(week)
    ws._eligible[metric] = weeks
    return weeks


def _passes(template, ws: Workspace, built, base_con, alert, params, seed: str) -> bool:
    env = DrawEnv(
        config=ws.config,
        eval_config=ws.eval_config,
        owners=ws.owners,
        base_con=base_con,
        rng=random.Random(f"{seed}:verify"),
        weeks=lambda m: eligible_weeks(ws, m),
    )
    config = load_config(built.config_dir)  # the case's own config (D-028)
    with open_context(built.db_path, config, built.context_dir, built.dashboards_dir) as ctx:
        if not template.verify(ctx.con, base_con, alert, params, env):
            return False
        if template.check is not None and not template.check(ctx, alert, params):
            return False
        if template.expect is None:
            return True
        if template.expect == "material":
            metric = ws.config.metrics[alert.metric]
            week = alert.week_start
            before = weekly_series(base_con, metric, week, week)[0][week].value
            series, _ = weekly_series(ctx.con, metric, ws.config.data_start, week)
            values = {w: v.value for w, v in series.items()}
            observed = observed_change(values, week, metric.change_as, ws.config.data_start)
            return is_material(before or 0.0, values[week] or 0.0, observed)
        inv = baseline_stage(Investigation(dataset=ws.config.dataset, alert=alert), ctx)
        return inv.baseline.status == template.expect


def _one_case(
    split, seed, index, template, ws, base_con, fingerprint, templates, avoid=frozenset()
) -> Case:
    for redraw in range(MAX_REDRAWS + 1):
        case_seed = f"{seed}:{split}:{index}:{redraw}"
        env = DrawEnv(
            config=ws.config,
            eval_config=ws.eval_config,
            owners=ws.owners,
            base_con=base_con,
            rng=random.Random(case_seed),
            weeks=lambda m: eligible_weeks(ws, m),
        )
        try:
            alert, params = template.draw(env)
        except DrawError:
            continue
        if case_key(template.name, alert, params) in avoid:  # a copy of a dev case (F-022)
            continue
        case = Case(
            id=f"{split}-{index:03d}",
            dataset=ws.config.dataset,
            split=split,
            template=template.name,
            seed=case_seed,
            redraws=redraw,
            alert=alert,
            params=params,
            labels=Labels(cause_type="no_real_change", owner=[], why="none"),  # replaced below
        )
        setup = setup_digest(
            ws.config,
            ws.eval_config,
            ws.context_src,
            template.name,
            templates,
            dashboards_src=ws.dashboards_src,
        )
        folder = ws.out_root / recipe_hash(case, fingerprint, setup)
        built, applied = materialise(
            case,
            ws.config,
            ws.eval_config,
            ws.base_db,
            ws.context_src,
            folder,
            templates,
            config_src=ws.config_src,
            dashboards_src=ws.dashboards_src,
        )
        if _passes(template, ws, built, base_con, alert, params, case_seed):
            (folder / "DONE").write_text(applied.labels.model_dump_json(), encoding="utf-8")
            return case.model_copy(update={"labels": applied.labels})
        shutil.rmtree(folder)
    raise GenerationError(
        f"{template.name}: no draw passed its self-check in {MAX_REDRAWS + 1} tries "
        f"(case {index} of the plan)"
    )


def generate_cases(
    split: str,
    seed: int,
    plan: list[tuple[str, int]],
    ws: Workspace,
    templates=TEMPLATES,
    avoid: frozenset[tuple] = frozenset(),
) -> list[Case]:
    """Generate the plan's cases in order, with ids <split>-001 upward. A draw that
    repeats an `avoid` key (`case_key`) is redrawn."""
    fingerprint = base_fingerprint(ws.base_db)
    cases, index = [], 0
    with duckdb.connect(str(ws.base_db), read_only=True) as base_con:
        for name, count in plan:
            for _ in range(count):
                index += 1
                cases.append(
                    _one_case(
                        split,
                        seed,
                        index,
                        templates[name],
                        ws,
                        base_con,
                        fingerprint,
                        templates,
                        avoid,
                    )
                )
    return cases


SEALED = (
    "heldout",
    "transfer",
    "v2",
    "v3",
    "v4",
)  # generated once, never opened before their one run


def split_cases(split: str, ws: Workspace, avoid: set[tuple], templates=TEMPLATES) -> list[Case]:
    """The cases of a split that has its own seed and plan in the eval config: held-out
    (D-073), and the second dataset's shake-out and transfer sets (D-076). Never a copy
    of an `avoid` case (`case_key`; F-022: dev uses nearly every eligible week)."""
    seed = getattr(ws.eval_config, f"{split}_seed", None)
    steps = getattr(ws.eval_config, f"{split}_plan", None)
    if seed is None or not steps:
        raise GenerationError(f"the eval config has no {split}_seed and {split}_plan")
    plan = [(step["template"], step["count"]) for step in steps]
    return generate_cases(split, seed, plan, ws, templates, frozenset(avoid))
