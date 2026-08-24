"""
Небольшая обёртка над движком хранилища, чтобы остальной код пайплайна не
знал, пишет он в DuckDB (по умолчанию — не требует сервера, весь warehouse
это один файл) или в PostgreSQL (через docker-compose, для более
"production"-варианта запуска).
"""
import os

import pandas as pd


class Warehouse:
    def __init__(self, engine: str = "duckdb", path: str = "warehouse.duckdb", pg_dsn: str | None = None):
        self.engine = engine
        if engine == "duckdb":
            import duckdb
            self.con = duckdb.connect(path)
        elif engine == "postgres":
            from sqlalchemy import create_engine
            dsn = pg_dsn or os.environ.get(
                "DATABASE_URL", "postgresql+psycopg2://etl:etl@localhost:5432/ecommerce"
            )
            self._sa_engine = create_engine(dsn)
            self.con = self._sa_engine.connect()
        else:
            raise ValueError(f"Неизвестный движок: {engine}")

    def write_df(self, name: str, df: pd.DataFrame, if_exists: str = "replace"):
        if self.engine == "duckdb":
            self.con.execute(f"DROP TABLE IF EXISTS {name}")
            self.con.register("_tmp_df", df)
            self.con.execute(f"CREATE TABLE {name} AS SELECT * FROM _tmp_df")
            self.con.unregister("_tmp_df")
        else:
            df.to_sql(name, self.con, if_exists=if_exists, index=False)

    def read_df(self, query: str) -> pd.DataFrame:
        if self.engine == "duckdb":
            return self.con.execute(query).fetchdf()
        return pd.read_sql(query, self.con)

    def execute(self, query: str):
        if self.engine == "duckdb":
            return self.con.execute(query)
        from sqlalchemy import text
        return self.con.execute(text(query))

    def close(self):
        self.con.close()
