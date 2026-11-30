"""Stage 5: what kind of cause is it? Rule-based, for B1 (decision D-020).

The rules, in order; the first that applies decides:
  1. a data check failed      -> pipeline_data_bug, on that check's table
  2. too little history       -> no cause type (cannot judge)
  3. inside the normal band   -> no_real_change
  4. outside the normal band  -> internal_business_change

A change-log entry never decides on its own. B1 cannot yet tell an internal
change from an external event, nor spot definition changes or dashboard bugs.
"""

from agent.context import RunContext
from agent.record import Classification, Investigation


def classify_stage(inv: Investigation, ctx: RunContext) -> Investigation:
    failed = [c for c in inv.checks if not c.passed]
    status = inv.baseline.status if inv.baseline else "too_little_history"
    if failed:
        result = Classification(
            cause_type="pipeline_data_bug", object=failed[0].table, rule="check_failed"
        )
    elif status == "too_little_history":
        result = Classification(cause_type=None, object=None, rule="too_little_history")
    elif status == "no_real_change":
        result = Classification(cause_type="no_real_change", object=None, rule="inside_band")
    else:
        result = Classification(
            cause_type="internal_business_change", object=None, rule="outside_band"
        )
    return inv.model_copy(update={"classification": result})
