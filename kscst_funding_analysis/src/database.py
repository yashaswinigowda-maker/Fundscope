"""SQLite database operations for KSCST 10-Year Funding Analysis."""
import sqlite3
from pathlib import Path
from typing import Dict
import pandas as pd


def save_to_sqlite(db_path: Path, tables: Dict[str, pd.DataFrame]) -> None:
    """Persist all processed tables into a local SQLite database."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="replace", index=False)


def load_table(db_path: Path, table_name: str) -> pd.DataFrame:
    """Read a table from the SQLite database."""
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
