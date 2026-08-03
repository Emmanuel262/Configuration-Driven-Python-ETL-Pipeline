# Configuration-Driven Python ETL Pipeline: Version 3

[![CI / Tests](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/ci.yml)
[![Data Pipeline](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/data-pipeline.yml/badge.svg)](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/data-pipeline.yml)
[![CD / Release](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/cd.yml/badge.svg)](https://github.com/Emmanuel262/Configuration-Driven-Python-ETL-Pipeline/actions/workflows/cd.yml)

These badges report the latest GitHub Actions result. Select a badge to inspect
the current or most recent workflow run and its logs.

Version 3 evolves the project into a configuration-first, test-backed ETL framework
with stronger data contracts, quarantine handling, and a starter medallion modeling
layer (silver-to-gold).

It is designed to help you:
- run repeatable multi-dataset ETL from YAML config,
- isolate bad records without stopping the entire batch,
- enforce schema/quality expectations,
- generate analytics-ready tables,
- and prepare the project for CI/CD-driven delivery.

## What Version 3 adds

Compared to the Version 2 direction, Version 3 emphasizes:

| Area | Version 2 focus | Version 3 focus |
|---|---|---|
| Pipeline control | Configurable ETL with validation and quarantine | Adds schema-contract enforcement in runner |
| Modeling | Source-level and metric transformations | Adds explicit gold model builder (`dim_customer`, `dim_product`, `fact_order_item`) |
| Delivery | Test-oriented local execution | Adds CI/CD workflow templates for lint/type/test/build/security/smoke |
| Packaging | Script-first project execution | Adds `pyproject.toml` package build support |

## Architecture overview

```mermaid
flowchart LR
    A["Raw CSV, JSON, Parquet, or API"] --> B["Extract"]
    C["DatasetSpec in YAML"] -.-> B
    B --> D["Transform"]
    C -.-> D
    D --> Q["Quarantine bad rows"]
    D --> E["Schema contract and validation"]
    E --> F["Load clean data to staging"]
    F --> G["Build gold models"]
    G --> H["dim_customer, dim_product, fact_order_item"]
```

## Repository structure

```text
.
|-- .github/
|   `-- workflows/
|       |-- ci.yml
|       |-- data-pipeline.yml
|       `-- cd.yml
|-- data/                          # Sample raw inputs
|-- etl_pipeline/
|   |-- base.py
|   |-- config.py
|   |-- extractors.py
|   |-- transformers.py
|   |-- validators.py
|   |-- quarantine.py
|   |-- loaders.py
|   |-- modeling.py               # Version 3 schema + gold model helpers
|   |-- orchestrator.py
|   `-- examples/
|       `-- sample_config.yml
|-- output/
|   |-- staging/                  # Clean/staged outputs
|   `-- gold/                     # Version 3 model outputs
|-- scripts/
|   `-- build_medallion_models.py
|-- tests/
|-- main.py
|-- requirements.txt
`-- pyproject.toml
```

## Supported ETL features

### Extraction
- CSV, JSON, Parquet, in-memory, and REST API sources
- API auth modes: basic, bearer, API key
- API pagination: none, page, cursor, offset

### Transformation
- dynamic column standardization
- type casting, date parsing, string cleaning
- null and duplicate handling
- filtering (query/date range/exclusion)
- business aggregators (customer/product/region/payment/shipping/time series)
- quarantine-aware rules

### Industrial data transformation coverage

The pipeline supports the following industrial transformation types:

1. **Bucketing/Binning** via `bucketing_binning`
2. **Normalization/Standardization** via `numeric_scaler` (`minmax`, `zscore`)
3. **Aggregation** via domain aggregators (`customer_aggregator`, `product_aggregator`, `regional_aggregator`, `time_series_aggregator`)
4. **Joins and Merges** via `dataframe_join`
5. **Pivoting/Unpivoting** via `pivot` and `unpivot`
6. **Deduplication** via `duplicate_remover`
7. **Filtering** via `query_filter`, `date_range_filter`, and `row_exclusion_filter`
8. **Data Type Casting** via `type_caster`
9. **Window Functions** via `window_functions` (rank, cumulative sums, moving averages)
10. **Conditional Transformation** via `conditional_transformation`
11. **Data Masking/Obfuscation** via `data_masking` (`partial`, `full`, `hash`)
12. **Schema Evolution** via `schema_evolution` (rename/add/drop/select)

Reference configuration snippets are included in
`etl_pipeline/examples/sample_config.yml` under the commented
**Industrial transformation examples** block.

### Validation and contracts
- not-null, uniqueness, allowed-values, range, non-negative, date-order checks
- schema contract enforcement from `DatasetSpec.schema` in pipeline execution

### Loading
- CSV, custom CSV, Parquet, JSON, SQLite, and multi-format persistence

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
```

Windows PowerShell:
```bash
.venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
source .venv/bin/activate
```

Install dependencies:
```bash
python -m pip install -r requirements.txt
```

`requirements.txt` contains only runtime dependencies. Contributors can install
the test, quality, and build tools with:

```bash
python -m pip install -r requirements-dev.txt
```

Run the ETL batch from sample config:
```bash
python main.py --config etl_pipeline/examples/sample_config.yml --output-dir output
```

Dry run (skip loaders):
```bash
python main.py --config etl_pipeline/examples/sample_config.yml --output-dir output --dry-run
```

Run a single dataset:
```bash
python main.py --config etl_pipeline/examples/sample_config.yml --dataset raw_orders
```

## Gold model generation (Version 3)

After staging outputs exist, generate gold tables:

```bash
python scripts/build_medallion_models.py
```

This creates:
- `output/gold/dim_customer.csv` and `.parquet`
- `output/gold/dim_product.csv` and `.parquet`
- `output/gold/fact_order_item.csv` and `.parquet`

## Testing

Run the full test suite:

```bash
python -m pytest -q --basetemp=tmp/pytest-tmp
```

The optional PDF documentation tools are isolated in `requirements-docs.txt` so
they are not installed by routine ETL or CI jobs.

## CI/CD workflows

Included workflow templates:
- [ci.yml](./.github/workflows/ci.yml): code-focused lint, format, type-check, tests, build, and security checks
- [cd.yml](./.github/workflows/cd.yml): release ETL + package build, triggered by `v*` tags or manually
- [data-pipeline.yml](./.github/workflows/data-pipeline.yml): data-only push workflow for ingestion, transformation, and gold delivery

These are intended for branch-based review and later merge to `main`.

### Automatic push behavior

On push to `main`, `master`, or `version3`:
- **Data Pipeline workflow** runs when `data/**` or ETL sample config changes and:
  1. installs dependencies,
  2. runs `python main.py --config etl_pipeline/examples/sample_config.yml --output-dir output`,
  3. builds gold outputs via `python scripts/build_medallion_models.py`,
  4. uploads staging/gold/metrics artifacts for 14 days.

- **CI workflow** runs only when code, tests, build metadata, dependencies, or
  CI/CD workflow definitions change. A data-only push therefore does not run the
  duplicate test/build pipeline.

The **CD workflow** is reserved for `v*` release tags and manual dispatch. It
runs the full ETL, builds gold outputs and the Python package, and retains the
release artifacts for 14 days.

Important: a newly uploaded raw file is transformed automatically only if it is
already referenced by the configured dataset paths in
`etl_pipeline/examples/sample_config.yml` (or after you update that config).

## Version 3 intent

This branch/workspace is treated as Version 3:
- preserve Version 2 strengths (configuration, quarantine, resilience),
- improve data modeling direction,
- and formalize CI/CD readiness for controlled promotion to main.
