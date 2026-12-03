"""What changed since the last report (D-082, spec 5.8): written by code from two saved
records, never by the model. Numbers are formatted here and nowhere else."""

from __future__ import annotations

from agent.record import Investigation


def _pair(inv: Investigation) -> dict | None:
    if inv.answer is None or not inv.answer.pairs:
        return None
    return inv.answer.pairs[0].model_dump()


def _outside(inv: Investigation, dimension: str) -> tuple[int, int]:
    """How many of the dimension's segments were outside their usual range, of how many."""
    found = [f for f in (inv.scan.findings if inv.scan else []) if f.dimension == dimension]
    return sum(f.any_flag for f in found), len(found)


def what_changed(before: Investigation, now: Investigation) -> dict:
    """Cause type, named segment and value then and now; and, for the dimension last named,
    how many of its segments were outside their usual range then and now."""
    pair_then, pair_now = _pair(before), _pair(now)
    named = pair_now or pair_then
    segments = None
    if named:
        outside_then, total_then = _outside(before, named["dimension"])
        outside_now, total_now = _outside(now, named["dimension"])
        segments = {
            "dimension": named["dimension"],
            "outside_then": outside_then,
            "outside_now": outside_now,
            "segments": total_now,
            "segments_then": total_then,
        }
    b_then, b_now = before.baseline, now.baseline
    return {
        "then_day": before.alert.week_start.isoformat(),
        "now_day": now.alert.week_start.isoformat(),
        "cause_type": {
            "then": before.answer.cause_type if before.answer else None,
            "now": now.answer.cause_type if now.answer else None,
        },
        "pair": {"then": pair_then, "now": pair_now},
        "value": {
            "then": b_then.value if b_then else None,
            "now": b_now.value if b_now else None,
            "change_as": (b_now or b_then).change_as if (b_now or b_then) else "relative",
        },
        "segments": segments,
    }


def _value(x: float | None, change_as: str) -> str:
    """The same rule as the report's values (agent/report.py)."""
    if x is None:
        return "n/a"
    if change_as == "points":
        return f"{x:.1%}"
    return f"{x:,.0f}" if abs(x) >= 100 or x == int(x) else f"{x:,.1f}"


def _cause(c: str | None) -> str:
    return c.replace("_", " ") if c else "no answer"


def _named(p: dict | None) -> str:
    return f"{p['dimension']} {p['segment']}" if p else "none"


def changed_text(d: dict) -> str:
    """The block as plain sentences."""
    then, now = d["then_day"], d["now_day"]

    def both(label: str, a: str, b: str) -> str:
        return f"{label}: {a} on {then}; {b} on {now}."

    v = d["value"]
    lines = [
        both("Cause type", _cause(d["cause_type"]["then"]), _cause(d["cause_type"]["now"])),
        both("Named segment", _named(d["pair"]["then"]), _named(d["pair"]["now"])),
        both("Value", _value(v["then"], v["change_as"]), _value(v["now"], v["change_as"])),
    ]
    s = d["segments"]
    if s is None:
        lines.append("Segments: no segment was named on either day.")
    else:
        verb = "is" if s["outside_now"] == 1 else "are"
        lines.append(
            f"Segments: {s['outside_then']} of {s['segments_then']} {s['dimension']} segments "
            f"were outside their usual range on {then}; "
            f"{s['outside_now']} of {s['segments']} {verb} now."
        )
    return "\n".join(lines)
