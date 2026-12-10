"""
query_engine.py
Executes SQL queries against a pandas DataFrame and formats the results.

Uses an isolated SQLite database with a read-only authorizer.
"""

from __future__ import annotations

from contextlib import closing
import sqlite3
import pandas as pd
from tabulate import tabulate


# ── SQL Execution ─────────────────────────────────────────────────────────────

def run_sql_on_dataframe(sql: str, df: pd.DataFrame) -> pd.DataFrame:
    """Execute read-only queries against an isolated SQLite dataset."""
    with closing(sqlite3.connect(":memory:")) as con:
        df.to_sql("df", con, index=False, if_exists="replace")
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
        def authorize(action, arg1, arg2, database, trigger):
            if action not in allowed or (action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() == "load_extension"):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        con.set_authorizer(authorize)
        return pd.read_sql_query(sql, con)


# ── Result Formatting ─────────────────────────────────────────────────────────

def format_results(df: pd.DataFrame, tablefmt: str = "rounded_outline") -> str:
    """
    Format a DataFrame as a terminal-friendly table using tabulate.

    Args:
        df:        The DataFrame to format.
        tablefmt:  Any tabulate table format string (default: rounded_outline).

    Returns:
        A formatted string ready to print.
    """
    return tabulate(
        df,
        headers="keys",
        tablefmt=tablefmt,
        showindex=False,
        numalign="right",
        stralign="left",
    )
