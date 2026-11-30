"""Evidence validity for numbers a model typed itself (DESIGN-WEEK2 7, decision D-038).

The agent never types numbers (code fills its placeholders), so its validity is the
adjudicator's re-run. B0 and the ablation do type them; this check asks, for each
number in their text, whether some number they were shown says the same thing at the
precision the text shows. "12.5%" matches 0.12534; "1,234" matches 1234.4. A sign is
not required to match: "fell 12.5%" reports a change of -0.125.
"""

import re
from typing import Any

DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
NUMBER = re.compile(r"(?<![\w.])([-+−]?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%?)")


def _tokens(text: str) -> list[tuple[float, int]]:
    """(value, decimals shown), with a percentage as a fraction and two more decimals."""
    out = []
    for sign, whole, frac, pct in NUMBER.findall(DATE.sub(" ", text)):
        value = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        decimals = len(frac)
        if pct:
            value, decimals = value / 100, decimals + 2
        out.append((-value if sign in "-−" and sign else value, decimals))
    return out


def numbers_in(text: str) -> list[float]:
    return [v for v, _ in _tokens(text)]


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
    for value, decimals in tokens:
        tolerance = 0.5 * 10**-decimals + 1e-12
        if any(abs(abs(s) - abs(value)) <= tolerance for s in pool):
            ok += 1
    return ok / len(tokens)
