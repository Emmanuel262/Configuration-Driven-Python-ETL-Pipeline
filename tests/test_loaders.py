# test_loaders.py
from pathlib import Path
import sqlite3
import pandas as pd
import pytest
from etl_pipeline.loaders import (
    CustomisedCSVLoader, JSONLoader, MultiFormatPersister, ParquetLoader,
    SQLiteLoader, StandardCSVLoader,
)

def test_csv_loader(tmp_path, sample_orders_df):
    out_path = tmp_path / "out.csv"
    loader = StandardCSVLoader(str(out_path))
    loader.load(sample_orders_df)
    assert out_path.exists()
    loaded = pd.read_csv(out_path)
    assert len(loaded) == len(sample_orders_df)

def test_multi_format_persister(tmp_path, sample_orders_df):
    base = tmp_path / "data"
    loader = MultiFormatPersister(str(base))
    paths = loader.load(sample_orders_df)
    assert paths["csv"].endswith("data.csv")
    assert paths["parquet"].endswith("data.parquet")
    assert paths["json"].endswith("data.json")
    for p in paths.values():
        assert Path(p).exists()


def test_individual_file_loaders(tmp_path, sample_orders_df):
    parquet = tmp_path / "nested" / "out.parquet"
    json_path = tmp_path / "nested" / "out.json"
    custom = tmp_path / "nested" / "out.psv"
    ParquetLoader(str(parquet)).load(sample_orders_df)
    JSONLoader(str(json_path)).load(sample_orders_df)
    CustomisedCSVLoader(str(custom)).load(sample_orders_df)
    assert len(pd.read_parquet(parquet)) == 4
    assert len(pd.read_json(json_path)) == 4
    assert "|" in custom.read_text(encoding="utf-8-sig").splitlines()[0]


def test_sqlite_loader_round_trip(tmp_path, sample_orders_df):
    path = tmp_path / "db" / "orders.sqlite"
    SQLiteLoader(str(path), "orders").load(sample_orders_df)
    connection = sqlite3.connect(path)
    try:
        loaded = pd.read_sql_query("select * from orders", connection)
    finally:
        connection.close()
    assert len(loaded) == len(sample_orders_df)


def test_multi_format_rejects_unknown_format(tmp_path):
    with pytest.raises(ValueError, match="Unsupported"):
        MultiFormatPersister(str(tmp_path / "data"), ["xml"])
