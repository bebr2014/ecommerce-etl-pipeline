"""
Extract: читает "сырые" CSV (имитация выгрузок из разных источников) и
делает базовую проверку на входе — что файл вообще есть и в нём есть данные.
Реальные проблемы с качеством данных (дубли, разные форматы дат, разъезд
сумм) сознательно НЕ чинятся здесь — это задача transform.py.
"""
import logging
import os

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("extract")

RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")

SOURCES = {
    "customers": "customers.csv",
    "products": "products.csv",
    "orders": "orders.csv",
    "order_items": "order_items.csv",
    "payments": "payments.csv",
}


def extract(raw_dir: str = RAW_DIR) -> dict[str, pd.DataFrame]:
    tables = {}
    for name, filename in SOURCES.items():
        path = os.path.join(raw_dir, filename)
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Не найден {path}. Сначала сгенерируйте данные: python src/generate_data.py"
            )
        df = pd.read_csv(path)
        if df.empty:
            raise ValueError(f"Источник {name} пуст — прерываю загрузку")
        log.info("extract  %-14s %5d строк, %2d колонок", name, len(df), df.shape[1])
        tables[name] = df
    return tables


if __name__ == "__main__":
    extract()
