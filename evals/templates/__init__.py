"""All case templates, by name. The contract is in evals/templates/base.py."""

from evals.templates import business, config_bugs, data_bugs, segment_drop, traces, traps, v2, v3

TEMPLATES = {
    t.name: t
    for t in (
        segment_drop.TEMPLATE,
        business.TWO_DIM_DROP,
        business.MIX_SHIFT,
        business.TWO_CAUSES,
        business.NOTHING_HAPPENED,
        data_bugs.MISSING_DAY,
        data_bugs.DUPLICATE_LOAD,
        data_bugs.UNIT_CHANGE,
        data_bugs.PARTIAL_DAY,
        data_bugs.TIMEZONE_SHIFT,
        data_bugs.TRUNCATION,
        *config_bugs.TEMPLATES,
        *traces.TEMPLATES,
        *traps.TEMPLATES,
        *v2.TEMPLATES,
        *v3.TEMPLATES,
    )
}
