"""Do two eval reports hold the same scores? (D-080)

    uv run python -m scripts.same_scores evals/results/A.md evals/results/B.md

Every Markdown table of A is looked up in B by its columns, and compared row by row and cell
by cell. The latency columns are left out (a replayed run is faster). Prints each cell that
differs; exits 0 when none does, 1 otherwise.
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


def differences(a: str, b: str) -> list[str]:
    found = []
    rest = tables(b)
    for header, rows in tables(a):
        match = next((t for t in rest if t[0] == header), None)
        if match is None:
            found.append(f"no table with columns: {' | '.join(header)}")
            continue
        rest.remove(match)
        if len(rows) != len(match[1]):
            found.append(f"{header[0]} table: {len(rows)} rows against {len(match[1])}")
        for n, row in enumerate(rows):
            other = match[1][n] if n < len(match[1]) else None
            if other is None:
                found.append(f"missing row: {' | '.join(row)}")
                continue
            for name, x, y in zip(header, row, other, strict=True):
                if not name.startswith("latency") and x != y:
                    found.append(f"{row[0]}, {name}: {x} against {y}")
    return found


def main(argv: list[str]) -> int:
    a, b = (Path(p).read_text(encoding="utf-8") for p in argv)
    found = differences(a, b)
    for line in found:
        print(line)
    print(f"{len(found)} difference(s)" if found else "same scores")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
