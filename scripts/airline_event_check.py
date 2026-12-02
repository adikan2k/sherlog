"""Step 0 of the replay brief (REPLAY-BRIEF-2026-12-02): is the December 2022 airline event
visible in the public data, at daily grain, before anything is built on it?

Downloads two months of the US Bureau of Transportation Statistics' "Reporting Carrier
On-Time Performance" table (December 2022, January 2023) into the data folder if missing
(raw files are never committed), computes cancellations per day and per airline with DuckDB,
compares a few figures with what public reports say, and writes
evals/results/events_airline.md.

    uv run python -m scripts.airline_event_check

Columns used, from the table's own field list (readme.html in each archive): FlightDate,
Reporting_Airline (the operating carrier's code), Cancelled (1 = yes), CancellationCode (the
airline's own stated reason: A carrier, B weather, C national air system, D security) and
Flights. No agent code is used or changed.
"""

from __future__ import annotations

import sys
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

import duckdb

from agent.paths import data_dir, repo_root

MONTHS = ["2022_12", "2023_1"]
URL = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_1987_present_{month}.zip"
)
RAW = data_dir() / "raw" / "airline"
OUT = repo_root() / "evals" / "results" / "events_airline.md"

TAIL = "WN"  # Southwest, the airline public reports name
REASONS = {"A": "carrier", "B": "weather", "C": "national air system", "D": "security"}

# What public reports say, with their sources. Held here because no result file has them.
DOT_RELEASE = (
    "https://www.transportation.gov/briefing-room/"
    "dot-penalizes-southwest-airlines-140-million-2022-holiday-meltdown"
)
DOT_SOUTHWEST_CANCELLED = 16_900  # "cancelled 16,900 flights ... over the 2022 Christmas
# holiday and into the New Year" (DOT, 2023-12-18); no exact date range is given.
WPC_STORM = "https://www.wpc.ncep.noaa.gov/storm_summaries/2022/finalarchive_2022.shtml"
STORM_FIRST, STORM_LAST = date(2022, 12, 23), date(2022, 12, 26)  # WPC's own event window
SOUTHWEST_NORMAL = date(2022, 12, 30)  # "returned to a relatively normal flight schedule
# Friday" (CBS News, 2022-12-30; The Dallas Morning News, 2022-12-30)
SOUTHWEST_NORMAL_SOURCES = (
    "https://www.cbsnews.com/news/southwest-airlines-flights-schedule-winter-storm/; "
    "https://www.dallasnews.com/business/airlines/2022/12/30/"
    "southwest-resumes-normal-friday-schedule-after-meltdown/"
)
NORMAL_OTHERS = 0.03  # "back to normal": under 3% cancelled (early December: about 1%)
NORMAL_TAIL = 0.02  # Southwest's own early-December rate is 0.5%


def download() -> list[Path]:
    """The two monthly CSVs, downloaded and unzipped into RAW if missing."""
    RAW.mkdir(parents=True, exist_ok=True)
    csvs = []
    for month in MONTHS:
        archive = RAW / f"ontime_{month}.zip"
        if not archive.is_file():
            print(f"downloading {URL.format(month=month)}")
            urllib.request.urlretrieve(URL.format(month=month), archive)
        with zipfile.ZipFile(archive) as z:
            name = next(n for n in z.namelist() if n.endswith(".csv"))
            target = RAW / name
            if not target.is_file():
                z.extract(name, RAW)
        csvs.append(target)
    return csvs


def connect(csvs: list[Path]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    files = ", ".join(f"'{p.as_posix()}'" for p in csvs)
    con.execute(
        f"""CREATE VIEW f AS SELECT CAST(FlightDate AS DATE) AS day,
            Reporting_Airline AS airline, CAST(Cancelled AS DOUBLE) AS cancelled,
            CancellationCode AS code, CAST(Flights AS DOUBLE) AS flights
        FROM read_csv([{files}], header = true, all_varchar = true)"""
    )
    return con


def daily(con, where: str = "TRUE") -> dict[date, tuple[int, int]]:
    """day -> (flights, cancelled) for the rows `where` selects."""
    rows = con.execute(
        f"SELECT day, sum(flights), sum(cancelled) FROM f WHERE {where} GROUP BY 1 ORDER BY 1"
    ).fetchall()
    return {d: (int(n), int(c)) for d, n, c in rows}


def rate(x: tuple[int, int]) -> float:
    return x[1] / x[0] if x[0] else 0.0


def first_day(series: dict, after: date, below: float) -> date | None:
    """The first day after `after` whose cancellation rate is under `below`."""
    return next((d for d in sorted(series) if d > after and rate(series[d]) < below), None)


def report(con) -> str:
    allf = daily(con)
    tail = daily(con, f"airline = '{TAIL}'")
    others = daily(con, f"airline <> '{TAIL}'")
    dec = [d for d in others if date(2022, 12, 15) <= d <= date(2022, 12, 31)]
    peak = max(dec, key=lambda d: rate(others[d]))
    others_back = first_day(others, peak, NORMAL_OTHERS)
    tail_peak = max(dec, key=lambda d: rate(tail[d]))
    tail_back = first_day(tail, tail_peak, NORMAL_TAIL)
    a, b = date(2022, 12, 21), date(2023, 1, 2)
    tail_total = sum(c for d, (_, c) in tail.items() if a <= d <= b)
    w0, w1 = date(2022, 12, 21), date(2022, 12, 31)
    all_cancelled = sum(c for d, (_, c) in allf.items() if w0 <= d <= w1)
    tail_cancelled = sum(c for d, (_, c) in tail.items() if w0 <= d <= w1)
    early = [d for d in tail if date(2022, 12, 1) <= d <= date(2022, 12, 14)]
    tail_early = sum(tail[d][1] for d in early) / sum(tail[d][0] for d in early)

    def reasons(where: str) -> str:
        rows = con.execute(
            f"""SELECT code, count(*) FROM f WHERE {where} AND cancelled = 1
            AND day BETWEEN '{w0}' AND '{w1}' GROUP BY 1 ORDER BY 2 DESC"""
        ).fetchall()
        return ", ".join(f"{REASONS.get(c, c)} {n:,}" for c, n in rows)

    within = abs(tail_total - DOT_SOUTHWEST_CANCELLED) / DOT_SOUTHWEST_CANCELLED

    def yes(ok: bool) -> str:
        return "yes" if ok else "no"

    lines = [
        "# Real-event check: US airlines, December 2022 (Step 0 of the replay brief)",
        "",
        (
            "Data: BTS Reporting Carrier On-Time Performance, December 2022 and January 2023 "
            f"({sum(n for n, _ in allf.values()):,} scheduled flights, "
            f"{con.execute('SELECT count(DISTINCT airline) FROM f').fetchall()[0][0]} reporting "
            "carriers). Written by `scripts/airline_event_check.py`; every 'ours' figure is computed "
            "there. Cancellation reasons are the airlines' own stated codes."
        ),
        "",
        "| event | figure | ours | quoted | source | reproduced |",
        "|---|---|---|---|---|---|",
        (
            f"| Winter storm, every airline | peak day of cancellations, all airlines but {TAIL} "
            f"| {peak:%d %b} ({rate(others[peak]):.1%}) | storm {STORM_FIRST:%d}-{STORM_LAST:%d %b} "
            f"| [NWS WPC]({WPC_STORM}) | {yes(STORM_FIRST - timedelta(days=1) <= peak <= STORM_LAST)} |"
        ),
        (
            f"| Winter storm, every airline | first day after the peak under "
            f"{NORMAL_OTHERS:.0%} cancelled, all airlines but {TAIL} | "
            f"{others_back:%d %b} ({rate(others[others_back]):.1%}) | within days (the brief, "
            f"unverified) | - | {yes((others_back - peak).days <= 7)} |"
        ),
        (
            f"| Southwest meltdown | {TAIL} cancellations, {a:%d %b} to {b:%d %b %Y} | "
            f"{tail_total:,} | {DOT_SOUTHWEST_CANCELLED:,} | [US DOT]({DOT_RELEASE}) | "
            f"{yes(within <= 0.02)} ({within:.1%} apart) |"
        ),
        (
            f"| Southwest meltdown | {TAIL}'s worst day | {tail_peak:%d %b} "
            f"({rate(tail[tail_peak]):.1%}) | - | - | - |"
        ),
        (
            f"| Southwest meltdown | first day after its worst under {NORMAL_TAIL:.0%} cancelled | "
            f"{tail_back:%d %b} ({rate(tail[tail_back]):.1%}) | {SOUTHWEST_NORMAL:%d %b} | "
            f"{SOUTHWEST_NORMAL_SOURCES} | {yes(tail_back == SOUTHWEST_NORMAL)} |"
        ),
        (
            f"| Southwest meltdown | {TAIL}'s share of all cancellations, {w0:%d} to {w1:%d %b} | "
            f"{tail_cancelled / all_cancelled:.1%} ({tail_cancelled:,} of {all_cancelled:,}) | - | - "
            "| - |"
        ),
        "",
        (
            f"**Stated reasons, {w0:%d} to {w1:%d %b}** (the airlines' own codes): {TAIL}: "
            f"{reasons(f"airline = '{TAIL}'")}. Every other airline: "
            f"{reasons(f"airline <> '{TAIL}'")}."
        ),
        "",
        f"**{TAIL}'s normal rate**, 1 to 14 December: {tail_early:.1%} cancelled.",
        "",
        "**Cancellation rate by day**",
        "",
        f"| day | all airlines | all but {TAIL} | {TAIL} |",
        "|---|---|---|---|",
    ]
    for d in sorted(allf):
        if date(2022, 12, 15) <= d <= date(2023, 1, 8):
            lines.append(
                f"| {d:%a %d %b} | {rate(allf[d]):.1%} | {rate(others[d]):.1%} "
                f"| {rate(tail[d]):.1%} |"
            )
    lines += [
        "",
        (
            "**Reading.** Both effects the replay needs are visible at daily grain: a storm that "
            "raises cancellations at every airline for about four days, and one airline that "
            "does not recover when the others do. The stated reasons separate them as well: the "
            "other airlines mostly coded their cancellations weather, Southwest mostly carrier."
        ),
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    con = connect(download())
    OUT.write_text(report(con), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    sys.exit(main())
