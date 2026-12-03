"""Keyword retrieval over the document corpus (decision D-056; DESIGN-WEEK3 4.2).

An SQLite FTS5 index (built into Python) over each document's title and body, written
into a world's context folder when the context is built. A search looks at the alert
week: a document written or in force only after that week is not shown (no hindsight);
one whose validity ended before it is shown, flagged stale and ranked after the current
ones. Query words are quoted one by one, so FTS5's own syntax is never interpreted.
"""

import re
import sqlite3
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from agent.corpus import Doc
from agent.period import WEEKLY, Period

INDEX_FILE = "docs.sqlite"
SNIPPET_TOKENS = 40


class Hit(BaseModel):
    doc_id: str
    title: str
    kind: str
    valid_from: date | None
    valid_to: date | None
    stale: bool  # its validity ended before the alert week
    snippet: str
    score: float  # BM25, higher is better


def build_index(docs: list[Doc], path: Path) -> None:
    """Write a fresh index of `docs` to `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as con:
        con.execute(
            "CREATE TABLE docs (id TEXT PRIMARY KEY, kind TEXT, title TEXT, "
            "valid_from TEXT, valid_to TEXT, published TEXT)"
        )
        con.execute(
            "CREATE VIRTUAL TABLE docs_fts USING fts5(id UNINDEXED, title, body, "
            "tokenize='porter unicode61')"
        )
        for d in docs:
            con.execute(
                "INSERT INTO docs VALUES (?, ?, ?, ?, ?, ?)",
                (
                    d.id,
                    d.kind,
                    d.title,
                    d.valid_from and d.valid_from.isoformat(),
                    d.valid_to and d.valid_to.isoformat(),
                    (d.published or d.valid_from) and (d.published or d.valid_from).isoformat(),
                ),
            )
            con.execute("INSERT INTO docs_fts VALUES (?, ?, ?)", (d.id, d.title, d.body))
    con.close()


def fts_query(query: str) -> str:
    """Each word quoted, joined with OR: FTS5 syntax in the query is just words (D-056)."""
    from agent.tools import ToolError  # tools imports this module

    words = re.findall(r"\w+", query)
    if not words:
        raise ToolError("give some words to search for")
    return " OR ".join(f'"{w}"' for w in words)


def search(path: Path, query: str, as_of: date, k: int = 5, period: Period = WEEKLY) -> list[Hit]:
    """The k best documents for the alert week starting on `as_of`: current ones first,
    then stale ones, each group in BM25 order; nothing written after the week, and nothing
    published after it (D-082)."""
    match = fts_query(query)
    week_end = period.end(as_of).isoformat()
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        columns = {r[1] for r in con.execute("PRAGMA table_info(docs)")}
        # an index written before D-082 has no published dates: valid_from decides, as then
        public = "d.published" if "published" in columns else "d.valid_from"
        rows = con.execute(
            "SELECT d.id, d.title, d.kind, d.valid_from, d.valid_to, "
            f"snippet(docs_fts, 2, '', '', ' ... ', {SNIPPET_TOKENS}), bm25(docs_fts) "
            "FROM docs_fts JOIN docs d ON d.id = docs_fts.id "
            f"WHERE docs_fts MATCH ? AND ({public} IS NULL OR {public} <= ?)",
            (match, week_end),
        ).fetchall()
    finally:
        con.close()
    hits = [
        Hit(
            doc_id=r[0],
            title=r[1],
            kind=r[2],
            valid_from=r[3],
            valid_to=r[4],
            stale=r[4] is not None and r[4] < as_of.isoformat(),
            snippet=r[5],
            score=-r[6],
        )
        for r in rows
    ]
    hits.sort(key=lambda h: (h.stale, -h.score, h.doc_id))
    return hits[:k]
