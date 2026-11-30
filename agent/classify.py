"""Stage: what kind of cause is it? B1+'s rules (decisions D-020, D-032).

The rules, in order; the first that applies decides:
  1. a data check failed                          -> pipeline_data_bug, on that table
  2. the dashboard disagrees with the definition  -> dashboard_logic_bug, on that dashboard
  3. a new metric definition took effect          -> definition_change, on that metric
  4. too little history for the total and for every segment -> cannot judge
  5. the total, or any flagged segment, is outside its own band -> internal_business_change
  6. otherwise                                    -> no_real_change

A change-log entry never decides on its own. B1+ cannot yet tell an internal change
from an external event (the event calendar arrives in week 3).
"""

from datetime import timedelta

from agent.config import versions_in
from agent.context import RunContext
from agent.record import Classification, Investigation
from agent.stats import BASELINE_WEEKS


def classify_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    metric = ctx.config.metrics[inv.alert.metric]
    week = inv.alert.week_start
    failed = [c for c in inv.checks if not c.passed]
    status = inv.baseline.status if inv.baseline else "too_little_history"
    findings = inv.scan.findings if inv.scan else []
    new_versions = versions_in(
        metric, week - timedelta(weeks=BASELINE_WEEKS), week + timedelta(days=6)
    )

    if failed:
        result = Classification(
            cause_type="pipeline_data_bug", object=failed[0].table, rule="check_failed"
        )
    elif inv.reconcile is not None and inv.reconcile.mismatch:
        result = Classification(
            cause_type="dashboard_logic_bug",
            object=inv.reconcile.dashboard,
            rule="dashboard_mismatch",
        )
    elif new_versions:
        result = Classification(
            cause_type="definition_change", object=metric.name, rule="new_definition"
        )
    elif status == "too_little_history" and all(f.status == "too_little_history" for f in findings):
        result = Classification(cause_type=None, object=None, rule="too_little_history")
    elif status == "moved" or any(f.flagged for f in findings):
        result = Classification(
            cause_type="internal_business_change", object=None, rule="outside_band"
        )
    else:
        result = Classification(cause_type="no_real_change", object=None, rule="inside_band")
    return inv.model_copy(update={"classification": result})
