import pytest
import yaml
from etl_pipeline.config import DatasetSpec
from etl_pipeline.orchestrator import ETLPipelineRunner


def test_dataset_spec_defaults_are_isolated():
    first = DatasetSpec("first", "in_memory", {"data": []})
    second = DatasetSpec("second", "in_memory", {"data": []})
    assert first.transforms is not second.transforms


@pytest.mark.parametrize("kwargs,error", [
    ({"name": "", "source_type": "csv", "source_config": {"path": "x"}}, "name"),
    ({"name": "x", "source_type": "csv", "source_config": []}, "source_config"),
    ({"name": "x", "source_type": "csv", "source_config": {"path": "x"}, "transforms": [{}]}, "type"),
])
def test_dataset_spec_rejects_invalid_config(kwargs, error):
    with pytest.raises((TypeError, ValueError), match=error):
        DatasetSpec(**kwargs)


def test_sample_configuration_builds_every_pipeline(tmp_path):
    with open("etl_pipeline/examples/sample_config.yml", encoding="utf-8") as file:
        config = yaml.safe_load(file)
    runners = [
        ETLPipelineRunner(DatasetSpec(**dataset), str(tmp_path), dry_run=True)
        for dataset in config["datasets"]
    ]
    assert [runner.spec.name for runner in runners] == [
        "raw_orders", "raw_customers", "raw_products", "payments",
        "locations", "shipping", "order_items",
    ]
