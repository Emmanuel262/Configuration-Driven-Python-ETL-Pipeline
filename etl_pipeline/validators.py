"""
Validation rules and composite validator.
"""

from abc import ABC, abstractmethod
from typing import List, Any, Optional
import pandas as pd
from .base import BaseValidator
import logging

log = logging.getLogger(__name__)


class ValidationRule(ABC):
    """Base class for a single validation rule."""

    @abstractmethod
    def validate(self, df: pd.DataFrame) -> List[str]:
        """Return a list of error messages (empty if all pass)."""
        pass


class CompositeValidator(BaseValidator):
    """Runs a list of rules and raises if any errors."""

    def __init__(self, rules: List[ValidationRule]):
        self.rules = rules

    def validate(self, df: pd.DataFrame, source_row_count: Optional[int] = None) -> bool:
        all_errors = []
        for rule in self.rules:
            errors = rule.validate(df)
            all_errors.extend(errors)
        if all_errors:
            for err in all_errors:
                log.error(f"Validation guard breach: {err}")
            raise ValueError(f"Validation failed with {len(all_errors)} error(s): {all_errors[:3]}")
        log.info(f"Validation passed: {len(df)} rows, {len(df.columns)} cols")
        return True


# ---------- Concrete Rules ----------

class NotNullRule(ValidationRule):
    def __init__(self, columns: List[str]):
        self.columns = columns

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        for col in self.columns:
            if col not in df.columns:
                errors.append(f"Required column '{col}' is missing.")
            elif df[col].isnull().any():
                null_count = df[col].isnull().sum()
                errors.append(f"Column '{col}' has {null_count} null values.")
        return errors


class ConditionalNotNullRule(ValidationRule):
    def __init__(self, column: str, condition_column: str, allowed_null_values: List[Any]):
        self.column = column
        self.condition_column = condition_column
        self.allowed_null_values = allowed_null_values

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        missing = [col for col in (self.column, self.condition_column) if col not in df.columns]
        if missing:
            errors.append(f"Required columns are missing: {missing}")
            return errors
        mask = (~df[self.condition_column].isin(self.allowed_null_values)) & df[self.column].isnull()
        if mask.any():
            count = mask.sum()
            sample_indices = df[mask].index[:3].tolist()
            errors.append(
                f"Column '{self.column}' has {count} nulls where '{self.condition_column}' not in {self.allowed_null_values} "
                f"(sample indices: {sample_indices})."
            )
        return errors


class AllowedValuesRule(ValidationRule):
    def __init__(self, column: str, allowed_values: List[Any]):
        self.column = column
        self.allowed_values = allowed_values

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        if self.column not in df.columns:
            errors.append(f"Required column '{self.column}' is missing.")
            return errors
        invalid = df[~df[self.column].isin(self.allowed_values)]
        if len(invalid) > 0:
            unique_invalid = invalid[self.column].unique().tolist()
            errors.append(f"Column '{self.column}' contains disallowed values: {unique_invalid}")
        return errors


class NonNegativeRule(ValidationRule):
    def __init__(self, columns: List[str]):
        self.columns = columns

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        for col in self.columns:
            if col not in df.columns:
                errors.append(f"Required column '{col}' is missing.")
            elif not pd.api.types.is_numeric_dtype(df[col]):
                errors.append(f"Column '{col}' must be numeric.")
            else:
                if (df[col] < 0).any():
                    count = (df[col] < 0).sum()
                    errors.append(f"Column '{col}' has {count} negative values.")
        return errors


class DateOrderRule(ValidationRule):
    def __init__(self, earlier_col: str, later_col: str):
        self.earlier_col = earlier_col
        self.later_col = later_col

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        missing = [col for col in (self.earlier_col, self.later_col) if col not in df.columns]
        if missing:
            errors.append(f"Required columns are missing: {missing}")
            return errors
        df_ = df.copy()
        for col in [self.earlier_col, self.later_col]:
            if not pd.api.types.is_datetime64_any_dtype(df_[col]):
                df_[col] = pd.to_datetime(df_[col], errors="coerce")
        mask = (df_[self.earlier_col].notna()) & (df_[self.later_col].notna()) & (df_[self.later_col] < df_[self.earlier_col])
        if mask.any():
            count = mask.sum()
            errors.append(f"'{self.later_col}' is earlier than '{self.earlier_col}' in {count} rows.")
        return errors


class RangeRule(ValidationRule):
    def __init__(self, column: str, min_val: Optional[float] = None, max_val: Optional[float] = None):
        self.column = column
        self.min_val = min_val
        self.max_val = max_val

    def validate(self, df: pd.DataFrame) -> List[str]:
        errors = []
        if self.column not in df.columns:
            errors.append(f"Required column '{self.column}' is missing.")
            return errors
        if self.min_val is not None and (df[self.column] < self.min_val).any():
            count = (df[self.column] < self.min_val).sum()
            errors.append(f"Column '{self.column}' has {count} values below {self.min_val}.")
        if self.max_val is not None and (df[self.column] > self.max_val).any():
            count = (df[self.column] > self.max_val).sum()
            errors.append(f"Column '{self.column}' has {count} values above {self.max_val}.")
        return errors


class UniqueRule(ValidationRule):
    def __init__(self, columns: List[str]):
        self.columns = columns

    def validate(self, df: pd.DataFrame) -> List[str]:
        missing = [col for col in self.columns if col not in df.columns]
        if missing:
            return [f"Key columns are missing: {missing}"]
        count = int(df.duplicated(subset=self.columns, keep=False).sum())
        if count:
            return [f"Key columns {self.columns} contain {count} duplicate rows."]
        return []
