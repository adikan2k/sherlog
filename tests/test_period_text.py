"""The words (D-080, plan task 6): weekly text is what it was before daily grain, byte for byte;
daily text speaks of days."""

import os

from tests.weekly_text import GOLDEN, weekly_text


def test_a_weekly_run_says_exactly_what_it_said_before(broken):
    from tests.toy import DROP_NORTH_70

    now = weekly_text(broken(DROP_NORTH_70))
    if os.environ.get("SHERLOG_RECORD_WEEKLY_TEXT") == "1":
        GOLDEN.write_text(now, encoding="utf-8", newline="\n")
    before = GOLDEN.read_text(encoding="utf-8")
    for a, b in zip(before.splitlines(), now.splitlines(), strict=False):
        assert a == b
    assert now == before
