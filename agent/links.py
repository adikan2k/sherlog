"""B1+'s rule that links written text to the segments it names (decision D-062).

A segment is known by its code (SP, credit_card), by the code written as words
(credit card) and by any alias its dimension lists in dataset.yaml (the state names).
A short upper-case code, or a code with no letters (a price band, "200+"), must appear
as a whole word in its own case, so "SP" is found and "spa" or "sp" are not; every other name matches as whole words, ignoring case and
accents. A name inside a longer matched name does not count. Nothing here guesses:
a paraphrase is left to the model, and code then tests what the model claims.
"""

import re
import unicodedata

from agent.config import DatasetConfig
from agent.record import Pair, SegmentFinding


def _fold(text: str) -> str:
    """Lower case, accents removed: "São Paulo" -> "sao paulo"."""
    plain = unicodedata.normalize("NFKD", text)
    return "".join(c for c in plain if not unicodedata.combining(c)).lower()


def _names(dimension: str, segment: str, config: DatasetConfig) -> list[tuple[str, bool]]:
    """(name, exact) pairs: exact names match in their own case, the rest folded."""
    out = []
    if not any(c.isalpha() for c in segment):  # a code with no letters (a price band): as is
        return [(segment, True)]
    if re.fullmatch(r"[A-Z]{2,3}", segment):
        out.append((segment, True))
    words = segment.replace("_", " ").strip()
    if re.search(r"[A-Za-z]{3}", words) and not re.fullmatch(r"[A-Z]{2,3}", segment):
        out.append((_fold(words), False))
    out += [(_fold(a), False) for a in config.aliases.get(dimension, {}).get(segment, [])]
    return out


def _spans(text: str, name: str, exact: bool) -> list[tuple[int, int]]:
    haystack = text if exact else _fold(text)
    pattern = rf"(?<!\w){re.escape(name)}(?!\w)"
    return [m.span() for m in re.finditer(pattern, haystack)]


def linked_pairs(text: str, findings: list[SegmentFinding], config: DatasetConfig) -> list[Pair]:
    """The scanned segments `text` names, in the order of `findings`."""
    hits = []  # (start, end, index of the finding)
    for i, f in enumerate(findings):
        for name, exact in _names(f.dimension, f.segment, config):
            hits += [(a, b, i) for a, b in _spans(text, name, exact)]
    inside = {
        (a, b, i) for a, b, i in hits for c, d, _ in hits if c <= a and b <= d and (c, d) != (a, b)
    }
    named = {i for a, b, i in hits if (a, b, i) not in inside}
    return [
        Pair(dimension=f.dimension, segment=f.segment) for i, f in enumerate(findings) if i in named
    ]
