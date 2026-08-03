"""
ETL orchestrator with performance metrics, retry logic, and quarantine support.
"""

import time
import traceback
import json
from datetime import datetime
from typing import Any, Dict, List, Optional
from pathlib import Path
import pandas as pd
import logging

from .base import BaseLoader, BaseTransformer, BaseValidator
from .config import DatasetSpec
from .extractors import create_extractor
from .transformers import (
    PipelineTransformer,
    DynamicColumnStandardiser,
    ColumnRenamer,
    TypeCaster,
    BucketingBinningTransformer,
    NumericScaler,
    DataFrameJoiner,
    PivotTransformer,
    UnpivotTransformer,
    WindowFunctionTransformer,
    ConditionalTransformation,
    DataMaskingTransformer,
    SchemaEvolutionTransformer,
    StringCleaner,
    DateParser,
    QueryFilter,
    DateRangeFilter,
    RowExclusionFilter,
    CustomerMetricAggregator,
    ProductMetricAggregator,
    RegionalAggregator,
    PaymentMethodAggregator,
    ShippingPerformanceAggregator,
    TimeSeriesAggregator,
    QuarantineDuplicateRemover,
    QuarantineNullHandler,
    QuarantineRuleFilter,
)
from .validators import CompositeValidator, ValidationRule
from .loaders import (
    StandardCSVLoader,
    CustomisedCSVLoader,
    ParquetLoader,
    SQLiteLoader,
    JSONLoader,
    MultiFormatPersister,
)
from .modeling import SchemaContractValidator
from .quarantine import QuarantineManager

log = logging.getLogger(__name__)


class ETLPipelineRunner:
    """
    Runs a single dataset through the ETL pipeline.
    Produces clean data (to configured loaders) and quarantine (CSV).
    """

    def __init__(
        self,
        spec: DatasetSpec,
        output_dir: str = "output",
        quarantine_output: Optional[str] = None,
        dry_run: bool = False,
        retry_extract: bool = True,
        retry_load: bool = True,
        max_retries: int = 3,
        version: str = "1.0",
    ):
        self.spec = spec
        self.output_dir = Path(output_dir)
        self.dry_run = dry_run
        self.retry_extract = retry_extract
        self.retry_load = retry_load
        self.max_retries = max_retries
        self.version = version
        self.run_id = f"{spec.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # Quarantine setup
        self.quarantine_manager = QuarantineManager()
        if quarantine_output is None:
            quarantine_output = str(self.output_dir / f"{spec.name}_quarantine.csv")
        self.quarantine_output = quarantine_output

        # Build components from spec
        self.extractor = create_extractor(spec)
        self.transformer = self._build_transformer(spec)
        self.validator = self._build_validator(spec)
        self.loaders = self._build_loaders(spec)

    def _build_transformer(self, spec: DatasetSpec) -> BaseTransformer:
        """Build pipeline transformer, injecting quarantine manager for dropping steps."""
        # Map of transformer type names to classes or factory functions.
        # Quarantine-aware versions are used for duplicate_remover and null_handler.
        transformer_map: Dict[str, Any] = {
            "dynamic_column_standardiser": DynamicColumnStandardiser,
            "column_renamer": ColumnRenamer,
            "type_caster": TypeCaster,
            "bucketing_binning": BucketingBinningTransformer,
            "numeric_scaler": NumericScaler,
            "dataframe_join": DataFrameJoiner,
            "pivot": PivotTransformer,
            "unpivot": UnpivotTransformer,
            "window_functions": WindowFunctionTransformer,
            "conditional_transformation": ConditionalTransformation,
            "data_masking": DataMaskingTransformer,
            "schema_evolution": SchemaEvolutionTransformer,
            "string_cleaner": StringCleaner,
            "date_parser": DateParser,
            "query_filter": QueryFilter,
            "date_range_filter": DateRangeFilter,
            "row_exclusion_filter": RowExclusionFilter,
            "customer_aggregator": CustomerMetricAggregator,
            "product_aggregator": ProductMetricAggregator,
            "regional_aggregator": RegionalAggregator,
            "payment_aggregator": PaymentMethodAggregator,
            "shipping_aggregator": ShippingPerformanceAggregator,
            "time_series_aggregator": TimeSeriesAggregator,
            # Quarantine-aware handlers
            "duplicate_remover": lambda params: QuarantineDuplicateRemover(
                self.quarantine_manager, **params
            ),
            "null_handler": lambda params: QuarantineNullHandler(
                self.quarantine_manager, **params
            ),
            "quarantine_rule": lambda params: QuarantineRuleFilter(
                self.quarantine_manager, **params
            ),
        }

        steps = []
        for t_def in spec.transforms:
            t_type = t_def.get("type")
            if t_type not in transformer_map:
                raise ValueError(f"Unknown transformer type: {t_type}")
            params = t_def.get("params", {})
            step = transformer_map[t_type]
            # If it's a factory (callable) that needs the manager, call it
            if callable(step) and t_type in (
                "duplicate_remover",
                "null_handler",
                "quarantine_rule",
            ):
                steps.append(step(params))
            else:
                steps.append(step(**params))
        return PipelineTransformer(steps)

    def _build_validator(self, spec: DatasetSpec) -> Optional[BaseValidator]:
        """Build validator from spec (if any)."""
        if not spec.validations and not spec.required and not spec.key:
            return None

        from .validators import (
            NotNullRule,
            ConditionalNotNullRule,
            AllowedValuesRule,
            NonNegativeRule,
            DateOrderRule,
            RangeRule,
            UniqueRule,
        )

        rule_map = {
            "not_null": NotNullRule,
            "conditional_not_null": ConditionalNotNullRule,
            "allowed_values": AllowedValuesRule,
            "non_negative": NonNegativeRule,
            "date_order": DateOrderRule,
            "range": RangeRule,
        }

        rules: List[ValidationRule] = []
        configured_not_null = {
            column
            for definition in spec.validations
            if definition.get("type") == "not_null"
            for column in definition.get("params", {}).get("columns", [])
        }
        implicit_required = [
            column for column in spec.required if column not in configured_not_null
        ]
        if implicit_required:
            rules.append(NotNullRule(implicit_required))
        if spec.key:
            rules.append(UniqueRule(spec.key))
        for v_def in spec.validations:
            v_type = v_def.get("type")
            if v_type not in rule_map:
                raise ValueError(f"Unknown validation type: {v_type}")
            params = v_def.get("params", {})
            rules.append(rule_map[v_type](**params))
        return CompositeValidator(rules)

    def _build_loaders(self, spec: DatasetSpec) -> List[BaseLoader]:
        """Build loaders from spec. If none, default to CSV + Parquet."""
        if spec.loaders:
            loader_map = {
                "csv": StandardCSVLoader,
                "custom_csv": CustomisedCSVLoader,
                "parquet": ParquetLoader,
                "sqlite": SQLiteLoader,
                "json": JSONLoader,
                "multi_format": MultiFormatPersister,
            }
            loaders = []
            for l_def in spec.loaders:
                l_type = l_def.get("type")
                if l_type not in loader_map:
                    raise ValueError(f"Unknown loader type: {l_type}")
                params = l_def.get("params", {})
                # Resolve output paths relative to output_dir
                params = params.copy()
                if "output_path" in params:
                    params["output_path"] = str(self.output_dir / params["output_path"])
                elif "db_path" in params:
                    params["db_path"] = str(self.output_dir / params["db_path"])
                elif "base_path" in params:
                    params["base_path"] = str(self.output_dir / params["base_path"])
                loaders.append(loader_map[l_type](**params))
            return loaders
        else:
            # Default: CSV and Parquet (no SQLite)
            base = str(self.output_dir / spec.name)
            return [
                StandardCSVLoader(f"{base}.csv"),
                ParquetLoader(f"{base}.parquet"),
            ]

    def _extract(self) -> pd.DataFrame:
        if not self.retry_extract:
            return self.extractor.extract()
        retries = 0
        while True:
            try:
                return self.extractor.extract()
            except Exception:
                retries += 1
                if retries >= self.max_retries:
                    raise
                time.sleep(2 ** (retries - 1))

    def _load(self, loader: BaseLoader, df: pd.DataFrame) -> None:
        """Load with optional retry."""
        if self.retry_load:
            retries = 0
            while retries < self.max_retries:
                try:
                    loader.load(df)
                    return
                except Exception as e:
                    retries += 1
                    if retries >= self.max_retries:
                        raise
                    log.warning(f"Load retry {retries} for {loader}: {str(e)}")
                    time.sleep(2**retries)
        else:
            loader.load(df)

    def run(self) -> Dict[str, Any]:
        """Execute the pipeline and return metrics."""
        log.info("=" * 60)
        log.info(
            f"Pipeline: {self.spec.name} (v{self.version}) | Run ID: {self.run_id}"
        )
        log.info("=" * 60)

        start_time = time.perf_counter()
        metrics: Dict[str, Any] = {
            "pipeline": self.spec.name,
            "version": self.version,
            "run_id": self.run_id,
            "status": "FAILED",
            "extracted_rows": 0,
            "transformed_rows": 0,
            "quarantined_rows": 0,
            "extract_time": 0.0,
            "transform_time": 0.0,
            "validate_time": 0.0,
            "load_time": 0.0,
            "total_time": 0.0,
            "error": None,
            "dry_run": self.dry_run,
        }

        try:
            # --- Extraction ---
            t0 = time.perf_counter()
            df = self._extract()
            extract_time = time.perf_counter() - t0
            metrics["extracted_rows"] = len(df)
            metrics["extract_time"] = round(extract_time, 4)
            log.info(f"Extracted {len(df)} rows in {extract_time:.3f}s")

            # --- Transformation (will populate quarantine manager) ---
            t0 = time.perf_counter()
            df_trans = self.transformer.transform(df)
            transform_time = time.perf_counter() - t0
            metrics["transformed_rows"] = len(df_trans)
            metrics["transform_time"] = round(transform_time, 4)
            log.info(f"Transformed to {len(df_trans)} rows in {transform_time:.3f}s")

            # --- Save quarantine (if any) ---
            quarantine_df = self.quarantine_manager.get_quarantine_df()
            metrics["quarantined_rows"] = len(quarantine_df)
            if not self.dry_run and not quarantine_df.empty:
                self.quarantine_manager.save_quarantine(self.quarantine_output)
            elif not self.dry_run:
                log.info("No rows to quarantine; skipping quarantine output.")

            # --- Schema contract enforcement ---
            if self.spec.schema:
                schema_validator = SchemaContractValidator(self.spec.schema)
                df_trans = schema_validator.enforce(df_trans)
                log.info("Schema contract validated successfully.")

            # --- Validation (on clean data) ---
            if self.validator:
                t0 = time.perf_counter()
                self.validator.validate(
                    df_trans, source_row_count=metrics["extracted_rows"]
                )
                validate_time = time.perf_counter() - t0
                metrics["validate_time"] = round(validate_time, 4)
                log.info(f"Validation passed in {validate_time:.3f}s")
            else:
                log.info("No validator configured – skipping validation.")

            # --- Load clean data (unless dry_run) ---
            total_load_time = 0.0
            if self.dry_run:
                log.info("DRY RUN – loaders skipped.")
            else:
                for idx, loader in enumerate(self.loaders, 1):
                    t0 = time.perf_counter()
                    self._load(loader, df_trans)
                    load_time = time.perf_counter() - t0
                    total_load_time += load_time
                    log.info(f"Loader {idx} completed in {load_time:.3f}s")
                metrics["load_time"] = round(total_load_time, 4)

            metrics["total_time"] = round(time.perf_counter() - start_time, 4)
            metrics["status"] = "SUCCESS"
            log.info(
                f"Pipeline {self.spec.name} finished in {metrics['total_time']:.3f}s"
            )
            return metrics

        except Exception as e:
            metrics["error"] = f"{type(e).__name__}: {str(e)}"
            metrics["total_time"] = round(time.perf_counter() - start_time, 4)
            log.error(f"Pipeline failed: {traceback.format_exc()}")
            raise
        finally:
            self._save_metrics(metrics)

    def _save_metrics(self, metrics: Dict[str, Any]) -> None:
        """Save metrics to a JSON file in the output directory."""
        metrics_path = self.output_dir / f"{self.spec.name}_metrics_{self.run_id}.json"
        metrics_path.parent.mkdir(parents=True, exist_ok=True)
        with open(metrics_path, "w") as f:
            json.dump(metrics, f, indent=2)
        log.info(f"Metrics saved to {metrics_path}")
