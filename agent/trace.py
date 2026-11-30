"""A JSONL trace per run: one line per step, with its time, tokens and cost (D-033).

Enough to see where an investigation spent its time and money, and to replay it in
tests. Langfuse or Phoenix can come later if this stops being enough.
"""

import json
from pathlib import Path


class Tracer:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, node: str, ms: float, usage, summary: dict) -> None:
        line = {
            "node": node,
            "ms": round(ms, 3),
            "usage": usage.model_dump() if usage is not None else None,
            "summary": summary,
        }
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, default=str) + "\n")
