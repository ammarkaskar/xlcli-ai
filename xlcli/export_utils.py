"""Helpers for safely exporting query results to spreadsheet files."""

from __future__ import annotations

import pandas as pd


def _safe_spreadsheet_value(value):
    """Keep untrusted text from being interpreted as a spreadsheet formula."""
    if not isinstance(value, str):
        return value

    first_visible = value.lstrip(" \t\r\n\v\f")
    if first_visible.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def safe_spreadsheet_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with formula-leading text escaped for CSV and Excel."""
    safe = frame.copy()
    for column in safe.columns:
        if safe[column].dtype == object or pd.api.types.is_string_dtype(safe[column].dtype):
            safe[column] = safe[column].map(_safe_spreadsheet_value)
    return safe
