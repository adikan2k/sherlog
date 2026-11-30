"""All case templates, by name. The contract is in evals/templates/base.py."""

from evals.templates import business, data_bugs, segment_drop

TEMPLATES = {
    t.name: t
    for t in (
        segment_drop.TEMPLATE,
        business.TWO_DIM_DROP,
        business.MIX_SHIFT,
        business.NOTHING_HAPPENED,
        data_bugs.MISSING_DAY,
        data_bugs.DUPLICATE_LOAD,
        data_bugs.UNIT_CHANGE,
    )
}
