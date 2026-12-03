"""Stage 6: who should act? A lookup in owners.yaml, never a guess (decision D-020).

data bug          the owner of the pipeline a change-log entry names for that
                  table; otherwise the owner of the table itself
business change   the top-ranked segment's own team when owners.yaml lists one (D-082),
                  otherwise its dimension's owner; plus the next dimension's owner when it
                  is nearly as surprising
no real change    nobody
"""

from pathlib import Path

import yaml

from agent.context import RunContext
from agent.record import Investigation, Routing

CLOSE_RATIO = 0.8  # a second dimension this close in surprise gets its owner named too
UNOWNED = "unowned"


def load_owners(context_dir: Path) -> dict:
    path = context_dir / "owners.yaml"
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _lookup(owners: dict, section: str, name: str) -> tuple[str, str | None]:
    """(owner, problem). problem says what was missing when there is no owner."""
    owner = owners.get(section, {}).get(name)
    if owner:
        return owner, None
    return UNOWNED, f"no owner listed for {section[:-1]} {name}"


def _lookup_segment(owners: dict, dimension: str, segment: str) -> tuple[str, str | None]:
    """A segment's own team when `segments` lists it (D-082), otherwise its dimension's owner."""
    team = owners.get("segments", {}).get(dimension, {}).get(segment)
    if team:
        return team, None
    return _lookup(owners, "dimensions", dimension)


def _route_data_bug(inv: Investigation, ctx: RunContext, owners: dict) -> Routing:
    table = inv.classification.object
    for hit in inv.changes:
        kind, _, name = hit.object.partition(":")
        pipeline = ctx.config.pipelines.get(name)
        if kind == "pipeline" and pipeline and pipeline.table == table:
            owner, problem = _lookup(owners, "pipelines", name)
            reason = (
                f"data check failed on table {table}; change-log entry {hit.id} "
                f"({hit.date}) names pipeline {name}"
            )
            return Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))
    owner, problem = _lookup(owners, "tables", table)
    reason = f"data check failed on table {table}; no change-log entry names its pipeline"
    return Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))


def _route_business_change(inv: Investigation, ctx: RunContext, owners: dict) -> Routing:
    ranked = inv.attribution.ranked if inv.attribution else []
    has_flags = any(f.flagged for f in (inv.scan.findings if inv.scan else []))
    if not ranked and not has_flags:
        owner, problem = _lookup(owners, "metrics", inv.alert.metric)
        reason = "the number moved but no segment stands out; routed to the metric's owner"
        return Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))

    flagged = [f for f in (inv.scan.findings if inv.scan else []) if f.flagged]
    if flagged:
        top = flagged[0]
        owner, problem = _lookup_segment(owners, top.dimension, top.segment)
        reason = f"{top.dimension} = {top.segment} moved outside its own normal range" + (
            f"; {problem}" if problem else ""
        )
        return Routing(owners=[owner], reason=reason)

    first = ranked[0]
    owner, problem = _lookup_segment(owners, first.dimension, first.segment)
    names = [owner]
    reason = f"the move is concentrated in {first.dimension} = {first.segment}"
    problems = [problem] if problem else []

    runner_up = next((i for i in ranked if i.dimension != first.dimension), None)
    if runner_up and runner_up.surprise >= CLOSE_RATIO * first.surprise:
        second, problem = _lookup(owners, "dimensions", runner_up.dimension)
        if second not in names:
            names.append(second)
            reason += (
                f"; {runner_up.dimension} = {runner_up.segment} is nearly as surprising, "
                "so its owner is named too"
            )
        if problem:
            problems.append(problem)
    return Routing(owners=names, reason="; ".join([reason, *problems]))


def route_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    owners = load_owners(ctx.context_dir)
    cause = inv.classification.cause_type if inv.classification else None
    if cause == "pipeline_data_bug":
        routing = _route_data_bug(inv, ctx, owners)
    elif cause == "dashboard_logic_bug":
        name = inv.classification.object
        owner, problem = _lookup(owners, "dashboards", name)
        reason = f"the {name} dashboard disagrees with the official definition"
        routing = Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))
    elif cause == "definition_change":
        name = inv.classification.object
        owner, problem = _lookup(owners, "metrics", name)
        reason = f"a new definition of {name} took effect; its owner should tell dashboard readers"
        routing = Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))
    elif cause == "internal_business_change":
        routing = _route_business_change(inv, ctx, owners)
    elif cause == "external_event":  # a broad move in a calendar-event week (D-048)
        name = inv.alert.metric
        owner, problem = _lookup(owners, "metrics", name)
        reason = f"a calendar event moved {name} across the board; its owner should note it"
        routing = Routing(owners=[owner], reason=reason + (f"; {problem}" if problem else ""))
    elif cause == "no_real_change":
        routing = Routing(owners=[], reason="no real change; the alert can be closed")
    else:
        routing = Routing(owners=[], reason="too little history to judge; nobody routed")
    return inv.model_copy(update={"routing": routing})
