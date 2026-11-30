import random
import shutil
from datetime import date

import duckdb
import yaml

from evals.recipes import WherePair, load_eval_config
from evals.templates import TEMPLATES
from evals.templates.base import DrawEnv, simple_weeks
from tests.toy import TOY_DIR, WEEK25

EVAL = load_eval_config(TOY_DIR / "eval.yaml")
OWNERS = yaml.safe_load((TOY_DIR / "context" / "owners.yaml").read_text())
DROP = TEMPLATES["segment_drop"]
PARAMS = {"dimension": "region", "segment": "north", "fraction": 0.5}


def env(toy_config, con, seed="t"):
    return DrawEnv(
        config=toy_config,
        eval_config=EVAL,
        owners=OWNERS,
        base_con=con,
        rng=random.Random(seed),
        weeks=lambda metric: simple_weeks(toy_config, EVAL),
    )


def week_count(con, region, week=WEEK25):
    return con.execute(
        "SELECT COUNT(*) FROM sales WHERE region = ? AND sold_at >= ? "
        "AND sold_at < ? + INTERVAL 7 DAY",
        [region, week, week],
    ).fetchone()[0]


def test_segment_drop_removes_the_right_share(toy_config, toy_db, tmp_path):
    copy = tmp_path / "c.duckdb"
    shutil.copy(toy_db, copy)
    with duckdb.connect(str(toy_db), read_only=True) as base, duckdb.connect(str(copy)) as con:
        alert, _ = DROP.draw(env(toy_config, base))  # only for its type; we use fixed params
        alert = alert.model_copy(update={"metric": "sales", "week_start": WEEK25})
        DROP.apply(con, alert, PARAMS, env(toy_config, base))
        assert week_count(base, "north") == 72
        assert week_count(con, "north") == 36  # half of north's week gone
        assert week_count(con, "south") == week_count(base, "south")
        assert week_count(con, "north", date(2024, 6, 17)) == week_count(
            base, "north", date(2024, 6, 17)
        )
        assert DROP.verify(con, base, alert, PARAMS, env(toy_config, base))
        assert not DROP.verify(base, base, alert, PARAMS, env(toy_config, base))


def test_segment_drop_labels(toy_config, toy_db, tmp_path):
    copy = tmp_path / "c.duckdb"
    shutil.copy(toy_db, copy)
    with duckdb.connect(str(toy_db), read_only=True) as base, duckdb.connect(str(copy)) as con:
        alert, _ = DROP.draw(env(toy_config, base))
        alert = alert.model_copy(update={"metric": "sales", "week_start": WEEK25})
        applied = DROP.apply(con, alert, PARAMS, env(toy_config, base))
    labels = applied.labels
    assert labels.cause_type == "internal_business_change"
    assert labels.owner == ["regional-sales"]
    assert labels.where == [WherePair(dimension="region", segment="north")]
    assert labels.why == "unknown"
    # web holds 44 of north's 72 week-25 sales; a random half keeps web above half of the removed
    assert labels.correlated in ([WherePair(dimension="channel", segment="web")], [])
    assert applied.extra_changes == [] and applied.pipeline_edits == []


def test_draw_is_seeded_and_sensible(toy_config, toy_db):
    with duckdb.connect(str(toy_db), read_only=True) as base:
        a = DROP.draw(env(toy_config, base, seed="s"))
        b = DROP.draw(env(toy_config, base, seed="s"))
        alert, params = a
    assert a == b
    assert alert.metric in {"sales", "takings"}  # never a ratio
    assert alert.week_start in simple_weeks(toy_config, EVAL)
    assert 0.3 <= params["fraction"] <= 0.8
    assert params["dimension"] in toy_config.metrics[alert.metric].dimensions


def test_simple_weeks_leave_room_for_history(toy_config):
    weeks = simple_weeks(toy_config, EVAL)
    assert weeks[0] == date(
        2024, 4, 22
    )  # 16 weeks after the first: 4 for a baseline, 12 of history
    assert weeks[-1] == toy_config.data_end
