"""
Extractor implementations for various source types.
"""

import requests
import pandas as pd
from typing import Dict, Any, List, Union, Optional
from .config import DatasetSpec
from .base import BaseExtractor
from .utils import retry_on_exception
import logging

log = logging.getLogger(__name__)


class CSVExtractor(BaseExtractor):
    """Extract from a CSV file (local or remote with storage_options)."""

    def __init__(self, path: str, storage_options: Optional[Dict] = None,
                 read_kwargs: Optional[Dict] = None, **kwargs):
        self.path = path
        self.storage_options = storage_options or {}
        self.read_kwargs = {**(read_kwargs or {}), **kwargs}

    def extract(self) -> pd.DataFrame:
        df = pd.read_csv(self.path, storage_options=self.storage_options, **self.read_kwargs)
        log.info(f"CSVExtractor | Loaded {len(df)} rows from {self.path}")
        return df


class JSONExtractor(BaseExtractor):
    """Extract from a JSON file (or JSON lines)."""

    def __init__(self, path: str, orient: str = "records", lines: bool = False,
                 json_kwargs: Optional[Dict] = None, **kwargs):
        self.path = path
        self.orient = orient
        self.lines = lines
        self.json_kwargs = {**(json_kwargs or {}), **kwargs}

    def extract(self) -> pd.DataFrame:
        if self.lines:
            df = pd.read_json(self.path, orient=self.orient, lines=True, **self.json_kwargs)
        else:
            df = pd.read_json(self.path, orient=self.orient, **self.json_kwargs)
        log.info(f"JSONExtractor | Loaded {len(df)} rows from {self.path}")
        return df


class ParquetExtractor(BaseExtractor):
    """Extract from a Parquet file (local or remote)."""

    def __init__(self, path: str, columns: Optional[List[str]] = None,
                 storage_options: Optional[Dict] = None,
                 parquet_kwargs: Optional[Dict] = None, **kwargs):
        self.path = path
        self.columns = columns
        self.storage_options = storage_options or {}
        self.parquet_kwargs = {**(parquet_kwargs or {}), **kwargs}

    def extract(self) -> pd.DataFrame:
        df = pd.read_parquet(self.path, columns=self.columns,
                             storage_options=self.storage_options, **self.parquet_kwargs)
        log.info(f"ParquetExtractor | Loaded {len(df)} rows from {self.path}")
        return df


class InMemoryExtractor(BaseExtractor):
    """Extract from an in‑memory DataFrame or list of dicts."""

    def __init__(self, data: Union[pd.DataFrame, List[Dict]]):
        if isinstance(data, list):
            self.df = pd.DataFrame(data)
        elif isinstance(data, pd.DataFrame):
            self.df = data.copy()
        else:
            raise TypeError("data must be a pandas DataFrame or a list of records")

    def extract(self) -> pd.DataFrame:
        log.info(f"InMemoryExtractor | Returning {len(self.df)} rows")
        return self.df.copy()


class APIExtractor(BaseExtractor):
    """
    Extract from a REST API with authentication, pagination, retries.

    Configuration (source_config) expects:
      - url: str (base endpoint)
      - method: str (GET, POST, etc.) default GET
      - headers: dict (optional)
      - params: dict (optional query params)
      - auth: dict:
          type: "basic" | "bearer" | "api_key"
          and corresponding fields (username/password, token, or key_name/key_value)
          in: "header" or "query" (for api_key)
      - pagination: dict:
          type: "page" | "cursor" | "offset" | "none"
          param_name: str
          page_size: int (optional)
          max_pages: int (optional)
          cursor_path: str (for cursor type)
          offset_param: str (for offset type)
          limit_param: str (for offset type)
      - data_path: str (dot‑notation to extract the list of records, e.g., "data.items")
      - request_kwargs: additional kwargs for requests
    """

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.url = config.get("url")
        self.method = config.get("method", "GET")
        self.headers = config.get("headers", {}).copy()
        self.params = config.get("params", {}).copy()
        self.auth_config = config.get("auth")
        self.pagination_config = config.get("pagination", {"type": "none"})
        self.data_path = config.get("data_path")
        self.request_kwargs = config.get("request_kwargs", {})
        if not self.url:
            raise ValueError("API extractor requires a non-empty url")

    def _prepare_auth(self):
        """Return a requests auth tuple or modify headers/params."""
        if not self.auth_config:
            return None
        auth_type = self.auth_config.get("type")
        if auth_type == "basic":
            return (self.auth_config["username"], self.auth_config["password"])
        elif auth_type == "bearer":
            self.headers["Authorization"] = f"Bearer {self.auth_config['token']}"
        elif auth_type == "api_key":
            key_name = self.auth_config.get("key_name")
            key_value = self.auth_config.get("key_value")
            in_param = self.auth_config.get("in", "header")
            if in_param == "header":
                self.headers[key_name] = key_value
            else:
                self.params[key_name] = key_value
        return None

    @retry_on_exception(max_retries=3, delay=1.0, backoff=2.0)
    def _fetch_page(self, url: str, params: Dict) -> Dict:
        """Execute a single request and return JSON."""
        auth = self._prepare_auth()
        response = requests.request(
            method=self.method,
            url=url,
            auth=auth,
            params=params,
            headers=self.headers,
            **self.request_kwargs
        )
        response.raise_for_status()
        return response.json()

    def _extract_records(self, data: Dict) -> List[Dict]:
        """Navigate the JSON response using data_path."""
        if self.data_path:
            parts = self.data_path.split(".")
            for part in parts:
                data = data.get(part, {})
            return data if isinstance(data, list) else []
        return data if isinstance(data, list) else [data]

    def extract(self) -> pd.DataFrame:
        all_records = []
        pagination = self.pagination_config
        pag_type = pagination.get("type", "none")

        if pag_type == "none":
            data = self._fetch_page(self.url, self.params)
            all_records.extend(self._extract_records(data))

        elif pag_type == "page":
            page_param = pagination.get("param_name", "page")
            page_size = pagination.get("page_size", 100)
            max_pages = pagination.get("max_pages")
            page = 1
            while True:
                params = self.params.copy()
                params[page_param] = page
                params["limit"] = page_size  # common
                data = self._fetch_page(self.url, params)
                records = self._extract_records(data)
                if not records:
                    break
                all_records.extend(records)
                if max_pages and page >= max_pages:
                    break
                if len(records) < page_size:
                    break
                page += 1

        elif pag_type == "cursor":
            cursor_param = pagination.get("param_name", "cursor")
            cursor_path = pagination.get("cursor_path", "next_cursor")
            max_pages = pagination.get("max_pages")
            cursor = None
            page = 0
            while True:
                params = self.params.copy()
                if cursor:
                    params[cursor_param] = cursor
                data = self._fetch_page(self.url, params)
                records = self._extract_records(data)
                if not records:
                    break
                all_records.extend(records)
                page += 1
                if max_pages and page >= max_pages:
                    break
                # Extract next cursor
                next_cursor = data
                for part in cursor_path.split("."):
                    next_cursor = next_cursor.get(part, {})
                if not next_cursor:
                    break
                cursor = next_cursor

        elif pag_type == "offset":
            offset_param = pagination.get("offset_param", "offset")
            limit_param = pagination.get("limit_param", "limit")
            page_size = pagination.get("page_size", 100)
            max_pages = pagination.get("max_pages")
            offset = 0
            page = 0
            while True:
                params = self.params.copy()
                params[offset_param] = offset
                params[limit_param] = page_size
                data = self._fetch_page(self.url, params)
                records = self._extract_records(data)
                if not records:
                    break
                all_records.extend(records)
                page += 1
                if max_pages and page >= max_pages:
                    break
                if len(records) < page_size:
                    break
                offset += page_size

        else:
            raise ValueError(f"Unsupported pagination type: {pag_type}")

        df = pd.DataFrame(all_records)
        log.info(f"APIExtractor | Retrieved {len(df)} rows from {self.url}")
        return df


# Factory to create an extractor from a DatasetSpec
def create_extractor(spec: "DatasetSpec") -> BaseExtractor:
    source_type = spec.source_type
    config = spec.source_config

    if source_type == "csv":
        return CSVExtractor(**config)
    elif source_type == "json":
        return JSONExtractor(**config)
    elif source_type == "parquet":
        return ParquetExtractor(**config)
    elif source_type == "in_memory":
        if "data" not in config:
            raise ValueError("in_memory source_config requires a data field")
        return InMemoryExtractor(config["data"])
    elif source_type == "api":
        return APIExtractor(config)
    else:
        raise ValueError(f"Unknown source_type: {source_type}")
