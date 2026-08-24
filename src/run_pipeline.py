"""
Точка входа: extract -> transform -> load -> quality checks.
Идемпотентно: таблицы каждый раз пересоздаются (DROP + CREATE), повторный
запуск не плодит дубли — это осознанный выбор для батч-пайплайна такого
масштаба (полная перезаливка витрины, а не инкрементальная загрузка).

Использование:
    python -m src.run_pipeline                       # DuckDB, файл warehouse.duckdb
    python -m src.run_pipeline --engine postgres      # Postgres из DATABASE_URL / docker-compose
"""
import argparse
import logging
import sys
import time

from .extract import extract
from .transform import transform
from .load import load
from .quality_checks import run_checks

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("pipeline")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=["duckdb", "postgres"], default="duckdb")
    parser.add_argument("--path", default="warehouse.duckdb", help="путь к файлу DuckDB")
    parser.add_argument("--fail-on-quality", action="store_true",
                         help="завершить с ошибкой, если не прошла критичная проверка качества данных")
    args = parser.parse_args()

    t0 = time.time()
    log.info("=== EXTRACT ===")
    raw = extract()

    log.info("=== TRANSFORM ===")
    clean = transform(raw)

    log.info("=== LOAD (%s) ===", args.engine)
    # Пишем и чистые витрины, и "сырые" таблицы (с префиксом raw_) — вторые
    # нужны только тем, кто захочет прогнать бонусный dbt-слой (dbt/) поверх
    # того же warehouse.duckdb; основной пайплайн их не читает обратно.
    raw_prefixed = {f"raw_{name}": df for name, df in raw.items()}
    wh = load({**clean, **raw_prefixed}, engine=args.engine, path=args.path)

    log.info("=== DATA QUALITY ===")
    passed = run_checks(wh)
    wh.close()

    log.info("Пайплайн завершён за %.1fс", time.time() - t0)

    if args.fail_on_quality and not passed:
        log.error("Критичные проверки качества данных не пройдены — завершаю с ошибкой")
        sys.exit(1)


if __name__ == "__main__":
    main()
