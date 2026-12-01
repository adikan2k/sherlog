"""Stage 2: what changed recently? (gameplan section 4, check 1)

Looks in the (simulated) change log for entries from 14 days before the alert
week to its last day that touch something the metric is built from: the metric
itself, a table it depends on, or a pipeline that loads one of those tables.

A hit is a lead, never a verdict. The log is full of harmless entries, so
"something changed nearby" proves nothing on its own; the data checks decide.
"""

import json
from datetime import timedelta
from pathlib import Path

from agent.context import RunContext
from agent.record import ChangeHit, Investigation

CHANGE_WINDOW_DAYS_BEFORE = 14
BUSINESS = "business_change"  # a promotion, a price or shipping change, a launch (D-062)


def load_changelog(context_dir: Path) -> list[ChangeHit]:
    """Every entry in the context folder's change log; none if there is no log."""
    path = context_dir / "changelog.jsonl"
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [ChangeHit.model_validate(json.loads(line)) for line in lines if line]


def changes_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    metric = ctx.config.metrics[inv.alert.metric]
    watched = {f"metric:{metric.name}"}
    watched |= {f"table:{table}" for table in metric.depends_on}
    watched |= {
        f"pipeline:{name}"
        for name, pipeline in ctx.config.pipelines.items()
        if pipeline.table in metric.depends_on
    }
    first = inv.alert.week_start - timedelta(days=CHANGE_WINDOW_DAYS_BEFORE)
    last = inv.alert.week_start + timedelta(days=6)

    hits = [  # a business entry may concern any segment, so it is kept whatever its object
        entry
        for entry in load_changelog(ctx.context_dir)
        if (entry.object in watched or entry.kind == BUSINESS) and first <= entry.date <= last
    ]
    hits.sort(key=lambda h: (h.date, h.id), reverse=True)
    return inv.model_copy(update={"changes": hits})
