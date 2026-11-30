"""B1: the investigation with statistics only, no model (decisions D-014, D-021).

Each stage takes the record and returns it with its part filled in. The order
matters: did it move, what changed, is the data healthy, where did it move,
what kind of cause, who should act. In week 2 the same functions become nodes
of the agent's graph, so B1 and the agent share every deterministic step.
"""

from agent.answer import answer_stage
from agent.attribute import attribute_stage
from agent.baseline import baseline_stage
from agent.changes import changes_stage
from agent.classify import classify_stage
from agent.context import RunContext
from agent.reconcile import reconcile_stage
from agent.record import Alert, Investigation
from agent.route import route_stage
from agent.scan import scan_stage
from agent.validate import validate_stage

STAGES = [
    baseline_stage,
    changes_stage,
    validate_stage,
    reconcile_stage,
    scan_stage,
    attribute_stage,
    classify_stage,
    route_stage,
    answer_stage,
]


def run_b1(alert: Alert, ctx: RunContext) -> Investigation:
    inv = Investigation(dataset=ctx.config.dataset, alert=alert)
    for stage in STAGES:
        inv = stage(inv, ctx)
    return inv
