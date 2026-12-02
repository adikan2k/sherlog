"""A small made-up dataset for unit tests (decision D-015).

One table of shop sales with a different schema from the real data, so tests
need no downloaded files and prove the code is driven by config, not by names.

The rule that generates it is fixed. Later tests depend on its exact numbers.
"""

import csv
from datetime import date, datetime, time, timedelta
from pathlib import Path

TOY_START = date(2024, 1, 1)  # a Monday
TOY_DIR = Path(__file__).resolve().parent / "fixtures" / "toy"
DAY_DIR = Path(__file__).resolve().parent / "fixtures" / "toy_daily"  # D-080: grain day

# Rows per day for each (region, channel): 20 a day in total.
DAILY_ROWS = [
    ("north", "web", 6),
    ("north", "app", 4),
    ("south", "web", 4),
    ("south", "app", 2),
    ("east", "web", 3),
    ("east", "app", 1),
]

# A sale is late when its region's running row count divides by this number:
# every 5th north sale (20% late), every 20th south or east sale (5% late).
LATE_EVERY = {"north": 5, "south": 20, "east": 20}


def write_toy_raw(raw_dir: Path, weeks: int = 30) -> None:
    """Write sales.csv into raw_dir. The same call always writes the same bytes."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    seen_in_region = {region: 0 for region in LATE_EVERY}
    sale_id = 0
    with open(raw_dir / "sales.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["sale_id", "sold_at", "region", "channel", "amount", "late"])
        for day_index in range(weeks * 7):
            sold_at = datetime.combine(TOY_START + timedelta(days=day_index), time(12, 0))
            for region, channel, rows in DAILY_ROWS:
                # One extra north/web sale every third day, so weekly totals wobble a little.
                if (region, channel) == ("north", "web") and day_index % 3 == 0:
                    rows += 1
                for _ in range(rows):
                    sale_id += 1
                    seen_in_region[region] += 1
                    late = seen_in_region[region] % LATE_EVERY[region] == 0
                    writer.writerow(
                        [
                            sale_id,
                            sold_at.isoformat(sep=" "),
                            region,
                            channel,
                            10.0,
                            str(late).lower(),
                        ]
                    )


# The alert week most tests use, and its Wednesday.
WEEK25 = date(2024, 6, 24)  # TOY_START + 25 weeks
WED = date(2024, 6, 26)

# A business-sized drop: 70% of north's sales gone in week 25 (every sale whose id ends 0-6).
DROP_NORTH_70 = (
    "DELETE FROM sales WHERE region = 'north' AND sale_id % 10 < 7 "
    "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
)

# A mix shift: 70% of south's and east's sales gone in week 25, late and on-time alike.
# Each region's own late share barely moves, but north (20% late) now makes up more of
# the total, so the overall late share rises.
MIX_SHIFT_70 = (
    "DELETE FROM sales WHERE region IN ('south', 'east') AND sale_id % 10 < 7 "
    "AND sold_at >= DATE '2024-06-24' AND sold_at < DATE '2024-07-01'"
)
