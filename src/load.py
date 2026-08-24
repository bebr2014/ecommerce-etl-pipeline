"""Load: пишет чистые таблицы в хранилище (DuckDB по умолчанию, либо Postgres)."""
import logging

import pandas as pd

from .db import Warehouse

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("load")


def load(tables: dict[str, pd.DataFrame], engine: str = "duckdb", path: str = "warehouse.duckdb") -> Warehouse:
    wh = Warehouse(engine=engine, path=path)
    for name, df in tables.items():
        wh.write_df(name, df)
        log.info("load  %-14s %5d строк -> %s", name, len(df), engine)
    return wh
