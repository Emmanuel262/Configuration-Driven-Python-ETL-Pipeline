#!/usr/bin/env python3
"""Build a simple medallion-style gold layer from staged ETL outputs."""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from etl_pipeline.modeling import MedallionModelBuilder  # noqa: E402

OUTPUT_DIR = ROOT / "output" / "gold"
STAGING_DIR = ROOT / "output" / "staging"
DATA_DIR = ROOT / "data"


def read_frame(path: Path, fallback: Path | None = None) -> pd.DataFrame:
    if path.exists():
        if path.suffix == ".csv":
            return pd.read_csv(path)
        if path.suffix == ".parquet":
            return pd.read_parquet(path)
        if path.suffix == ".json":
            return pd.read_json(path)
    if fallback is not None and fallback.exists():
        if fallback.suffix == ".csv":
            return pd.read_csv(fallback)
        if fallback.suffix == ".parquet":
            return pd.read_parquet(fallback)
        if fallback.suffix == ".json":
            return pd.read_json(fallback)
    raise FileNotFoundError(f"Could not read {path} or fallback {fallback}")


def main() -> int:
    customers = read_frame(
        STAGING_DIR / "customers.parquet",
        DATA_DIR / "customers.csv",
    )
    products = read_frame(
        STAGING_DIR / "products.parquet",
        DATA_DIR / "products.csv",
    )
    orders = read_frame(
        STAGING_DIR / "orders.parquet",
        DATA_DIR / "orders.csv",
    )
    order_items = read_frame(
        STAGING_DIR / "order_items.parquet",
        DATA_DIR / "order_items.csv",
    )

    builder = MedallionModelBuilder(OUTPUT_DIR)
    tables = builder.build_gold_tables(
        customers_df=customers,
        products_df=products,
        orders_df=orders,
        order_items_df=order_items,
    )
    written = builder.save_tables(tables)
    print("Built gold tables:", ", ".join(sorted(written)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
