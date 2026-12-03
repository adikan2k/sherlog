"""Do two eval reports hold the same scores? (D-080)

    uv run python -m scripts.same_scores evals/results/A.md evals/results/B.md

Every Markdown table of A is looked up in B by its columns, and each of its rows must be in B's
table, whatever the order. The latency columns are left out (a replayed run is faster). Prints
each cell that differs and any row only B holds; exits 0 when A's rows are all in B, 1
otherwise.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    """(header, rows) of each Markdown table in a report."""
    out, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("|--"):
            header, rows, i = _cells(lines[i]), [], i + 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            out.append((header, rows))
        else:
            i += 1
    return out


def differences(a: str, b: str) -> tuple[list[str], list[str]]:
    """(what A holds that B does not, rows only B holds). Rows are matched by content, not
    position: a newer report may print more rows, and those are named rather than hidden."""
    found, extra = [], []
    rest = tables(b)
    for header, rows in tables(a):
        match = next((t for t in rest if t[0] == header), None)
        if match is None:
            found.append(f"no table with columns: {' | '.join(header)}")
            continue
        rest.remove(match)
        keep = [n for n, name in enumerate(header) if not name.startswith("latency")]
        left = [[row[n] for n in keep] for row in match[1]]
        unmatched = []
        for row in ([r[n] for n in keep] for r in rows):
            if row in left:
                left.remove(row)
            else:
                unmatched.append(row)
        for row in unmatched:
            # the row it most resembles among those left: same leading cells
            close = max(left, key=lambda o: _leading(row, o), default=None)
            if close is None or _leading(row, close) == 0:
                found.append(f"missing row: {' | '.join(row)}")
                continue
            left.remove(close)
            names = [header[n] for n in keep]
            where = " | ".join(row[: _leading(row, close)])
            found += [
                f"{where}, {name}: {x} against {y}"
                for name, x, y in zip(names, row, close, strict=True)
                if x != y
            ]
        extra += [" | ".join(row) for row in left]
    return found, extra


def _leading(a: list[str], b: list[str]) -> int:
    """How many cells two rows share from the left."""
    n = 0
    while n < len(a) and a[n] == b[n]:
        n += 1
    return n


def main(argv: list[str]) -> int:
    a, b = (Path(p).read_text(encoding="utf-8") for p in argv)
    found, extra = differences(a, b)
    for line in found:
        print(line)
    for line in extra:
        print(f"only in the second: {line}")
    print(f"{len(found)} difference(s)" if found else "same scores")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
