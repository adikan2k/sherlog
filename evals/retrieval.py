"""The retrieval eval (decision D-068): does search_docs find the right document?

Thirty hand-written queries (evals/retrieval_queries.yaml), each asked on a Monday with
the documents that should come back. Scored: recall@5 over the queries that have an
answer; how often a stale document outranks a current relevant one; and whether any hit
comes from after the week (a leak; the index hides those, so this checks it).
"""

from datetime import date, timedelta
from pathlib import Path

import yaml
from pydantic import BaseModel

from agent.paths import repo_root
from agent.retrieve import Hit, search

QUERIES = repo_root() / "evals" / "retrieval_queries.yaml"


class RetrievalQuery(BaseModel):
    query: str
    as_of: date
    relevant: list[str]


def load_queries(path: Path = QUERIES) -> list[RetrievalQuery]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [RetrievalQuery.model_validate(q) for q in data["queries"]]


def recall_at_k(hits: list[Hit], relevant: list[str], k: int = 5) -> float | None:
    """The share of relevant documents in the top k; None when there is nothing to find."""
    if not relevant:
        return None
    top = {h.doc_id for h in hits[:k]}
    return sum(r in top for r in relevant) / len(relevant)


def stale_pick(hits: list[Hit], relevant: list[str]) -> bool:
    """A stale document ranked above the first current relevant one."""
    for h in hits:
        if h.doc_id in relevant and not h.stale:
            return False
        if h.stale and h.doc_id not in relevant:
            return True
    return False


def leaks(hits: list[Hit], week: date) -> list[str]:
    """Hits that came into force after the week's Sunday."""
    end = week + timedelta(days=6)
    return [h.doc_id for h in hits if h.valid_from is not None and h.valid_from > end]


def run(index: Path, queries: list[RetrievalQuery], k: int = 5) -> str:
    """A Markdown report: one line per query, then the totals."""
    lines = [
        "| query | as of | recall@5 | stale pick | leak | top hits |",
        "|---|---|---|---|---|---|",
    ]
    recalls, stale, leaked = [], 0, 0
    for q in queries:
        hits = search(index, q.query, as_of=q.as_of, k=k)
        r = recall_at_k(hits, q.relevant, k)
        s, bad = stale_pick(hits, q.relevant), leaks(hits, q.as_of)
        recalls += [r] if r is not None else []
        stale, leaked = stale + (s and bool(q.relevant)), leaked + bool(bad)
        top = ", ".join(h.doc_id + (" (stale)" if h.stale else "") for h in hits[:3])
        lines.append(
            f"| {q.query} | {q.as_of} | {'-' if r is None else f'{r:.2f}'} | "
            f"{'yes' if s else 'no'} | {', '.join(bad) or 'no'} | {top} |"
        )
    answered = [q for q in queries if q.relevant]
    lines += [
        "",
        (
            f"Recall@{k}: {sum(recalls) / len(recalls):.2f} over {len(answered)} queries with "
            f"an answer; stale picks: {stale} of {len(answered)}; leaks: {leaked} of "
            f"{len(queries)}."
        ),
    ]
    return "\n".join(lines) + "\n"
