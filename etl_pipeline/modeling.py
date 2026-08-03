"""Schema enforcement and a simple medallion-style modeling layer."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .loaders import ParquetLoader, StandardCSVLoader


class SchemaContractValidator:
    """Validate a DataFrame against an expected schema contract."""

    def __init__(self, schema: dict[str, str]):
        self.schema = schema

    def _normalize_expected_type(self, expected_type: str) -> str:
        normalized = (expected_type or "").strip().lower()
        aliases = {
            "str": "string",
            "string": "string",
            "varchar": "string",
            "text": "string",
            "int": "integer",
            "integer": "integer",
            "number": "numeric",
            "float": "numeric",
            "double": "numeric",
            "decimal": "numeric",
            "bool": "boolean",
            "boolean": "boolean",
            "date": "datetime",
            "datetime": "datetime",
            "timestamp": "datetime",
            "object": "object",
        }
        return aliases.get(normalized, normalized)

    def _dtype_matches(self, dtype: object, expected_type: str) -> bool:
        expected_type = self._normalize_expected_type(expected_type)
        if expected_type == "string":
            return pd.api.types.is_string_dtype(dtype) or pd.api.types.is_object_dtype(
                dtype
            )
        if expected_type == "integer":
            return (
                pd.api.types.is_integer_dtype(dtype)
                or pd.api.types.is_bool_dtype(dtype) is False
                and pd.api.types.is_numeric_dtype(dtype)
            )
        if expected_type == "numeric":
            return pd.api.types.is_numeric_dtype(dtype)
        if expected_type == "boolean":
            return pd.api.types.is_bool_dtype(dtype)
        if expected_type == "datetime":
            return pd.api.types.is_datetime64_any_dtype(dtype)
        if expected_type == "object":
            return pd.api.types.is_object_dtype(dtype)
        return True

    def validate(self, df: pd.DataFrame) -> list[str]:
        errors: list[str] = []
        for column, expected_type in self.schema.items():
            if column not in df.columns:
                errors.append(f"Required column '{column}' is missing.")
                continue
            if not self._dtype_matches(df[column].dtype, expected_type):
                errors.append(
                    f"Column '{column}' has dtype {df[column].dtype} but expected {expected_type}."
                )
        return errors

    def enforce(self, df: pd.DataFrame) -> pd.DataFrame:
        errors = self.validate(df)
        if errors:
            raise ValueError(f"Schema contract validation failed: {errors}")
        return df


class MedallionModelBuilder:
    """Create simple star-schema outputs for a small analytics mart."""

    def __init__(self, output_dir: str | Path | None = None):
        self.output_dir = Path(output_dir or "output/gold")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
        normalized = df.copy()
        normalized.columns = [
            str(col).strip().lower().replace(" ", "_").replace("-", "_")
            for col in normalized.columns
        ]
        return normalized

    def build_customer_dimension(self, customers_df: pd.DataFrame) -> pd.DataFrame:
        customers = self._normalize_columns(customers_df)
        required = ["customer_id"]
        missing = [column for column in required if column not in customers.columns]
        if missing:
            raise ValueError(f"Customer dimension requires columns: {missing}")
        dim = customers[["customer_id"]].copy()
        for column in [
            "first_name",
            "last_name",
            "email",
            "country",
            "registration_date",
        ]:
            if column in customers.columns:
                dim[column] = customers[column]
        dim = dim.reset_index(drop=True)
        dim.insert(0, "customer_sk", range(1, len(dim) + 1))
        return dim

    def build_product_dimension(self, products_df: pd.DataFrame) -> pd.DataFrame:
        products = self._normalize_columns(products_df)
        required = ["product_id"]
        missing = [column for column in required if column not in products.columns]
        if missing:
            raise ValueError(f"Product dimension requires columns: {missing}")
        dim = products[["product_id"]].copy()
        for column in ["product_name", "category", "brand", "unit_price", "cost_price"]:
            if column in products.columns:
                dim[column] = products[column]
        dim = dim.reset_index(drop=True)
        dim.insert(0, "product_sk", range(1, len(dim) + 1))
        return dim

    def build_order_item_fact(
        self,
        order_items_df: pd.DataFrame,
        orders_df: pd.DataFrame | None = None,
        customers_dim: pd.DataFrame | None = None,
        products_dim: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        order_items = self._normalize_columns(order_items_df)
        required = ["order_id", "product_id"]
        missing = [column for column in required if column not in order_items.columns]
        if missing:
            raise ValueError(f"Order item fact requires columns: {missing}")

        fact = order_items.copy()
        if orders_df is not None:
            orders = self._normalize_columns(orders_df)
            order_fields = [
                "order_id",
                "customer_id",
                "order_date",
                "order_status",
                "payment_id",
            ]
            available = [column for column in order_fields if column in orders.columns]
            if available:
                fact = fact.merge(orders[available], on="order_id", how="left")

        if customers_dim is not None:
            customers_dim = self._normalize_columns(customers_dim)
            if "customer_id" in customers_dim.columns and "customer_id" in fact.columns:
                fact = fact.merge(
                    customers_dim[["customer_id", "customer_sk"]],
                    on="customer_id",
                    how="left",
                )

        if products_dim is not None:
            products_dim = self._normalize_columns(products_dim)
            if "product_id" in products_dim.columns and "product_id" in fact.columns:
                fact = fact.merge(
                    products_dim[["product_id", "product_sk"]],
                    on="product_id",
                    how="left",
                )

        fact = fact.reset_index(drop=True)
        fact.insert(0, "order_item_sk", range(1, len(fact) + 1))
        return fact

    def build_gold_tables(
        self,
        customers_df: pd.DataFrame,
        products_df: pd.DataFrame,
        orders_df: pd.DataFrame,
        order_items_df: pd.DataFrame,
    ) -> dict[str, pd.DataFrame]:
        customers_dim = self.build_customer_dimension(customers_df)
        products_dim = self.build_product_dimension(products_df)
        order_item_fact = self.build_order_item_fact(
            order_items_df=order_items_df,
            orders_df=orders_df,
            customers_dim=customers_dim,
            products_dim=products_dim,
        )
        return {
            "dim_customer": customers_dim,
            "dim_product": products_dim,
            "fact_order_item": order_item_fact,
        }

    def save_tables(self, tables: dict[str, pd.DataFrame]) -> dict[str, str]:
        written: dict[str, str] = {}
        for name, frame in tables.items():
            csv_path = self.output_dir / f"{name}.csv"
            parquet_path = self.output_dir / f"{name}.parquet"
            StandardCSVLoader(str(csv_path)).load(frame)
            ParquetLoader(str(parquet_path)).load(frame)
            written[name] = str(parquet_path)
        return written
