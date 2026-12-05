"""Write the website's data files (D-078): site/data/replays.json, scoreboard.json and
failures.json. This is the only place the site's numbers come from: a saved run file and its
trace, the committed result reports, docs/FAILURES.md, the event calendar, and the weekly
series computed by Sherlog's own code over the Olist database (opened read-only).

    uv run python -m scripts.export_site_data

Every line of text the replay shows is written here by code from recorded fields. The
model's own rule-out notes are never copied: they can hold numbers the model typed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import sqlglot
import yaml

from agent.config import DatasetConfig, load_config
from agent.context import open_context
from agent.graph import _message
from agent.metrics import week_of, weekly_series
from agent.paths import base_db, context_src_dir, data_dir, repo_root
from agent.record import Investigation
from agent.report import VERDICTS
from agent.runner import run_b1
from agent.stats import BASELINE_WEEKS, HISTORY_MAX
from agent.summary import cause_ids
from evals.cli import _build
from evals.recipes import load_case
from evals.score import score_case
from scripts.free_sql_v2 import READINGS

SPLIT = "dev"  # every story is a development case: thresholds were tuned on this split
DATASET = "olist"


@dataclass(frozen=True)
class Story:
    slug: str
    case: str
    name: str
    event_id: str | None = None  # a real event's entry in the calendar; None when planted


# The four stories the site replays, in the order the switcher shows them (D-081).
STORIES = [
    Story("strike", "real-002", "A truckers' strike", "truckers_strike_2018"),
    Story("promotion", "dev-076", "A promotion ended"),
    Story("unit-jump", "dev-018", "A unit jump"),
    Story("currency", "dev-026", "A currency switch"),
]
CASES = repo_root() / "evals" / "cases" / SPLIT
TIMES = 2.0  # a rise of 200% or more is shown as "n times" instead of a percentage
WEEKS_BEFORE = HISTORY_MAX  # the weeks the normal band is learned from
WEEKS_AFTER = 4
# D-059: the agent had to beat B1+ on held-out cause type by this margin. It is not in any
# result file, so it is held here with its source named.
TARGET_CAUSE_TYPE = 0.15

RESULTS = repo_root() / "evals" / "results"
HELDOUT = RESULTS / "heldout_olist.md"
COLUMNS = RESULTS / "heldout_olist_columns.md"
CASCADE = RESULTS / "heldout_olist_cascade.md"
TRANSFER = RESULTS / "transfer_online_retail.md"
V2 = RESULTS / "v2_olist.md"  # D-086
V2_EXTRA = RESULTS / "v2_olist_extra.md"  # scripts/v2_extra.py: the split and F-029's recount
# D-086: the agent had to beat B1+ on v2 owner by this margin, its interval above 0.
TARGET_V2_OWNER = 0.10
V2_ROWS = ("agent", "cascade", "b1plus", "b0")
V2_FREE_SQL = RESULTS / "v2_free_sql.md"  # D-088: the plain SQL agent, one run on v2
V3 = RESULTS / "v3_olist_wide.md"  # D-091: who picks the columns to scan, run once
TARGET_V3_LEAD = 0.10  # D-091: the pick had to beat the scan on where top 1 by this much
# the v3 rows, in the order the scoreboard shows them, in plain words (D-085)
V3_ROWS = {
    "b1plus_scan": (
        "Rules, every usable column",
        "code profiles the table and scans every column worth cutting by",
    ),
    "b1plus_pick": (
        "Rules, the model's columns",
        "the model picks up to six columns per alert; the same rules scan them",
    ),
    "b1plus": ("Rules, hand-picked columns", "the five columns a person wrote down"),
    "agent_pick": (
        "Sherlog, the model's columns",
        "the full agent on the model's pick, once per case; reported, not part of the test",
    ),
}
V4 = RESULTS / "v4_olist.md"  # D-092: the confidence number, D-087's blind test, run once
V4_SCORES = RESULTS / "v4_olist_scores_armA.jsonl"
FAILURES = repo_root() / "docs" / "FAILURES.md"
LICENSES = repo_root() / "LICENSE-DATA.md"

# The scoreboard's rows, in the README's order and words.
# Plain names on the site (D-085); the reports keep their short codes (B1+, B0).
ROWS = {
    "agent": ("Sherlog", "the model plans and explains; code decides"),
    "cascade": ("Rules first, then Sherlog", "the model only when the rules cannot name a cause"),
    "b1plus": ("Rules only", "Sherlog's statistics and rules, no model"),
    "b1plus_lead": (
        "Rules only, lower bar",
        "rules only, with Sherlog's lower bar for naming a segment",
    ),
    "b0": ("Single prompt", "one model call over a weekly table"),
    "adtributor": ("Adtributor", "a classic root-cause method from the research literature"),
}
# rows run on v2 only (D-088): not on the held-out cases, so not in ROWS
V2_ONLY = {
    "free_sql": (
        "Plain SQL agent",
        "a model with read-only SQL and the same notes, and no other structure",
    ),
}
WRONG_NUMBER = {"pipeline_data_bug", "dashboard_logic_bug"}


def number_is(cause_type: str | None) -> str:
    """What the verdict says about the number itself: wrong, redefined or right."""
    if cause_type in WRONG_NUMBER:
        return "wrong"
    return "redefined" if cause_type == "definition_change" else "right"


@contextmanager
def _reading(path: Path) -> Iterator[None]:
    """Any error while reading or parsing `path` stops the export with exit code 2 and one
    line naming the file, not a traceback or a half-written site."""
    try:
        yield
    except SystemExit:
        raise
    except Exception as err:  # every parse error is reported the same way
        print(f"{path}: {type(err).__name__}: {err}", file=sys.stderr)
        raise SystemExit(2) from err


def _read_json(path: Path):
    with _reading(path):
        return json.loads(path.read_text(encoding="utf-8"))


def _table(path: Path, header: str) -> list[dict]:
    with _reading(path):
        return parse_md_table(path.read_text(encoding="utf-8"), header)


# ---------------------------------------------------------------- the replay


def _type_name(cause_type: str | None) -> str:
    """'external event -- the number is right ...' -> 'External event'."""
    name = VERDICTS[cause_type].split(" -- ")[0]
    return name[:1].upper() + name[1:]


def _put_back(h: dict, evidence: dict) -> dict | None:
    """The first put-it-back test (agent.restore) a hypothesis cites: code's own result."""
    for ev_id in h.get("cites") or []:
        ev = evidence.get(ev_id) or {}
        if ev.get("function") == "agent.restore.restore" and ev.get("result"):
            return ev["result"]
    return None


def _title(h: dict, inv: dict, causes: dict[str, str]) -> str:
    ct = h["cause_type"]
    if ct == "no_real_change":
        return "No real change"
    if h.get("source"):
        change = next((c for c in inv.get("changes", []) if c["id"] == h["source"]), None)
        if change:
            return f"{_type_name(ct)}: {change['summary']} ({change['id']}, simulated change log)"
    # "unknown" is the eval's id for a change with no document: its wording is not a cause
    if h.get("cause_id") != "unknown" and h.get("cause_id") in causes:
        return f"{_type_name(ct)}: {causes[h['cause_id']]}"
    if h.get("pairs"):
        where = ", ".join(f"{p['dimension']} = {p['segment']}" for p in h["pairs"])
        return f"{_type_name(ct)}: {where}"
    return f"{_type_name(ct)}: {h['object']}" if h.get("object") else _type_name(ct)


_VERDICT_WORDS = {
    "explains": "explains it",
    "explains_part": "explains part",
    "does_not_explain": "does not explain it",
}


def put_back_reason(test: dict, metric: str) -> str:
    """Code's put-it-back result in words, with code's own verdict: how much of the metric the
    segments hold, where the total lands with them put back, and, for a partial
    explanation, how far the rest of the business moved too."""
    if test.get("verdict") == "cannot_run" or test.get("restored_change") is None:
        return f"code could not run the put-back test: {test.get('reason') or 'no result'}"
    share = test.get("share")
    digits = 1 if share is not None and share < 0.01 else 0
    held = (
        f"segments that usually hold {share:.{digits}%} of {metric}"
        if share is not None
        else "the segments"
    )
    text = (
        f"putting back {held} at their usual level gives {test['restored_change']:+.1%} "
        f"against the baseline; code's verdict: "
        f"{_VERDICT_WORDS.get(test['verdict'], test['verdict'])}"
    )
    rest = test.get("rest_change")
    if test["verdict"] == "explains_part" and rest is not None:
        text += f", and the rest {'fell' if rest < 0 else 'rose'} {rest:+.1%} too"
    return text


def _checks_reason(checks: list[dict], on: str = "") -> str:
    """'2 of 3 data checks on order_items failed: units and precision', or that all passed."""
    failed = list(dict.fromkeys(c["check"] for c in checks if not c.get("passed")))
    on = f" on {on}" if on else ""
    if not failed:
        return f"all {len(checks)} data checks{on} passed"
    n = sum(1 for c in checks if not c.get("passed"))
    return f"{n} of {len(checks)} data checks{on} failed: {' and '.join(failed)}"


MAX_ROWS = 12  # rows of one query shown on the site; the rest are counted, not shown
SHOWN = ("observed", "restored", "baseline", "restored_change")


def put_back_evidence(h: dict, evidence: dict) -> dict | None:
    """The put-it-back test behind a theory's reason, as it was saved (D-094): each query
    as it ran, the rows it returned and the numbers code made of them. None when the test
    was saved without its queries."""
    for ev_id in h.get("cites") or []:
        ev = evidence.get(ev_id) or {}
        if ev.get("function") != "agent.restore.restore" or not ev.get("result"):
            continue
        queries, rows = ev.get("queries") or [], ev.get("rows") or []
        if not queries or len(rows) != len(queries):
            return None
        return {
            "id": ev_id,
            "label": ev["label"],
            "function": ev["function"],
            "queries": [
                {
                    "sql": sql,
                    "columns": sqlglot.parse_one(sql, read="duckdb").named_selects,
                    "rows": got[:MAX_ROWS],
                    "more": max(0, len(got) - MAX_ROWS),
                }
                for sql, got in zip(queries, rows, strict=True)
            ],
            "result": {k: ev["result"].get(k) for k in SHOWN},
        }
    return None


def _cited(h: dict, evidence: dict, key: str) -> dict | None:
    """The first result holding `key` among the evidence a hypothesis cites."""
    for ev_id in h.get("cites") or []:
        result = (evidence.get(ev_id) or {}).get("result")
        if isinstance(result, dict) and result.get(key):
            return result
    return None


def _reason(h: dict, inv: dict, evidence: dict) -> str:
    """Why a theory stands or fell, from code's own evidence; never the model's note."""
    ct = h["cause_type"]
    if ct == "pipeline_data_bug" and (found := _cited(h, evidence, "checks")):
        return _checks_reason(found["checks"], h.get("object") or "")
    if ct == "definition_change" and (found := _cited(h, evidence, "versions")):
        new = found["versions"][-1]
        return f"version {new['version']} of {found['metric']} took effect on {new['valid_from']}"
    test = _put_back(h, evidence)
    if test is not None:
        return put_back_reason(test, inv["alert"]["metric"])
    if ct == "no_real_change":
        b = inv["baseline"]
        moved = f"left open: the total moved {b['change']:+.1%}, "
        if b["status"] == "moved":
            return moved + "outside its normal band"
        return moved + "inside its normal band, but a segment was flagged"
    return "code's tests did not decide it"


def suspects(inv: dict, evidence: dict, causes: dict[str, str] | None = None) -> list[dict]:
    """Each theory with its state and a reason written by code: ruled out, then left open,
    then those that passed their test but are not the answer, then supported last. Within a
    state, code's two checks come before the hypotheses (the agent's, and code's own
    counter-hypotheses)."""
    causes = cause_ids() if causes is None else causes
    checks = inv["checks"]
    passed = sum(1 for c in checks if c.get("passed"))
    rec = inv["reconcile"]
    out = [
        {
            "id": "pipeline",
            "title": "A broken data pipeline",
            "by": "code",
            "kind": "check",
            "state": "struck" if passed == len(checks) else "supported",
            "reason": _checks_reason(checks),
            "evidence": None,
        },
        {
            "id": "dashboard",
            "title": "A dashboard change",
            "by": "code",
            "kind": "check",
            "state": "supported" if rec.get("mismatch") else "struck",
            "reason": f"the {rec['dashboard']} dashboard "
            + ("does not match" if rec.get("mismatch") else "matches")
            + " the metric's official definition",
            "evidence": None,
        },
    ]
    answer = (inv.get("answer") or {}).get("cause_type")

    def state(h: dict) -> str:
        if h["label"] == "supported":
            # more than one theory can pass its test: only the answer's kind is the answer
            return "supported" if answer in (None, h["cause_type"]) else "passed"
        return "struck" if h["label"] == "ruled_out" else "open"

    for h in inv["hypotheses"]:
        out.append(
            {
                "id": h["id"],
                "title": _title(h, inv, causes),
                # agent/verify.py names its own counter-hypotheses c1, c2, ...
                "by": "code" if h["id"].startswith("c") else "agent",
                "kind": "hypothesis",
                "state": state(h),
                "reason": _reason(h, inv, evidence),
                "evidence": put_back_evidence(h, evidence),
            }
        )
    order = {"struck": 0, "open": 1, "passed": 2, "supported": 3}
    return sorted(out, key=lambda x: order[x["state"]])


def _stage_text(node: str, inv: dict, line: dict, before: int) -> str:
    b, alert = inv["baseline"], inv["alert"]
    checks = inv["checks"]
    summary = line.get("summary") or {}
    rerun = (inv.get("adjudication") or {}).get("rerun") or {}
    texts = {
        "baseline": lambda: (
            f"{alert['metric']}, week of {alert['week_start']}: {b['value']:,.0f} against a "
            f"baseline of {b['baseline']:,.0f}, {b['change']:+.1%}"
        ),
        "changes": lambda: (
            f"read the change log: {len(inv.get('changes', []))} entries near the week"
        ),
        "validate": lambda: (
            f"ran {len(checks)} data checks: {sum(1 for c in checks if c.get('passed'))} passed"
        ),
        "reconcile": lambda: (
            f"compared the {inv['reconcile']['dashboard']} dashboard with the official definition: "
            + ("they differ" if inv["reconcile"].get("mismatch") else "they match")
        ),
        "scan": lambda: (
            f"scanned {len(inv['scan']['findings'])} segments: "
            f"{sum(1 for f in inv['scan']['findings'] if f.get('flagged'))} moved outside their bands"
        ),
        "attribute": lambda: "split the change across every dimension",
        "classify": lambda: "the rules looked for a known cause",
        "route": lambda: "looked up the owner in the owners file",
        "answer": lambda: "wrote the rules' first answer",
        "hypothesize": lambda: f"the agent proposed {summary.get('hypotheses', 0)} hypotheses",
        "test_loop": lambda: (
            f"the agent tested them with tools: {summary.get('tool_calls', 0)} calls"
        ),
        "verify": lambda: (
            f"code tested the theories and added {summary.get('hypotheses', 0) - before} of its own"
        ),
        # agent/adjudicate.py re-runs only the evidence a supported hypothesis cites
        "adjudicate": lambda: (
            "re-ran every query the supported cause cites: "
            f"{sum(1 for v in rerun.values() if v)} of {len(rerun)} gave the same result"
        ),
        "classify_agent": lambda: (
            f"classified the cause: {_type_name(inv['answer']['cause_type'])}"
            if inv.get("answer")
            else "classified the cause"
        ),
        "draft": lambda: "drafted the report",
        "approve": lambda: "waiting for a person to approve",
    }
    return texts[node]() if node in texts else node


def _call_text(call: dict, evidence: dict) -> str:
    label = (evidence.get(call.get("evidence_id")) or {}).get("label")
    return f"{call['tool']}: {label}" if label else call["tool"]


def log_lines(inv: dict, trace: list[dict]) -> list[dict]:
    """One line per stage in trace order with its recorded duration; under the test loop and
    the verify stage, one line per tool call made there. Ends at the approval pause: what the
    deliver step writes is shown by the page's approve button, not as a log line."""
    evidence = inv.get("evidence") or {}
    calls = inv.get("tool_calls") or []
    out: list[dict] = []
    before = 0  # hypotheses known before this stage
    for line in trace:
        node = line["node"]
        text = _stage_text(node, inv, line, before)
        before = (line.get("summary") or {}).get("hypotheses", before)
        out.append({"kind": "stage", "text": text, "ms": line["ms"]})
        phase = {"test_loop": "loop", "verify": "verify"}.get(node)
        if phase:
            for call in calls:
                if call.get("phase") == phase:
                    out.append({"kind": "call", "text": _call_text(call, evidence), "ms": None})
        if node == "test_loop":
            # the hypotheses that existed when the loop ended; the ones ruled out there
            known = inv["hypotheses"][: (line.get("summary") or {}).get("hypotheses", 0)]
            for h in known:
                if h["label"] == "ruled_out":
                    out.append(
                        {
                            "kind": "note",
                            "text": f"the agent ruled out {h['id']} during the test loop",
                            "ms": None,
                        }
                    )
        if node == "approve":
            break
    return out


def weekly_window(
    con: duckdb.DuckDBPyConnection,
    config: DatasetConfig,
    metric: str,
    week: date,
    before: int,
    after: int,
) -> list[dict]:
    """The metric for `before` weeks before `week` to `after` weeks after, clipped to the weeks
    the data covers, computed by agent.metrics.weekly_series."""
    m = config.metrics[metric]
    first_day, last_day = con.execute(
        f"SELECT MIN({m.date_column}), MAX({m.date_column}) FROM {m.source}"
    ).fetchone()
    first = max(week - timedelta(weeks=before), week_of(_as_date(first_day)))
    last = min(week + timedelta(weeks=after), week_of(_as_date(last_day)))
    series, _ = weekly_series(con, m, first, last)
    return [
        {"week": w.isoformat(), "value": None if v.value is None else float(v.value)}
        for w, v in sorted(series.items())
    ]


def _as_date(x) -> date:
    return x.date() if hasattr(x, "date") and callable(x.date) else x


# ------------------------------------------------------------- the reports


def parse_md_table(text: str, header_first_cell: str) -> list[dict]:
    """The first Markdown table whose header row starts with `header_first_cell` (matched
    against the header's cells joined by ' | ', so 'row | triage' picks the triage table),
    as one dict per body row keyed by the header's cells."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line.startswith("|"):
            continue
        header = _cells(line)
        if not " | ".join(header).startswith(header_first_cell):
            continue
        rows = []
        for body in lines[i + 2 :]:
            if not body.startswith("|"):
                break
            rows.append(dict(zip(header, _cells(body), strict=True)))
        return rows
    raise ValueError(f"no table starting with {header_first_cell!r}")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


_INTERVAL = re.compile(
    r"^(?P<mean>[+-]?\d+(?:\.\d+)?) \[(?P<low>[+-]?\d+(?:\.\d+)?), (?P<high>[+-]?\d+(?:\.\d+)?)\]"
    r"(?: \((?P<n>\d+)\))?$"
)


def _interval(cell: str) -> dict | None:
    """'0.86 [0.75, 0.95]' -> {mean, low, high}; '0.96 [0.89, 1.00] (40)' adds n; 'n/a' -> None."""
    m = _INTERVAL.match(cell)
    if not m:
        return None
    out = {k: float(m[k]) for k in ("mean", "low", "high")}
    if m["n"]:
        out["n"] = int(m["n"])
    return out


def _number(cell: str) -> float | None:
    try:
        return float(cell)
    except ValueError:
        return None


FIELDS = {
    "Date": "date",
    "What broke": "what_broke",
    "How it was found": "how_found",
    "Root cause": "root_cause",
    "Fix": "fix",
    "Before / after": "before_after",
    "What it taught me": "taught",
}
_ENTRY = re.compile(r"^### (F-\d{3}) (.+)$")
_FIELD = re.compile(r"^- \*\*(.+?):\*\*\s*(.*)$")
_UPDATE = re.compile(r"^\*\*((F-\d{3}) update[^*]*?)\.?\*\*\s*(.*)$")
_NAMED = re.compile(r"^F-\d{3}(?:,\s*F-\d{3})*\s+(?:after|update)\b")


def parse_failures(text: str) -> list[dict]:
    """docs/FAILURES.md as one dict per entry, newest first. Nothing written is dropped:
    - a known field (Date, What broke, ...) is read, its written name kept as a label when
      it is qualified ("Fix tried");
    - an update, either an "**F-NNN update.**" paragraph or a "- **F-NNN after (...):**"
      bullet inside a later entry, is attached as {label, text} to every entry it names;
    - any other bullet is kept as a labelled extra on its own entry.
    A field an entry does not have is left out. The template (F-000) is skipped."""
    entries: dict[str, dict] = {}
    order: list[str] = []
    pending: list[tuple[list[str], dict]] = []
    current: dict | None = None
    # where continuation lines go: (object, key, "field" = indented lines, "para" = any line)
    sink: tuple[dict, str, str] | None = None

    for raw in text.splitlines():
        line = raw.rstrip()
        if m := _ENTRY.match(line):
            sink = None
            current = None if m[1] == "F-000" else {"id": m[1], "title": m[2].strip()}
            if current:
                entries[m[1]] = current
                order.append(m[1])
            continue
        if line.startswith("#"):
            current, sink = None, None
            continue
        if m := _UPDATE.match(line):
            item = {"label": m[1].strip(), "text": m[3].strip()}
            pending.append(([m[2]], item))
            current, sink = None, (item, "text", "para")
            continue
        if not line:
            sink = None
            continue
        if sink is not None:
            obj, key, mode = sink
            if mode == "para" or (line.startswith("  ") and line.strip()):
                sep = " " if mode == "para" else "\n"
                obj[key] = (obj.get(key, "") + sep + line.strip()).strip()
                continue
        if current is None:
            continue
        if m := _FIELD.match(line):
            name, body = m[1].strip(), m[2].strip()
            if _NAMED.match(name):
                item = {"label": name, "text": body}
                pending.append((re.findall(r"F-\d{3}", name.split(" after")[0]), item))
                sink = (item, "text", "field")
                continue
            known = next((k for k in FIELDS if name.startswith(k)), None)
            if known:
                field = FIELDS[known]
                if name != known:
                    current.setdefault("labels", {})[field] = name
                if body:
                    current[field] = body
                sink = (current, field, "field")
            else:
                extra = {"label": name, "text": body}
                current.setdefault("extras", []).append(extra)
                sink = (extra, "text", "field")
    for ids, item in pending:
        for entry_id in ids:
            if entry_id in entries:
                entries[entry_id].setdefault("updates", []).append(item)
    return [entries[k] for k in reversed(order)]


_CREDIT = re.compile(
    r"^- \*\*(.+?)\*\* — (.*?)License: (.+?)(?: \(|\.?$)", re.MULTILINE | re.DOTALL
)


def parse_credits(text: str) -> list[dict]:
    """Each dataset's name and licence from LICENSE-DATA.md, for the site's footer."""
    out = []
    for block in re.split(r"(?m)^(?=- \*\*)", text):
        if m := _CREDIT.match(block):
            licence = m[3].splitlines()[0].strip().rstrip(".")
            out.append({"name": m[1].strip(), "licence": licence.split(" (")[0]})
    return out


# ------------------------------------------------------------------- output


def _scoreboard() -> dict:
    main_rows = {r["row"]: r for r in _table(HELDOUT, "row | cases")}
    triage = {r["row"]: r for r in _table(COLUMNS, "row | triage")}
    with _reading(CASCADE):
        main_rows["cascade"] = next(
            r for r in _table(CASCADE, "row | cases") if r["row"] == "cascade"
        )
        triage["cascade"] = next(
            r for r in _table(CASCADE, "row | triage") if r["row"] == "cascade"
        )
    rows = []
    for key, (label, what) in ROWS.items():
        r = main_rows[key]
        with _reading(CASCADE if key == "cascade" else HELDOUT):
            rows.append(
                {
                    "row": key,
                    "label": label,
                    "what": what,
                    "cause": _interval(r["cause"]),
                    "where": _interval(r["where top 1"]),
                    "owner": _interval(r["owner"]),
                    "triage": _interval(triage[key]["triage: is the number wrong?"]),
                    "usd": _number(r["$ / investigation"]),
                    "validity": _interval(r["validity"]),
                    "blind": key != "cascade",
                    "source": (CASCADE if key == "cascade" else HELDOUT).name,
                }
            )
    paired = []
    for p in _table(HELDOUT, "comparison"):
        against = p["comparison"].removeprefix("agent vs ")
        with _reading(HELDOUT):
            iv = _interval(p["difference"]) or {}
        paired.append(
            {
                "against": against,
                "against_label": ROWS.get(against, (against,))[0],
                "score": p["score"],
                **iv,
                "claimable": p["claim"].startswith("yes"),
            }
        )
    with _reading(COLUMNS):
        kinds = _kinds(triage)
    transfer_rows = {r["row"]: r for r in _table(TRANSFER, "row | cases")}
    with _reading(TRANSFER):
        transfer_out = [
            {
                "row": key,
                "label": ROWS[key][0],
                "olist": _interval(main_rows[key]["cause"]),
                "transfer": _interval(transfer_rows[key]["cause"]),
            }
            for key in ROWS
            if key in transfer_rows
        ]
        transfer_cases = int(transfer_rows["agent"]["cases"])
    agent = main_rows["agent"]
    return {
        "target": {"value": TARGET_CAUSE_TYPE, "source": "docs/DECISIONS.md"},
        "cases": {"heldout": int(agent["cases"]), "transfer": transfer_cases},
        "rows": rows,
        "paired": paired,
        "kinds": kinds,
        "transfer": transfer_out,
        "latency": {
            "median_s": _number(agent["latency median s"]),
            "p95_s": _number(agent["latency p95 s"]),
            "source": HELDOUT.name,
        },
        "sources": [p.name for p in (HELDOUT, COLUMNS, CASCADE, TRANSFER)] + ["docs/DECISIONS.md"],
        "v2": _v2(),
        "v3": _v3(),
        "v4": _v4(),
    }


def _diff(cell: str) -> dict:
    """'+0.20 [+0.08, +0.34]' -> {mean, low, high}."""
    return {k: v for k, v in (_interval(cell) or {}).items() if k != "n"}


def _v2() -> dict:
    """The v2 test (D-086), from its report and the extra tables written from its scores."""
    with _reading(V2):
        main = {r["row"]: r for r in _table(V2, "row | cases")}
        kinds = {r["row"]: r for r in _table(V2, "row | triage")}
        fams = _table(V2, "family | cases")
        diff = next(
            _diff(p["difference"])
            for p in _table(V2, "comparison")
            if p["comparison"] == "agent vs b1plus" and p["score"] == "owner"
        )
        rows = [_v2_row(key, main[key], kinds[key]) for key in V2_ROWS]
        families = [
            {
                "family": f["family"].removeprefix("v2: "),
                "cases": int(f["cases"]),
                "owner": {key: _number(f[f"{key} owner"]) for key in V2_ROWS},
            }
            for f in fams
        ]
    with _reading(V2_EXTRA):
        text = V2_EXTRA.read_text(encoding="utf-8")
        split = {
            r["part"]: {"cases": int(r["cases"]), **_diff(r["difference [95% interval]"])}
            for r in parse_md_table(text, "part | cases | agent owner")
        }
        top = next(
            r for r in parse_md_table(text, "row | owner | vs b1plus") if r["row"] == "agent"
        )
        # the final review (C1): the split again, the agent counted by its report's top segment
        recount = text[text.index("## Owner split, counted by the report's top segment") :]
        split_top = {
            r["part"]: {"cases": int(r["cases"]), **_diff(r["difference [95% interval]"])}
            for r in parse_md_table(recount, "part | cases | agent owner")
        }
        # the final review (I1): misled counting only an answer that names a cause
        wrong = {r["row"]: r for r in parse_md_table(text, "row | named a wrong cause")}
    misled = {r["row"]: r["misled"]["mean"] for r in rows}
    plain_row, plain = _free_sql()
    rows.append(plain_row)
    by_family = plain.pop("families")
    for f in families:
        f["owner"]["free_sql"] = by_family.get(f["family"])
    return {
        "target": {"value": TARGET_V2_OWNER, "source": "docs/DECISIONS.md"},
        "cases": int(main["agent"]["cases"]),
        "met": diff["mean"] >= TARGET_V2_OWNER and diff["low"] > 0,
        "guard_met": misled["agent"] <= misled["b1plus"],
        "owner_diff": diff,
        "rows": rows,
        "families": families,
        "split": split,
        "split_top_segment": split_top,
        "named_wrong": {
            "agent": _number(wrong["agent"]["named a wrong cause"]),
            "b1plus": _number(wrong["b1plus"]["named a wrong cause"]),
            **_diff(wrong["agent"]["vs b1plus [95% interval]"]),
        },
        "flaw": "F-029",  # docs/FAILURES.md: the report's top segment and its owner disagree
        "by_top_segment": {
            "owner": _number(top["owner"]),
            **_diff(top["vs b1plus [95% interval]"]),
        },
        "free_sql": plain,
        "sources": [
            V2.name,
            V2_EXTRA.name,
            V2_FREE_SQL.name,
            "docs/DECISIONS.md",
            "docs/FAILURES.md",
        ],
    }


_GUARD = re.compile(r"(?P<cell>[+-]\d\.\d\d \[[+-]\d\.\d\d, [+-]\d\.\d\d\]) over (?P<n>\d+) cases")


def _bullet(text: str, start: str) -> str:
    return next(ln for ln in text.splitlines() if ln.startswith(start))


def _over(line: str) -> dict:
    """'... -0.36 [-0.53, -0.21] over 32 cases ...' -> {mean, low, high, n}."""
    m = _GUARD.search(line)
    return {**_diff(m["cell"]), "n": int(m["n"])}


def _v3() -> dict:
    """The v3 test (D-091), from its report (scripts/v3_report.py), reading first."""
    with _reading(V3):
        text = V3.read_text(encoding="utf-8")
        main = {r["row"]: r for r in parse_md_table(text, "row | cases")}
        reading = _bullet(text, "Reading (D-091): ").removeprefix("Reading (D-091): ")
        reading = reading.split(".")[0]
        hand = _bullet(text, "- Hand guard")
        quiet = re.search(
            r"b1plus_pick (?P<pick>\d\.\d\d), b1plus_scan (?P<scan>\d\.\d\d)",
            _bullet(text, "- Quiet guard"),
        )
        held = re.search(r"in (\d+) of (\d+) runs", _bullet(text, "- The picks held"))
        fell = re.search(r"in (\d+) of (\d+) runs", _bullet(text, "- The pick fell back"))
        rows = [
            {
                "row": key,
                "label": label,
                "note": note,
                "reported_only": key == "agent_pick",
                "cause": _interval(main[key]["cause"]),
                "where": _interval(main[key]["where top 1"]),
                "owner": _interval(main[key]["owner"]),
                "usd": _number(main[key]["$ / investigation"]),
            }
            for key, (label, note) in V3_ROWS.items()
            if key in main
        ]
    return {
        "reading": reading,
        "target": {"value": TARGET_V3_LEAD, "source": "docs/DECISIONS.md"},
        "cases": int(main["b1plus_scan"]["cases"]),
        "primary": _over(_bullet(text, "- Primary")),
        "hand_guard": {**_over(hand), "met": hand.rstrip(".").endswith("met")},
        "quiet_guard": {
            "pick": float(quiet["pick"]),
            "scan": float(quiet["scan"]),
            "met": float(quiet["pick"]) <= float(quiet["scan"]),
        },
        "rows": rows,
        "held": {"runs": int(held[1]), "of": int(held[2])},
        "fallbacks": {"runs": int(fell[1]), "of": int(fell[2])},
        "sources": [V3.name, "docs/DECISIONS.md"],
    }


_V4_NUM = r"([+-]?\d+\.\d+)"
_V4_CI = re.compile(rf"{_V4_NUM} \[{_V4_NUM}, {_V4_NUM}\]")


def _ci3(line: str) -> dict:
    m = _V4_CI.search(line)
    return {"mean": float(m[1]), "low": float(m[2]), "high": float(m[3])}


def _v4_arm(block: str) -> dict:
    guard = _bullet(block, "- Guard")
    ece = re.search(r"\): (\d\.\d+), (met|failed)", guard)
    under = re.search(
        r": (\d+) of (\d+) runs; the rest are right (\d\.\d+) of the time, "
        r"those under it (\d\.\d+)\.",
        _bullet(block, "Under "),
    )
    reliability = [
        {"p": float(r["mean p"]), "right": float(r["share right"]), "runs": int(r["runs"])}
        for r in parse_md_table(block, "mean p | share right")
    ]
    return {
        "primary": _ci3(_bullet(block, "- Primary")),
        "ece": float(ece[1]),
        "guard_met": ece[2] == "met",
        "under": {
            "runs": int(under[1]),
            "of": int(under[2]),
            "rest_right": float(under[3]),
            "under_right": float(under[4]),
        },
        "reliability": reliability,
    }


def _v4() -> dict:
    """The v4 test (D-092), from its report (scripts/v4_report.py) and arm A's scores."""
    from agent.calibrate import INCONCLUSIVE
    from evals.generate import QUIET_TEMPLATES
    from scripts.v4_report import GUARD

    with _reading(V4):
        text = V4.read_text(encoding="utf-8")
        reading = _bullet(text, "Reading (D-092): ").removeprefix("Reading (D-092): ")
        both = next((ln for ln in text.splitlines() if ln.startswith("Both kept")), "")
        arm_a, arm_b = text.split("## The number on arm B")
        arm_a = arm_a.split("## The number on arm A")[1]
        arm_b = arm_b.split("## Quiet weeks")[0]
        quiet = {
            r["row"]: _ci3(r["false-alarm rate [95% interval]"])
            for r in parse_md_table(text, "row | false-alarm rate")
        }
        d087 = re.search(
            r"Paired runs: (\d+); wrong to right: (\d+); right to wrong: (\d+)\.",
            _bullet(text, "- Paired runs"),
        )
        verdict = _bullet(text, "D-087 (its own rule): ")
    with _reading(V4_SCORES):
        scores = [
            json.loads(ln)
            for ln in V4_SCORES.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
    shown = reading == "The number beats the levels." and (
        not both or both.rstrip(".").endswith("the number is shown")
    )
    return {
        "reading": reading,
        "shown": shown,
        "cases": len({s["case_id"] for s in scores}),
        "quiet_cases": len({s["case_id"] for s in scores if s["template"] in QUIET_TEMPLATES}),
        "guard": GUARD,
        "threshold": INCONCLUSIVE,
        "arms": {"a": _v4_arm(arm_a), "b": _v4_arm(arm_b)},
        "d087": {
            "kept": "keep D-087" in verdict,
            "gained": int(d087[2]),
            "lost": int(d087[3]),
            "paired": int(d087[1]),
        },
        "quiet": quiet,
        "sources": [V4.name, "docs/DECISIONS.md"],
    }


def _v2_row(key: str, main: dict, kinds: dict) -> dict:
    return {
        "row": key,
        "label": {**ROWS, **V2_ONLY}[key][0],
        "cause": _interval(main["cause"]),
        "where": _interval(main["where top 1"]),
        "owner": _interval(main["owner"]),
        "misled": _interval(kinds["misled by the note"]),
        "earned": _interval(kinds["earned: right and proven"]),
        "lucky": _interval(kinds["lucky guesses (of right answers)"]),
        "usd": _number(main["$ / investigation"]),
    }


def _free_sql() -> tuple[dict, dict]:
    """The plain SQL agent's v2 row, and its comparison with the agent under D-088's
    reading, from its report (scripts/free_sql_v2.py)."""
    with _reading(V2_FREE_SQL):
        text = V2_FREE_SQL.read_text(encoding="utf-8")
        main = {r["row"]: r for r in parse_md_table(text, "row | cases")}["free_sql"]
        kinds = {r["row"]: r for r in parse_md_table(text, "row | triage")}["free_sql"]
        pairs = {
            r["score"]: _diff(r["difference"])
            for r in parse_md_table(text, "comparison")
            if r["comparison"] == "free_sql vs agent"
        }
        wrong = {r["row"]: r for r in parse_md_table(text, "row | named a wrong cause")}
        fams = {
            f["family"].removeprefix("v2: "): _number(f["free_sql owner"])
            for f in parse_md_table(text, "family | cases")
        }
        line = next(ln for ln in text.splitlines() if ln.startswith("Reading (D-088): "))
        verdict = next(k for k, v in READINGS.items() if line.startswith(f"Reading (D-088): {v}"))
    plain = {
        "reading": verdict,
        "vs_agent": {"where": pairs["where top 1"], "owner": pairs["owner"]},
        "named_wrong": {
            row: _number(wrong[row]["named a wrong cause"])
            for row in ("free_sql", "agent", "b1plus")
        },
        "validity": (_interval(main["validity"]) or {}).get("mean"),
        "families": fams,
    }
    return _v2_row("free_sql", main, kinds), plain


def _kinds(triage: dict) -> list[dict]:
    return [
        {
            "row": key,
            "label": ROWS[key][0],
            "triage": _interval(t["triage: is the number wrong?"]),
            "false_alarms": _interval(t["false alarms"]),
            "missed_changes": _interval(t["missed changes"]),
            "bug_as_business": _interval(t["bug as business"]),
            "business_as_bug": _interval(t["business as bug"]),
        }
        for key, t in triage.items()
        if key in ROWS
    ]


def _relative(p: Path) -> str:
    for root in (data_dir(), repo_root()):
        try:
            return p.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
    return p.name


def fully_right(runs: dict[str, list[tuple]]) -> set[str]:
    """The cases whose every run, given as (score, confidence), named the right cause, place
    and owner with high confidence: what a story must be to be replayed (D-081)."""
    return {
        case
        for case, scored in runs.items()
        if all(
            s.cause_type_ok and s.where_top1 and s.owner_ok and confidence == "high"
            for s, confidence in scored
        )
    }


def _scored_runs(runs_dir: Path, n: int) -> dict[str, list[tuple]]:
    """Every development case's saved runs, scored again by the eval's own scorer."""
    out = {}
    for path in sorted(CASES.glob("*.yaml")):
        with _reading(path):
            case = load_case(path)
        if case.dataset != DATASET:
            continue
        out[case.id] = []
        for k in range(n):
            run = runs_dir / f"{case.id}_agent_r{k}.json"
            with _reading(run):
                inv = Investigation.model_validate_json(run.read_text(encoding="utf-8"))
                out[case.id].append((score_case(case, inv), inv.answer.confidence))
    return out


def check_chosen(stories: list[Story], right: set[str]) -> None:
    """The page says its stories come from the fully right cases, so they must (D-081)."""
    wrong = [s.case for s in stories if s.case not in right]
    if wrong:
        print(
            f"not right with high confidence in every run, so not a story: {', '.join(wrong)}",
            file=sys.stderr,
        )
        raise SystemExit(2)


def _event(story: Story) -> dict | None:
    if story.event_id is None:
        return None
    events_file = context_src_dir(DATASET) / "events.yaml"
    with _reading(events_file):
        events = yaml.safe_load(events_file.read_text("utf-8"))
        event = next(e for e in events["events"] if e["id"] == story.event_id)
    return {"name": event["name"], "start": str(event["start"]), "source": event["source"]}


# D-089: the stages the rules alone run (agent/runner.py STAGES), in a story's own trace
RULE_STAGES = (
    "baseline",
    "changes",
    "validate",
    "reconcile",
    "scan",
    "attribute",
    "classify",
    "route",
    "answer",
)


def rules_answer(inv: Investigation) -> dict:
    """What the rules alone said: cause type, its name, first segment and first owner."""
    a = inv.answer
    cause = a.cause_type if a else None
    pair = a.pairs[0] if a and a.pairs else None
    return {
        "cause_type": cause,
        "label": _type_name(cause) if cause else "No cause named",
        "segment": f"{pair.dimension} = {pair.segment}" if pair else None,
        "owner": a.owners[0] if a and a.owners else None,
    }


# A live model call that writes output cannot return this fast. Traces written before D-090
# never recorded the cache flag (every line said "cached": false), so this is how such a
# trace's replayed stages are recognised (final review of D-089). A recorded flag wins.
LIVE_CALL_MIN_MS = 1000


def _replayed(line: dict) -> bool:
    """True when this stage's model replies were not live calls."""
    usage = line.get("usage") or {}
    if usage.get("cached"):
        return True
    return usage.get("output_tokens", 0) > 0 and (line.get("ms") or 0) < LIVE_CALL_MIN_MS


def trace_seconds(trace: list[dict], nodes: tuple[str, ...] | None = None) -> float | None:
    """Seconds spent in a saved trace up to the approval pause: in the stages named, or in
    the whole log. None when a stage or its time is missing, or, for the whole log, when a
    model reply came from the disk cache (its time is then not real)."""
    lines = []
    for line in trace:
        lines.append(line)
        if line["node"] == "approve":
            break
    if nodes is not None:
        lines = [x for x in lines if x["node"] in nodes]
        if {x["node"] for x in lines} != set(nodes):
            return None
    elif any(_replayed(x) for x in lines):
        return None
    if any(x.get("ms") is None for x in lines):
        return None
    return sum(x["ms"] for x in lines) / 1000


def agreement_kind(
    rules_cause: str | None, rules_owner: str | None, cause: str | None, owner: str | None
) -> str:
    """Agrees, overrules or no answer (Sherlog abstained): decided in code (D-089)."""
    if cause is None:
        return "no answer"
    return "agrees" if (rules_cause, rules_owner) == (cause, owner) else "overrules"


def agreement(rules: dict, verdict: dict) -> dict:
    """Whether Sherlog's verdict agrees with the rules' answer, and what changed if not."""
    owner = verdict["owners"][0] if verdict["owners"] else None
    kind = agreement_kind(rules["cause_type"], rules["owner"], verdict["cause_type"], owner)
    if kind == "agrees":
        return {"kind": kind, "text": "agrees with the rules"}
    if kind == "no answer":
        return {"kind": kind, "text": "declined to name a cause"}
    said = rules["label"] + (f", {rules['owner']}" if rules["owner"] else "")
    says = verdict["label"] + (f", {owner}" if owner else "")
    return {"kind": kind, "text": f"overrules the rules: they said {said}; Sherlog says {says}"}


def _replay(story: Story, runs_dir: Path, n: int) -> dict:
    runs = [runs_dir / f"{story.case}_agent_r{k}.json" for k in range(n)]
    trace_file = runs_dir / "traces" / f"{runs[0].stem}.jsonl"
    for path in [*runs, trace_file]:
        if not path.is_file():
            print(f"missing input: {path}", file=sys.stderr)
            raise SystemExit(2)
    run_file = runs[0]
    raw = _read_json(run_file)
    with _reading(run_file):
        inv = Investigation.model_validate(raw)
        week = date.fromisoformat(raw["alert"]["week_start"])
    with _reading(trace_file):
        trace = [json.loads(x) for x in trace_file.read_text(encoding="utf-8").splitlines() if x]
    others = []
    for p in runs:
        loaded = _read_json(p)
        with _reading(p):
            others.append((loaded["answer"]["cause_type"], loaded["answer"]["confidence"]))
    case_file = CASES / f"{story.case}.yaml"
    with _reading(case_file):  # the case's own database and definitions, as the run saw them
        case, config, built = _build(case_file)
        real = case.template == "real_event"
        db = base_db(DATASET) if real else built.db_path
        config = load_config(built.config_dir)
        # the rules alone on the same built case, opened as the eval opens it (D-089)
        with open_context(built.db_path, config, built.context_dir, built.dashboards_dir) as ctx:
            rules_inv = run_b1(case.alert, ctx)
    with _reading(db), duckdb.connect(str(db), read_only=True) as con:
        series = weekly_window(con, config, raw["alert"]["metric"], week, WEEKS_BEFORE, WEEKS_AFTER)
    with _reading(run_file):
        return {
            "slug": story.slug,
            "name": story.name,
            "real": real,
            **_replay_data(raw, inv, story, runs, others, trace_file, trace, series, rules_inv),
        }


def _replay_data(raw, inv, story, runs, others, trace_file, trace, series, rules_inv) -> dict:
    cause = raw["answer"]["cause_type"]
    b = raw["baseline"]
    answer = raw["answer"]
    rise = b["change_as"] == "relative" and b["change"] >= TIMES
    verdict = {
        "cause_type": cause,
        "number": number_is(cause),
        "label": _type_name(cause),
        "text": VERDICTS[cause].split(" -- ")[1],
        "owners": answer["owners"],
        "routing_reason": raw["routing"]["reason"],
        "confidence": answer["confidence"],
    }
    rules = {**rules_answer(rules_inv), "seconds": trace_seconds(trace, RULE_STAGES)}
    return {
        "source": {
            "case": story.case,
            "split": SPLIT,
            "run_file": _relative(runs[0]),
            "trace_file": _relative(trace_file),
            "run_index": 1,
            "runs_total": len(runs),
            "runs_agreeing": sum(1 for c, _ in others if c == cause),
            "runs_confidence": sorted({conf for _, conf in others}),
        },
        "alert": {
            "dataset": raw["dataset"],
            "metric": raw["alert"]["metric"],
            "week": raw["alert"]["week_start"],
        },
        "change": b["change"],
        "times": b["value"] / b["baseline"] if rise else None,
        "value": b["value"],
        "baseline": b["baseline"],
        "baseline_weeks": BASELINE_WEEKS,
        "series": series,
        "series_weeks": {"before": WEEKS_BEFORE, "after": WEEKS_AFTER},
        "event": _event(story),
        "log": log_lines(raw, trace),
        "suspects": suspects(raw, raw["evidence"]),
        "verdict": verdict,
        "rules": rules,  # D-089: the rules' answer, first on the page
        "agreement": agreement(rules, verdict),
        "seconds": trace_seconds(trace),  # Sherlog's whole log
        "message": _message(inv),
        "counts": {
            "checks": len(raw["checks"]),
            "checks_passed": sum(1 for c in raw["checks"] if c.get("passed")),
            "tool_calls": len(raw["tool_calls"]),
            "loop_steps": raw["loop_steps"],
        },
    }


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--runs-dir",
        type=Path,
        default=data_dir() / "runs" / "eval" / DATASET,
        help="the saved agent runs of the development cases",
    )
    p.add_argument("--out", type=Path, default=repo_root() / "site" / "data")
    p.add_argument("--runs", type=int, default=3, help="runs of each case")
    args = p.parse_args(argv)

    replays = [_replay(story, args.runs_dir, args.runs) for story in STORIES]
    for path in [HELDOUT, COLUMNS, CASCADE, TRANSFER, FAILURES, LICENSES]:
        if not path.is_file():
            print(f"missing input: {path}", file=sys.stderr)
            raise SystemExit(2)
    scored = _scored_runs(args.runs_dir, args.runs)
    right = fully_right(scored)
    check_chosen(STORIES, right)
    with _reading(LICENSES):
        credits = parse_credits(LICENSES.read_text(encoding="utf-8"))
    page = {
        "chosen": {
            "right": len(right),
            "total": len(scored),
            "split": SPLIT,
            "runs": args.runs,
        },
        "replays": replays,
        "credits": credits,
    }
    scoreboard = _scoreboard()
    with _reading(FAILURES):
        failures = parse_failures(FAILURES.read_text(encoding="utf-8"))
    out = {"replays.json": page, "scoreboard.json": scoreboard, "failures.json": failures}
    args.out.mkdir(parents=True, exist_ok=True)
    for name, data in out.items():
        (args.out / name).write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"wrote {args.out / name}")


if __name__ == "__main__":
    main()
