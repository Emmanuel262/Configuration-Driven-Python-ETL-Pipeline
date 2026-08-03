# test_integration.py
from etl_pipeline.config import DatasetSpec
from etl_pipeline.orchestrator import ETLPipelineRunner

def test_full_pipeline(tmp_path, sample_orders_df, mocker):
    # We'll simulate extraction with in‑memory
    spec_dict = {
        "name": "test",
        "source_type": "in_memory",
        "source_config": {"data": sample_orders_df.to_dict("records")},
        "key": ["order_id"],
        "required": ["order_id"],
        "transforms": [
            {"type": "dynamic_column_standardiser"},
            {"type": "null_handler", "params": {"fill_value": 0}},
        ],
        "validations": [],
        "loaders": [
            {"type": "csv", "params": {"output_path": "test.csv"}},
        ]
    }
    spec = DatasetSpec(**spec_dict)
    runner = ETLPipelineRunner(spec, output_dir=str(tmp_path))
    metrics = runner.run()
    assert metrics["status"] == "SUCCESS"
    assert (tmp_path / "test.csv").exists()
