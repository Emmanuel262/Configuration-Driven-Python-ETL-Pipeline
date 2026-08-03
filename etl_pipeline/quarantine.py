"""
Quarantine management: collects rejected rows with reasons.
"""

import pandas as pd
from typing import List, Dict, Any
from pathlib import Path
import logging

log = logging.getLogger(__name__)


class QuarantineManager:
    """
    Collects rows rejected during transformation with a reason.
    After processing, can export to a DataFrame or CSV.
    """

    def __init__(self):
        self._rejected: List[Dict[str, Any]] = []

    def reject(self, df: pd.DataFrame, reason: str) -> None:
        """Add all rows from the given DataFrame to quarantine with a common reason."""
        if df.empty:
            return
        for _, row in df.iterrows():
            entry = row.to_dict()
            entry["_quarantine_reason"] = reason
            self._rejected.append(entry)

    def get_quarantine_df(self) -> pd.DataFrame:
        """Return a DataFrame containing all rejected rows (with reason column)."""
        if not self._rejected:
            return pd.DataFrame(columns=["_quarantine_reason"])
        return pd.DataFrame(self._rejected)

    def save_quarantine(self, output_path: str) -> None:
        """Write the quarantine DataFrame to a CSV file."""
        df = self.get_quarantine_df()
        if not df.empty:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(output_path, index=False)
            log.info(f"QuarantineManager | Saved {len(df)} rows to {output_path}")
        else:
            log.info("QuarantineManager | No rows to quarantine; skipping output.")