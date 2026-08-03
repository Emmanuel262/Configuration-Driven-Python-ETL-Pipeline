#!/usr/bin/env python
"""Command-line driver for the ETL pipeline."""

import argparse
import logging
import sys
from pathlib import Path

import yaml

from etl_pipeline.config import DatasetSpec
from etl_pipeline.orchestrator import ETLPipelineRunner
from etl_pipeline.utils import setup_logging

setup_logging(logging.INFO)
log = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("Configuration root must be a mapping")
    return config


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ETL pipeline from config.")
    parser.add_argument(
        "--config", required=True, help="Path to YAML configuration file"
    )
    parser.add_argument(
        "--output-dir", default="output", help="Output directory for processed data"
    )
    parser.add_argument("--dry-run", action="store_true", help="Skip loaders")
    parser.add_argument("--dataset", help="Run only a specific dataset (name)")
    args = parser.parse_args()

    config = load_config(args.config)
    datasets = config.get("datasets", [])
    if not datasets:
        log.error("No datasets found in configuration.")
        return 2

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    selected = 0
    failures = 0

    for dataset in datasets:
        if args.dataset and dataset.get("name") != args.dataset:
            continue
        selected += 1
        try:
            spec = DatasetSpec(**dataset)
            metrics = ETLPipelineRunner(
                spec, args.output_dir, dry_run=args.dry_run
            ).run()
            log.info(f"{spec.name} completed with status {metrics['status']}")
        except Exception as exc:
            failures += 1
            log.error(f"{dataset.get('name', '<unnamed>')} failed: {exc}")

    if args.dataset and selected == 0:
        log.error(f"Dataset '{args.dataset}' was not found in the configuration.")
        return 2
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
