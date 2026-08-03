"""
Loader implementations for various output formats.
"""

import csv
from pathlib import Path
from typing import Dict, Optional
from sqlalchemy import create_engine
from .base import BaseLoader
import pandas as pd
import logging

log = logging.getLogger(__name__)


class StandardCSVLoader(BaseLoader):
    def __init__(self, output_path: str, index: bool = False, **csv_kwargs):
        self.output_path = output_path
        self.index = index
        self.csv_kwargs = csv_kwargs

    def load(self, df: pd.DataFrame) -> None:
        Path(self.output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(self.output_path, index=self.index, encoding="utf-8", **self.csv_kwargs)
        log.info(f"StandardCSVLoader | Saved to {self.output_path}")


class CustomisedCSVLoader(BaseLoader):
    def __init__(self, output_path: str, sep: str = "|", float_format: str = "%.4f", **csv_kwargs):
        self.output_path = output_path
        self.sep = sep
        self.float_format = float_format
        self.csv_kwargs = csv_kwargs

    def load(self, df: pd.DataFrame) -> None:
        Path(self.output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(
            self.output_path,
            sep=self.sep,
            index=False,
            encoding="utf-8-sig",
            date_format="%Y-%m-%d",
            float_format=self.float_format,
            quoting=csv.QUOTE_NONNUMERIC,
            na_rep="NULL",
            **self.csv_kwargs
        )
        log.info(f"CustomisedCSVLoader | Saved to {self.output_path}")


class ParquetLoader(BaseLoader):
    """
    Saves to Parquet with Snappy compression by default.
    Requires pyarrow or fastparquet.
    """

    def __init__(self, output_path: str, compression: str = "snappy", **parquet_kwargs):
        self.output_path = output_path
        self.compression = compression
        self.parquet_kwargs = parquet_kwargs

    def load(self, df: pd.DataFrame) -> None:
        Path(self.output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(self.output_path, compression=self.compression, **self.parquet_kwargs)
        log.info(f"ParquetLoader | Saved to {self.output_path}")


class SQLiteLoader(BaseLoader):
    """
    Saves to a SQLite database using `to_sql` with `if_exists='replace'`.
    Designed for isolated test databases only – use `mode='append'` with caution.
    """

    def __init__(self, db_path: str, table_name: str, if_exists: str = "replace", index: bool = False, **sql_kwargs):
        """
        Args:
            db_path: Path to the SQLite file (e.g., 'data/out/test.db')
            table_name: Name of the table to write to
            if_exists: 'replace' (default), 'append', or 'fail'
            index: Whether to write row index
            **sql_kwargs: Additional arguments to pass to df.to_sql()
        """
        self.db_path = db_path
        self.table_name = table_name
        self.if_exists = if_exists
        self.index = index
        self.sql_kwargs = sql_kwargs

    def load(self, df: pd.DataFrame) -> None:
        # Ensure parent directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        # Create engine – SQLite uses sqlite:///
        engine = create_engine(f"sqlite:///{self.db_path}")
        try:
            df.to_sql(
                self.table_name,
                con=engine,
                if_exists=self.if_exists,
                index=self.index,
                **self.sql_kwargs
            )
        finally:
            engine.dispose()
        log.info(f"SQLiteLoader | Saved table '{self.table_name}' to {self.db_path}")


class JSONLoader(BaseLoader):
    def __init__(self, output_path: str, orient: str = "records", indent: int = 2, **json_kwargs):
        self.output_path = output_path
        self.orient = orient
        self.indent = indent
        self.json_kwargs = json_kwargs

    def load(self, df: pd.DataFrame) -> None:
        Path(self.output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_json(self.output_path, orient=self.orient, indent=self.indent, **self.json_kwargs)
        log.info(f"JSONLoader | Saved to {self.output_path}")


class MultiFormatPersister(BaseLoader):
    """Write to multiple formats simultaneously."""

    def __init__(self, base_path: str, formats: Optional[list] = None):
        self.base_path = base_path
        self.formats = formats or ["csv", "parquet", "json"]
        unsupported = set(self.formats) - {"csv", "parquet", "json"}
        if unsupported:
            raise ValueError(f"Unsupported output formats: {sorted(unsupported)}")
        self.paths = {
            "csv": f"{base_path}.csv",
            "parquet": f"{base_path}.parquet",
            "json": f"{base_path}.json"
        }

    def load(self, df: pd.DataFrame) -> Dict[str, str]:
        Path(self.base_path).parent.mkdir(parents=True, exist_ok=True)
        for fmt in self.formats:
            if fmt == "csv":
                df.to_csv(self.paths["csv"], index=False)
            elif fmt == "parquet":
                df.to_parquet(self.paths["parquet"], compression="snappy")
            elif fmt == "json":
                df.to_json(self.paths["json"], orient="records", date_format="iso", indent=2)
        written = {fmt: self.paths[fmt] for fmt in self.formats}
        log.info(f"MultiFormatPersister | Wrote to {list(written.values())}")
        return written
