import copy
from datetime import date

import pytest
import yaml
from pydantic import ValidationError

from agent.config import DatasetConfig, load_config
from tests.toy import TOY_DIR


def toy_dict() -> dict:
    """The toy config as one plain dict, the shape DatasetConfig validates."""
    data = yaml.safe_load((TOY_DIR / "dataset.yaml").read_text())
    metrics = yaml.safe_load((TOY_DIR / "metrics.yaml").read_text())["metrics"]
    data["metrics"] = {name: {"name": name, **body} for name, body in metrics.items()}
    return data


def broken(change) -> dict:
    data = copy.deepcopy(toy_dict())
    change(data)
    return data


def test_toy_config_loads():
    config = load_config(TOY_DIR)
    assert config.dataset == "toy"
    assert set(config.metrics) == {"sales", "takings", "late_share"}
    assert config.metrics["sales"].name == "sales"
    assert config.metrics["sales"].change_as == "relative"
    assert config.metrics["late_share"].change_as == "points"
    assert config.data_start == date(2024, 1, 1)
    assert config.pipelines["load_sales"].table == "sales"


def test_the_plain_dict_is_valid():
    DatasetConfig.model_validate(toy_dict())


def test_ratio_needs_denominator():
    data = broken(lambda d: d["metrics"]["late_share"].pop("denominator"))
    with pytest.raises(ValidationError, match="denominator"):
        DatasetConfig.model_validate(data)


def test_only_a_ratio_has_a_denominator():
    data = broken(lambda d: d["metrics"]["sales"].update(denominator="COUNT(*)"))
    with pytest.raises(ValidationError, match="denominator"):
        DatasetConfig.model_validate(data)


def test_points_only_for_ratio():
    data = broken(lambda d: d["metrics"]["sales"].update(change_as="points"))
    with pytest.raises(ValidationError, match="points"):
        DatasetConfig.model_validate(data)


def test_a_metric_needs_a_dimension():
    data = broken(lambda d: d["metrics"]["sales"].update(dimensions=[]))
    with pytest.raises(ValidationError, match="dimension"):
        DatasetConfig.model_validate(data)


def test_depends_on_must_be_a_table():
    data = broken(lambda d: d["metrics"]["sales"].update(depends_on=["nope"]))
    with pytest.raises(ValidationError, match="nope"):
        DatasetConfig.model_validate(data)


def test_source_must_be_a_view():
    data = broken(lambda d: d["metrics"]["sales"].update(source="nope"))
    with pytest.raises(ValidationError, match="nope"):
        DatasetConfig.model_validate(data)


def test_pipeline_table_must_be_a_table():
    data = broken(lambda d: d["pipelines"]["load_sales"].update(table="nope"))
    with pytest.raises(ValidationError, match="nope"):
        DatasetConfig.model_validate(data)


def test_data_start_must_be_monday():
    data = broken(lambda d: d.update(data_start=date(2024, 1, 2)))
    with pytest.raises(ValidationError, match="Monday"):
        DatasetConfig.model_validate(data)


def test_a_dataset_without_metrics_file_loads(tmp_path):
    (tmp_path / "dataset.yaml").write_text((TOY_DIR / "dataset.yaml").read_text())
    assert load_config(tmp_path).metrics == {}


def test_metric_config_reads_lead_k(toy_config):  # D-071
    from agent.config import MetricConfig

    data = toy_config.metrics["sales"].model_dump()
    assert MetricConfig.model_validate(data | {"lead_k": 2.5}).lead_k == 2.5
    assert (
        MetricConfig.model_validate({k: v for k, v in data.items() if k != "lead_k"}).lead_k is None
    )
