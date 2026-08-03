import sys

import yaml

import main


def test_cli_runs_selected_dataset_in_dry_run(tmp_path, monkeypatch):
    config = {"datasets": [{"name": "memory", "source_type": "in_memory", "source_config": {"data": [{"id": 1}]}, "key": ["id"]}]}
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["main.py", "--config", str(path), "--output-dir", str(tmp_path / "out"), "--dry-run", "--dataset", "memory"])
    assert main.main() == 0


def test_cli_reports_unknown_dataset(tmp_path, monkeypatch):
    config = {"datasets": [{"name": "memory", "source_type": "in_memory", "source_config": {"data": []}}]}
    path = tmp_path / "config.yml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["main.py", "--config", str(path), "--dataset", "missing"])
    assert main.main() == 2
