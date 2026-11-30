"""Evidence validity for numbers a model typed itself (DESIGN-WEEK2 7, decisions D-038, D-039).

The agent never types numbers (code fills its placeholders), so its validity is the
adjudicator's re-run. B0 and the ablation do type them; this check asks, for each
number in their text, whether some number they were shown says the same thing at the
precision the text shows. "12.5%" matches 0.12534; "1,234" matches 1234.4; "2.3 points"
matches a rate change of 0.023. An unsigned number may match either sign ("fell 12.5%"
reports -0.125); a stated sign must agree. Dates and words like "4-week" are not
numbers the row reports.
"""

import re
from typing import Any

MONTHS = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DATES = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b{MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b"),
    re.compile(rf"\b\d{{1,2}}\s+{MONTHS}\s+\d{{4}}\b"),
    re.compile(rf"\b{MONTHS}\s+\d{{4}}\b"),
]
NUMBER = re.compile(
    r"(?<![\w.])([-+−]?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?![\w-])(%|\s*points?\b)?"
)


def _tokens(text: str) -> list[tuple[float, int, bool]]:
    """(value, decimals shown, sign stated). A percentage or "points" is a fraction, shown
    to two more decimals."""
    for date in DATES:
        text = date.sub(" ", text)
    out = []
    for sign, whole, frac, unit in NUMBER.findall(text):
        value = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        decimals = len(frac)
        if unit:
            value, decimals = value / 100, decimals + 2
        negative = sign in ("-", "−")
        out.append((-value if negative else value, decimals, bool(sign)))
    return out


def numbers_in(text: str) -> list[float]:
    return [v for v, _, _ in _tokens(text)]


def _flatten(x) -> list[float]:
    if isinstance(x, bool):
        return []
    if isinstance(x, int | float):
        return [float(x)]
    if isinstance(x, dict):
        return [n for v in x.values() for n in _flatten(v)]
    if isinstance(x, list | tuple):
        return [n for v in x for n in _flatten(v)]
    return []


def typed_validity(text: str, sources: list[Any]) -> float | None:
    """Share of the text's numbers that some source number matches; None if it has none."""
    tokens = _tokens(text)
    if not tokens:
        return None
    pool = _flatten(sources)
    ok = 0
    for value, decimals, signed in tokens:
        tolerance = 0.5 * 10**-decimals + 1e-12
        if signed:
            hit = any(abs(s - value) <= tolerance for s in pool)
        else:
            hit = any(abs(abs(s) - abs(value)) <= tolerance for s in pool)
        ok += hit
    return ok / len(tokens)
