import json
import pandas as pd
import pytest
from etl_pipeline.config import DatasetSpec
from etl_pipeline.orchestrator import ETLPipelineRunner


def test_runner_applies_metadata_validation_and_dry_run(tmp_path):
    spec = DatasetSpec("orders", "in_memory", {"data": [{"id": 1}]}, key=["id"], required=["id"])
    metrics = ETLPipelineRunner(spec, str(tmp_path), dry_run=True).run()
    assert metrics["status"] == "SUCCESS"
    assert metrics["dry_run"] is True
    assert not (tmp_path / "orders.csv").exists()
    assert list(tmp_path.glob("orders_metrics_*.json"))


def test_runner_retries_extraction_and_records_failure(tmp_path, mocker):
    spec = DatasetSpec("retry", "in_memory", {"data": [{"id": 1}]}, loaders=[{"type": "csv", "params": {"output_path": "out.csv"}}])
    runner = ETLPipelineRunner(spec, str(tmp_path), max_retries=2)
    extract = mocker.patch.object(runner.extractor, "extract", side_effect=[RuntimeError("temporary"), pd.DataFrame({"id": [1]})])
    mocker.patch("etl_pipeline.orchestrator.time.sleep")
    assert runner.run()["status"] == "SUCCESS"
    assert extract.call_count == 2

    failed = ETLPipelineRunner(DatasetSpec("failed", "in_memory", {"data": [{"id": 1}]}, required=["missing"]), str(tmp_path), dry_run=True)
    with pytest.raises(ValueError):
        failed.run()
    saved = json.loads(next(tmp_path.glob("failed_metrics_*.json")).read_text())
    assert saved["status"] == "FAILED" and saved["error"]
