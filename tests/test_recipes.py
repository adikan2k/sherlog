from datetime import date

import pytest
from pydantic import ValidationError

from agent.record import Alert
from evals.recipes import Case, Labels, WherePair, load_case, load_eval_config, save_case
from tests.toy import TOY_DIR


def a_case(**changes):
    fields = {
        "id": "dev-001",
        "dataset": "toy",
        "split": "dev",
        "template": "segment_drop",
        "seed": "test:1",
        "alert": Alert(metric="sales", week_start=date(2024, 6, 24)),
        "params": {"dimension": "region", "segment": "north", "fraction": 0.5},
        "labels": Labels(
            cause_type="internal_business_change",
            owner=["regional-sales"],
            where=[WherePair(dimension="region", segment="north")],
            # web holds 44 of north's 72 sales that week, so most removed sales are web sales
            correlated=[WherePair(dimension="channel", segment="web")],
            why="unknown",
        ),
    }
    return Case(**(fields | changes))


def test_case_round_trips_through_yaml(tmp_path):
    case = a_case()
    save_case(case, tmp_path / "c.yaml")
    assert load_case(tmp_path / "c.yaml") == case


def test_case_file_is_readable(tmp_path):
    save_case(a_case(), tmp_path / "c.yaml")
    text = (tmp_path / "c.yaml").read_text()
    assert text.startswith("id: dev-001")
    assert "week_start: '2024-06-24'" in text


def test_split_must_be_dev_or_heldout():
    with pytest.raises(ValidationError):
        a_case(split="test")


def test_toy_eval_config_loads():
    cfg = load_eval_config(TOY_DIR / "eval.yaml")
    assert cfg.facts["sale_facts"].key == ["sale_id"]
    assert cfg.exclude_weeks == []


def test_olist_eval_config_loads():
    from agent.paths import repo_root

    cfg = load_eval_config(repo_root() / "evals" / "datasets" / "olist.yaml")
    assert cfg.excluded(date(2018, 5, 21)) == "truckers' strike and recovery"
    assert cfg.excluded(date(2018, 7, 2)).startswith("2018 World Cup")
    assert cfg.excluded(date(2018, 4, 30)) is None
