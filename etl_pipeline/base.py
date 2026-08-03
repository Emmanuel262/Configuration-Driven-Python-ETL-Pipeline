"""
Abstract base classes for ETL components.
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional

import pandas as pd


class BaseExtractor(ABC):
    """Abstract base for data extraction."""

    @abstractmethod
    def extract(self) -> pd.DataFrame:
        """Extract data and return a DataFrame."""
        pass


class BaseTransformer(ABC):
    """Abstract base for data transformation."""

    @abstractmethod
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """Transform the given DataFrame and return a new one."""
        pass


class BaseValidator(ABC):
    """Abstract base for data validation (post‑transform quality gates)."""

    @abstractmethod
    def validate(self, df: pd.DataFrame, source_row_count: Optional[int] = None) -> bool:
        """
        Validate the DataFrame.
        Raise an exception if validation fails, otherwise return True.
        """
        pass


class BaseLoader(ABC):
    """Abstract base for data loading (persistence)."""

    @abstractmethod
    def load(self, df: pd.DataFrame) -> Optional[Dict[str, str]]:
        """
        Load the DataFrame to the target destination.
        Optionally return a dict of metadata (e.g., file paths).
        """
        pass
