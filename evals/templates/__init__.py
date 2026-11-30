"""All case templates, by name. The contract is in evals/templates/base.py."""

from evals.templates import segment_drop

TEMPLATES = {t.name: t for t in (segment_drop.TEMPLATE,)}
