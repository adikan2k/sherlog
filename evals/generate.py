"""Seeds -> case files (decisions D-012, D-022).

For each case in the plan, a template draws parameters from the case's own
seed, the case is built, and it must pass its self-check:
  - the template's verify() says the change is really there, and
  - a business change is material: the week's total moved by at least 10% against
    the untouched data; a "nothing happened" case is still quiet (decision D-025).
    Whether B1's noise band notices a change is never asked: that is B1's result.
A draw that fails is thrown away and drawn again with the next seed, up to
MAX_REDRAWS times; the case file records how many redraws it took.

Cases may only be planted in eligible weeks: weeks with room for history,
outside every real-event window, and quiet on the untouched data (inside the
band, every data check passing), so the planted change is the only thing wrong.
"""

import random
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

from agent.baseline import baseline_stage, judge_week
from agent.config import DatasetConfig
from agent.context import open_context
from agent.metrics import weekly_series
from agent.record import Alert, Investigation
from agent.validate import validate_stage
from evals.build import base_fingerprint, materialise, recipe_hash
from evals.recipes import Case, EvalConfig, Labels
from evals.simulate import build_context
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, DrawError, simple_weeks

MAX_REDRAWS = 20
MATERIAL_CHANGE = 0.10  # a planted business change moves the week's total at least 10%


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
    _eligible: dict[str, list[date]] = field(default_factory=dict)


def _base_context(ws: Workspace) -> Path:
    """The simulated context of the untouched data, built once per workspace."""
    folder = ws.out_root / "_base" / "context"
    if not (folder / "pipeline_runs.jsonl").is_file():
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
            if judge_week(values, week, m.change_as, ws.config.data_start).status != (
                "no_real_change"
            ):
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
    with open_context(built.db_path, ws.config, built.context_dir) as ctx:
        if not template.verify(ctx.con, base_con, alert, params, env):
            return False
        if template.expect is None:
            return True
        if template.expect == "material":
            metric = ws.config.metrics[alert.metric]
            week = alert.week_start
            before = weekly_series(base_con, metric, week, week)[0][week].num
            after = weekly_series(ctx.con, metric, week, week)[0][week].num
            return bool(before) and abs(after / before - 1) >= MATERIAL_CHANGE
        inv = baseline_stage(Investigation(dataset=ws.config.dataset, alert=alert), ctx)
        return inv.baseline.status == template.expect


def _one_case(split, seed, index, template, ws, base_con, fingerprint, templates) -> Case:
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
        folder = ws.out_root / recipe_hash(case, fingerprint)
        built, applied = materialise(
            case, ws.config, ws.eval_config, ws.base_db, ws.context_src, folder, templates
        )
        if _passes(template, ws, built, base_con, alert, params, case_seed):
            (folder / "DONE").write_text("", encoding="utf-8")
            return case.model_copy(update={"labels": applied.labels})
        shutil.rmtree(folder)
    raise GenerationError(
        f"{template.name}: no draw passed its self-check in {MAX_REDRAWS + 1} tries "
        f"(case {index} of the plan)"
    )


def generate_cases(
    split: str, seed: int, plan: list[tuple[str, int]], ws: Workspace, templates=TEMPLATES
) -> list[Case]:
    """Generate the plan's cases in order, with ids <split>-001 upward."""
    fingerprint = base_fingerprint(ws.base_db)
    cases, index = [], 0
    with duckdb.connect(str(ws.base_db), read_only=True) as base_con:
        for name, count in plan:
            for _ in range(count):
                index += 1
                cases.append(
                    _one_case(
                        split, seed, index, templates[name], ws, base_con, fingerprint, templates
                    )
                )
    return cases
