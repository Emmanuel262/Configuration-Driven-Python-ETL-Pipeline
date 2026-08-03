"""
Transformer implementations, including reusable steps and business aggregators.
"""

import pandas as pd
import hashlib
from typing import Any, Dict, List, Optional
from .base import BaseTransformer
from .quarantine import QuarantineManager
import logging

log = logging.getLogger(__name__)


class PipelineTransformer(BaseTransformer):
    """Chain multiple transformers together."""

    def __init__(self, steps: List[BaseTransformer]):
        self.steps = steps

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        log.info(f"PipelineTransformer | Executing {len(self.steps)} steps")
        for step in self.steps:
            df = step.transform(df)
        return df


# ---------- Basic Transformers ----------

class ColumnRenamer(BaseTransformer):
    def __init__(self, mapping: Dict[str, str]):
        self.mapping = mapping

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.rename(columns=self.mapping)
        log.info(f"ColumnRenamer | Renamed {list(self.mapping.keys())}")
        return df


class DynamicColumnStandardiser(BaseTransformer):
    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        old = list(df.columns)
        df.columns = (df.columns.str.strip()
                       .str.lower()
                       .str.replace(r'\s+', '_', regex=True))
        log.info(f"DynamicColumnStandardiser | Normalised columns: {old} -> {list(df.columns)}")
        return df


class TypeCaster(BaseTransformer):
    def __init__(self, type_mapping: Dict[str, Any]):
        self.type_mapping = type_mapping

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col, target in self.type_mapping.items():
            if col not in df.columns:
                continue
            if target in (float, int) or str(target).startswith(("float", "int")):
                converted = pd.to_numeric(df[col], errors="coerce")
                if target is int or str(target).startswith("int"):
                    df[col] = converted.astype("Int64" if converted.isna().any() else int)
                else:
                    df[col] = converted.astype(float)
            elif target is bool:
                values = df[col].astype("string").str.strip().str.lower()
                mapping = {"true": True, "1": True, "yes": True, "false": False, "0": False, "no": False}
                unknown = values.notna() & ~values.isin(mapping)
                if unknown.any():
                    raise ValueError(f"Column '{col}' contains values that cannot be cast to bool")
                df[col] = values.map(mapping).astype("boolean")
            else:
                df[col] = df[col].astype(target)
        log.info(f"TypeCaster | Cast columns: {list(self.type_mapping.keys())}")
        return df


class NullHandler(BaseTransformer):
    def __init__(self, fill_value: Any = None, drop_subset: Optional[List[str]] = None):
        self.fill_value = fill_value
        self.drop_subset = drop_subset

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if self.drop_subset:
            df = df.dropna(subset=self.drop_subset)
        if self.fill_value is not None:
            df = df.fillna(self.fill_value)
        log.info(f"NullHandler | Dropped nulls on {self.drop_subset}, filled with {self.fill_value}")
        return df


class DuplicateRemover(BaseTransformer):
    def __init__(self, subset: Optional[List[str]] = None, keep: str = "first"):
        self.subset = subset
        self.keep = keep

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)
        df = df.drop_duplicates(subset=self.subset, keep=self.keep)
        log.info(f"DuplicateRemover | Removed {before - len(df)} duplicates")
        return df


class StringCleaner(BaseTransformer):
    def __init__(self, columns: List[str], normalize_whitespace: bool = True):
        self.columns = columns
        self.normalize_whitespace = normalize_whitespace

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in self.columns:
            if col in df.columns:
                mask = df[col].notna()
                df.loc[mask, col] = df.loc[mask, col].astype(str).str.strip().str.lower()
                if self.normalize_whitespace:
                    df.loc[mask, col] = df.loc[mask, col].str.replace(r"\s+", "_", regex=True)
        log.info(f"StringCleaner | Cleaned columns: {self.columns}")
        return df


class DateParser(BaseTransformer):
    def __init__(self, date_configs: Dict[str, str]):
        self.date_configs = date_configs  # col -> format

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col, fmt in self.date_configs.items():
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], format=fmt, errors="coerce")
        log.info(f"DateParser | Parsed columns: {list(self.date_configs.keys())}")
        return df


class QueryFilter(BaseTransformer):
    def __init__(self, query_string: str):
        self.query_string = query_string

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)
        df = df.copy()
        df = df.query(self.query_string).copy()
        log.info(f"QueryFilter | Filtered from {before} to {len(df)} rows")
        return df


class DateRangeFilter(BaseTransformer):
    def __init__(self, date_col: str, start_date: str, end_date: str):
        self.date_col = date_col
        self.start_date = start_date
        self.end_date = end_date

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)
        if not pd.api.types.is_datetime64_any_dtype(df[self.date_col]):
            df[self.date_col] = pd.to_datetime(df[self.date_col], errors="coerce")
        mask = (df[self.date_col] >= self.start_date) & (df[self.date_col] < self.end_date)
        df = df[mask].copy()
        log.info(f"DateRangeFilter | Reduced from {before} to {len(df)} rows")
        return df


class RowExclusionFilter(BaseTransformer):
    def __init__(self, id_col: str, exclude_ids: List[Any]):
        self.id_col = id_col
        self.exclude_ids = exclude_ids

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        before = len(df)
        df = df[~df[self.id_col].isin(self.exclude_ids)].copy()
        log.info(f"RowExclusionFilter | Dropped {before - len(df)} rows")
        return df


class BucketingBinningTransformer(BaseTransformer):
    """Bucket a continuous column into category bins."""

    def __init__(
        self,
        column: str,
        bins: List[float],
        labels: Optional[List[str]] = None,
        output_col: Optional[str] = None,
        include_lowest: bool = True,
    ):
        self.column = column
        self.bins = bins
        self.labels = labels
        self.output_col = output_col or f"{column}_bucket"
        self.include_lowest = include_lowest

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.column not in df.columns:
            raise ValueError(f"Column '{self.column}' not found for bucketing")
        result = df.copy()
        values = pd.to_numeric(result[self.column], errors="coerce")
        result[self.output_col] = pd.cut(
            values,
            bins=self.bins,
            labels=self.labels,
            include_lowest=self.include_lowest,
        )
        return result


class NumericScaler(BaseTransformer):
    """Scale numeric columns using min-max or z-score strategy."""

    def __init__(
        self,
        columns: List[str],
        method: str = "minmax",
        output_suffix: str = "_scaled",
    ):
        self.columns = columns
        self.method = method.lower()
        self.output_suffix = output_suffix
        if self.method not in {"minmax", "zscore"}:
            raise ValueError("method must be 'minmax' or 'zscore'")

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        for col in self.columns:
            if col not in result.columns:
                raise ValueError(f"Column '{col}' not found for scaling")
            values = pd.to_numeric(result[col], errors="coerce")
            out_col = f"{col}{self.output_suffix}"
            if self.method == "minmax":
                min_val = values.min()
                max_val = values.max()
                denominator = max_val - min_val
                if pd.isna(denominator) or denominator == 0:
                    result[out_col] = 0.0
                else:
                    result[out_col] = (values - min_val) / denominator
            else:
                mean = values.mean()
                std = values.std(ddof=0)
                if pd.isna(std) or std == 0:
                    result[out_col] = 0.0
                else:
                    result[out_col] = (values - mean) / std
        return result


class DataFrameJoiner(BaseTransformer):
    """Join the current frame with another frame provided in config."""

    def __init__(
        self,
        right_records: List[Dict[str, Any]],
        left_on: str,
        right_on: str,
        how: str = "left",
        suffixes: Optional[List[str]] = None,
    ):
        self.right_records = right_records
        self.left_on = left_on
        self.right_on = right_on
        self.how = how
        self.suffixes = tuple(suffixes) if suffixes else ("", "_right")

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        right_df = pd.DataFrame(self.right_records)
        return df.copy().merge(
            right_df,
            how=self.how,
            left_on=self.left_on,
            right_on=self.right_on,
            suffixes=self.suffixes,
        )


class PivotTransformer(BaseTransformer):
    """Pivot rows to columns."""

    def __init__(
        self,
        index: List[str],
        columns: str,
        values: str,
        aggfunc: str = "sum",
        fill_value: Optional[Any] = None,
    ):
        self.index = index
        self.columns = columns
        self.values = values
        self.aggfunc = aggfunc
        self.fill_value = fill_value

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = pd.pivot_table(
            df.copy(),
            index=self.index,
            columns=self.columns,
            values=self.values,
            aggfunc=self.aggfunc,
            fill_value=self.fill_value,
        ).reset_index()
        result.columns = [
            "_".join([str(part) for part in col if str(part) != ""]).strip("_")
            if isinstance(col, tuple)
            else str(col)
            for col in result.columns
        ]
        return result


class UnpivotTransformer(BaseTransformer):
    """Convert wide tables to long tables."""

    def __init__(
        self,
        id_vars: List[str],
        value_vars: List[str],
        var_name: str = "variable",
        value_name: str = "value",
    ):
        self.id_vars = id_vars
        self.value_vars = value_vars
        self.var_name = var_name
        self.value_name = value_name

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        return df.copy().melt(
            id_vars=self.id_vars,
            value_vars=self.value_vars,
            var_name=self.var_name,
            value_name=self.value_name,
        )


class WindowFunctionTransformer(BaseTransformer):
    """Add common analytics window functions."""

    def __init__(
        self,
        partition_by: Optional[List[str]] = None,
        order_by: Optional[str] = None,
        rank_col: Optional[str] = None,
        cumulative_sum_col: Optional[str] = None,
        cumulative_sum_output_col: Optional[str] = None,
        moving_average_col: Optional[str] = None,
        moving_average_window: int = 3,
        moving_average_output_col: Optional[str] = None,
    ):
        self.partition_by = partition_by or []
        self.order_by = order_by
        self.rank_col = rank_col
        self.cumulative_sum_col = cumulative_sum_col
        self.cumulative_sum_output_col = cumulative_sum_output_col or "cumulative_sum"
        self.moving_average_col = moving_average_col
        self.moving_average_window = moving_average_window
        self.moving_average_output_col = moving_average_output_col or "moving_average"

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        if self.order_by:
            result = result.sort_values(self.order_by).reset_index(drop=True)

        if self.rank_col:
            if self.partition_by:
                result[f"{self.rank_col}_rank"] = result.groupby(self.partition_by)[
                    self.rank_col
                ].rank(method="dense", ascending=False)
            else:
                result[f"{self.rank_col}_rank"] = result[self.rank_col].rank(
                    method="dense", ascending=False
                )

        if self.cumulative_sum_col:
            if self.partition_by:
                result[self.cumulative_sum_output_col] = result.groupby(self.partition_by)[
                    self.cumulative_sum_col
                ].cumsum()
            else:
                result[self.cumulative_sum_output_col] = result[
                    self.cumulative_sum_col
                ].cumsum()

        if self.moving_average_col:
            if self.partition_by:
                result[self.moving_average_output_col] = (
                    result.groupby(self.partition_by)[self.moving_average_col]
                    .rolling(window=self.moving_average_window, min_periods=1)
                    .mean()
                    .reset_index(level=self.partition_by, drop=True)
                )
            else:
                result[self.moving_average_output_col] = (
                    result[self.moving_average_col]
                    .rolling(window=self.moving_average_window, min_periods=1)
                    .mean()
                )
        return result


class ConditionalTransformation(BaseTransformer):
    """Create or update a column using conditional rules."""

    def __init__(
        self,
        output_col: str,
        rules: List[Dict[str, Any]],
        default_value: Any = None,
    ):
        self.output_col = output_col
        self.rules = rules
        self.default_value = default_value

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        result[self.output_col] = self.default_value
        for rule in self.rules:
            condition = rule.get("condition")
            value = rule.get("value")
            if not condition:
                raise ValueError("Each conditional rule must include a condition")
            mask = result.eval(condition)
            result.loc[mask, self.output_col] = value
        return result


class DataMaskingTransformer(BaseTransformer):
    """Mask sensitive values in selected columns."""

    def __init__(
        self,
        columns: List[str],
        mode: str = "partial",
        visible_prefix: int = 2,
        visible_suffix: int = 2,
        mask_char: str = "*",
        hash_algorithm: str = "sha256",
    ):
        self.columns = columns
        self.mode = mode.lower()
        self.visible_prefix = visible_prefix
        self.visible_suffix = visible_suffix
        self.mask_char = mask_char
        self.hash_algorithm = hash_algorithm
        if self.mode not in {"partial", "full", "hash"}:
            raise ValueError("mode must be 'partial', 'full', or 'hash'")

    def _mask_value(self, value: Any) -> Any:
        if pd.isna(value):
            return value
        text = str(value)
        if self.mode == "full":
            return self.mask_char * max(len(text), 1)
        if self.mode == "hash":
            digest = hashlib.new(self.hash_algorithm)
            digest.update(text.encode("utf-8"))
            return digest.hexdigest()
        if len(text) <= self.visible_prefix + self.visible_suffix:
            return self.mask_char * len(text)
        hidden_len = len(text) - self.visible_prefix - self.visible_suffix
        return (
            text[: self.visible_prefix]
            + (self.mask_char * hidden_len)
            + text[-self.visible_suffix :]
        )

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        for col in self.columns:
            if col not in result.columns:
                raise ValueError(f"Column '{col}' not found for masking")
            result[col] = result[col].map(self._mask_value)
        return result


class SchemaEvolutionTransformer(BaseTransformer):
    """Handle schema drift via rename/add/drop/select operations."""

    def __init__(
        self,
        rename_map: Optional[Dict[str, str]] = None,
        add_columns: Optional[Dict[str, Any]] = None,
        drop_columns: Optional[List[str]] = None,
        select_columns: Optional[List[str]] = None,
    ):
        self.rename_map = rename_map or {}
        self.add_columns = add_columns or {}
        self.drop_columns = drop_columns or []
        self.select_columns = select_columns

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        if self.rename_map:
            result = result.rename(columns=self.rename_map)
        for col, default_value in self.add_columns.items():
            if col not in result.columns:
                result[col] = default_value
        if self.drop_columns:
            drop_existing = [col for col in self.drop_columns if col in result.columns]
            result = result.drop(columns=drop_existing)
        if self.select_columns:
            missing = [col for col in self.select_columns if col not in result.columns]
            if missing:
                raise ValueError(f"Selected schema columns are missing: {missing}")
            result = result[self.select_columns].copy()
        return result


# ---------- Business Logic & Aggregations ----------

class CustomerMetricAggregator(BaseTransformer):
    """Compute customer‑level KPIs."""

    def __init__(self, revenue_col: str = "revenue", cost_col: Optional[str] = None,
                 date_col: str = "order_date", customer_id_col: str = "customer_id"):
        self.revenue_col = revenue_col
        self.cost_col = cost_col
        self.date_col = date_col
        self.customer_id_col = customer_id_col

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if self.date_col not in df.columns:
            raise ValueError(f"Date column '{self.date_col}' not found.")
        if not pd.api.types.is_datetime64_any_dtype(df[self.date_col]):
            df[self.date_col] = pd.to_datetime(df[self.date_col], errors="coerce")

        # Basic aggregation
        agg_dict = {
            "order_id": "nunique",
            self.revenue_col: "sum"
        }
        if self.cost_col:
            agg_dict[self.cost_col] = "sum"

        cust_df = df.groupby(self.customer_id_col).agg(agg_dict).reset_index()
        cust_df.columns = [self.customer_id_col, "num_orders", "total_revenue"] + (["total_cost"] if self.cost_col else [])

        cust_df["avg_order_value"] = (cust_df["total_revenue"] / cust_df["num_orders"]).round(2)

        # Recency
        last_order = df.groupby(self.customer_id_col)[self.date_col].max().reset_index()
        last_order.columns = [self.customer_id_col, "last_order_date"]
        max_date = df[self.date_col].max()
        last_order["recency_days"] = (max_date - last_order["last_order_date"]).dt.days
        cust_df = cust_df.merge(last_order[[self.customer_id_col, "recency_days"]], on=self.customer_id_col)

        # Profit if cost available
        if self.cost_col:
            cust_df["total_profit"] = cust_df["total_revenue"] - cust_df["total_cost"]
            cust_df["profit_margin"] = (cust_df["total_profit"] / cust_df["total_revenue"]).round(4)

        log.info(f"CustomerMetricAggregator | Aggregated {len(cust_df)} customers")
        return cust_df


class ProductMetricAggregator(BaseTransformer):
    """Compute product‑level KPIs."""

    def __init__(self, product_id_col: str = "product_id", quantity_col: str = "quantity",
                 selling_price_col: str = "selling_price", cost_price_col: Optional[str] = None):
        self.product_id_col = product_id_col
        self.quantity_col = quantity_col
        self.selling_price_col = selling_price_col
        self.cost_price_col = cost_price_col

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        # Ensure revenue exists
        if "revenue" not in df.columns and self.selling_price_col in df.columns and self.quantity_col in df.columns:
            df["revenue"] = df[self.quantity_col] * df[self.selling_price_col]

        prod_df = df.groupby(self.product_id_col).agg(
            total_units_sold=(self.quantity_col, "sum"),
            total_revenue=("revenue", "sum"),
            order_count=(self.product_id_col, "size"),
        ).reset_index()

        if self.cost_price_col and self.cost_price_col in df.columns:
            df["cost_total"] = df[self.quantity_col] * df[self.cost_price_col]
            cost_sum = df.groupby(self.product_id_col)["cost_total"].sum().reset_index()
            prod_df = prod_df.merge(cost_sum, on=self.product_id_col)
            prod_df["total_cost"] = prod_df["cost_total"]
            prod_df["total_profit"] = prod_df["total_revenue"] - prod_df["total_cost"]
            prod_df["profit_margin"] = (prod_df["total_profit"] / prod_df["total_revenue"]).round(4)
            prod_df.drop("cost_total", axis=1, inplace=True)

        log.info(f"ProductMetricAggregator | Aggregated {len(prod_df)} products")
        return prod_df


class RegionalAggregator(BaseTransformer):
    def __init__(self, group_cols: List[str], revenue_col: str = "revenue",
                 quantity_col: Optional[str] = None):
        self.group_cols = group_cols
        self.revenue_col = revenue_col
        self.quantity_col = quantity_col

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        agg_dict = {self.revenue_col: "sum", "order_id": "nunique"}
        if self.quantity_col:
            agg_dict[self.quantity_col] = "sum"
        region_df = df.groupby(self.group_cols).agg(agg_dict).reset_index()
        cols = self.group_cols + ["total_revenue", "num_orders"]
        if self.quantity_col:
            cols.append("total_units")
        region_df.columns = cols
        region_df["avg_order_value"] = (region_df["total_revenue"] / region_df["num_orders"]).round(2)
        log.info(f"RegionalAggregator | Aggregated by {self.group_cols} -> {len(region_df)} regions")
        return region_df


class PaymentMethodAggregator(BaseTransformer):
    def __init__(self, payment_method_col: str = "payment_method",
                 payment_status_col: Optional[str] = None,
                 amount_col: str = "revenue"):
        self.payment_method_col = payment_method_col
        self.payment_status_col = payment_status_col
        self.amount_col = amount_col

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if self.payment_status_col and self.payment_status_col in df.columns:
            df["is_successful"] = df[self.payment_status_col].str.lower() == "success"
        else:
            df["is_successful"] = True

        method_df = df.groupby(self.payment_method_col).agg(
            total_transactions=("order_id", "count"),
            total_revenue=(self.amount_col, "sum"),
            successful_transactions=("is_successful", "sum")
        ).reset_index()
        method_df["success_rate"] = (method_df["successful_transactions"] / method_df["total_transactions"] * 100).round(1)
        method_df["avg_transaction_value"] = (method_df["total_revenue"] / method_df["total_transactions"]).round(2)
        log.info(f"PaymentMethodAggregator | Aggregated {len(method_df)} payment methods")
        return method_df


class ShippingPerformanceAggregator(BaseTransformer):
    def __init__(self, carrier_col: str = "carrier", shipping_cost_col: str = "shipping_cost",
                 delivery_date_col: str = "delivery_date", order_date_col: str = "order_date"):
        self.carrier_col = carrier_col
        self.shipping_cost_col = shipping_cost_col
        self.delivery_date_col = delivery_date_col
        self.order_date_col = order_date_col

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        for col in [self.delivery_date_col, self.order_date_col]:
            if col in df.columns and not pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = pd.to_datetime(df[col], errors="coerce")
        if self.delivery_date_col in df.columns and self.order_date_col in df.columns:
            df["delivery_days"] = (df[self.delivery_date_col] - df[self.order_date_col]).dt.days
        else:
            raise ValueError("Shipping aggregation requires order and delivery date columns")

        carrier_df = df.groupby(self.carrier_col).agg(
            total_orders=("order_id", "count"),
            avg_delivery_days=("delivery_days", "mean"),
            total_shipping_cost=(self.shipping_cost_col, "sum"),
            avg_shipping_cost=(self.shipping_cost_col, "mean")
        ).reset_index()
        carrier_df["avg_delivery_days"] = carrier_df["avg_delivery_days"].round(1)
        carrier_df["avg_shipping_cost"] = carrier_df["avg_shipping_cost"].round(2)
        log.info(f"ShippingPerformanceAggregator | Aggregated {len(carrier_df)} carriers")
        return carrier_df


class TimeSeriesAggregator(BaseTransformer):
    def __init__(self, date_col: str = "order_date", freq: str = "M",
                 group_cols: Optional[List[str]] = None,
                 agg_cols: Optional[Dict[str, str]] = None):
        self.date_col = date_col
        self.freq = freq  # D, W, M, Q, Y
        self.group_cols = group_cols or []
        self.agg_cols = agg_cols or {"revenue": "sum", "order_id": "count"}

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df[self.date_col]):
            df[self.date_col] = pd.to_datetime(df[self.date_col], errors="coerce")
        df["time_period"] = df[self.date_col].dt.to_period(self.freq).astype(str)
        group_by = ["time_period"] + self.group_cols
        ts_df = df.groupby(group_by).agg(self.agg_cols).reset_index()
        ts_df.columns = ["time_period"] + self.group_cols + list(self.agg_cols.keys())
        log.info(f"TimeSeriesAggregator | Aggregated by {group_by} with freq {self.freq}")
        return ts_df


class QuarantineDuplicateRemover(BaseTransformer):
    def __init__(self, manager: QuarantineManager, subset: Optional[List[str]] = None, keep: str = "first"):
        self.manager = manager
        self.subset = subset
        self.keep = keep

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        duplicated_mask = df.duplicated(subset=self.subset, keep=self.keep)
        if duplicated_mask.any():
            rejected = df[duplicated_mask].copy()
            self.manager.reject(rejected, f"duplicate on {self.subset}")
            df = df[~duplicated_mask].copy()
        return df


class QuarantineNullHandler(BaseTransformer):
    def __init__(self, manager: QuarantineManager, drop_subset: Optional[List[str]] = None, fill_value: Any = None):
        self.manager = manager
        self.drop_subset = drop_subset
        self.fill_value = fill_value

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.drop_subset:
            null_mask = df[self.drop_subset].isnull().any(axis=1)
            if null_mask.any():
                rejected = df[null_mask].copy()
                self.manager.reject(rejected, f"null in {self.drop_subset}")
                df = df[~null_mask].copy()
        if self.fill_value is not None:
            df = df.fillna(self.fill_value)
        return df


class QuarantineRuleFilter(BaseTransformer):
    """Reject rows that violate a configurable single-column quality rule."""

    def __init__(self, manager: QuarantineManager, column: str,
                 allowed_values: Optional[List[Any]] = None,
                 min_value: Optional[float] = None,
                 max_value: Optional[float] = None,
                 reject_null: bool = False,
                 reason: Optional[str] = None):
        self.manager = manager
        self.column = column
        self.allowed_values = allowed_values
        self.min_value = min_value
        self.max_value = max_value
        self.reject_null = reject_null
        self.reason = reason or f"quality rule failed for {column}"

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.column not in df.columns:
            raise ValueError(f"Quality-rule column '{self.column}' not found")
        values = df[self.column]
        invalid = pd.Series(False, index=df.index)
        if self.reject_null:
            invalid |= values.isna()
        if self.allowed_values is not None:
            invalid |= values.notna() & ~values.isin(self.allowed_values)
        if self.min_value is not None:
            invalid |= values.notna() & (values < self.min_value)
        if self.max_value is not None:
            invalid |= values.notna() & (values > self.max_value)
        if invalid.any():
            self.manager.reject(df[invalid].copy(), self.reason)
        return df[~invalid].copy()
