"""
Configuration dataclasses for dataset specifications.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass(frozen=True)
class DatasetSpec:
    """
    Describes a single dataset: source, transformations, validations, etc.
    """
    name: str
    source_type: str          # "csv", "json", "parquet", "in_memory", "api"
    source_config: Dict[str, Any]   # all parameters needed for the extractor
    key: List[str] = field(default_factory=list)          # primary key columns
    required: List[str] = field(default_factory=list)     # columns that must be non‑null
    schema: Optional[Dict[str, str]] = None               # optional column -> type mapping
    transforms: List[Dict[str, Any]] = field(default_factory=list)  # transformation steps
    validations: List[Dict[str, Any]] = field(default_factory=list)  # validation rules
    loaders: List[Dict[str, Any]] = field(default_factory=list)      # loader configurations

    def __post_init__(self):
        if not self.name or not isinstance(self.name, str):
            raise ValueError("name must be a non-empty string")
        if not self.source_type:
            raise ValueError("source_type must be provided")
        if not isinstance(self.source_config, dict):
            raise TypeError("source_config must be a dictionary")
        if self.source_type != "in_memory" and not self.source_config:
            raise ValueError("source_config must be provided")
        for field_name in ("key", "required", "transforms", "validations", "loaders"):
            if not isinstance(getattr(self, field_name), list):
                raise TypeError(f"{field_name} must be a list")
        for field_name in ("transforms", "validations", "loaders"):
            for item in getattr(self, field_name):
                if not isinstance(item, dict) or not item.get("type"):
                    raise ValueError(f"Each {field_name} entry must be a mapping with a type")
