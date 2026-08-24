"""
Проверки качества данных после загрузки — привычка из тестирования, только
объект теперь не UI, а таблицы. Каждая проверка возвращает (название, ok,
подробности); в конце печатается отчёт и, если критичная проверка не
прошла, скрипт завершается с ненулевым кодом (удобно дергать из CI).
"""
import logging
import sys

from .db import Warehouse

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("quality_checks")


CHECKS = [
    (
        "fact_orders: нет дублей order_id",
        "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM fact_orders",
        True,
    ),
    (
        "fact_orders: нет отрицательной суммы заказа",
        "SELECT COUNT(*) FROM fact_orders WHERE items_total < 0",
        True,
    ),
    (
        "stg_order_items: нет строк с quantity <= 0",
        "SELECT COUNT(*) FROM stg_order_items WHERE quantity <= 0",
        True,
    ),
    (
        "stg_order_items: все product_id существуют в dim_products",
        """SELECT COUNT(*) FROM stg_order_items i
           LEFT JOIN dim_products p ON i.product_id = p.product_id
           WHERE p.product_id IS NULL""",
        True,
    ),
    (
        "dim_customers: нет дублей customer_id",
        "SELECT COUNT(*) - COUNT(DISTINCT customer_id) FROM dim_customers",
        True,
    ),
    # Ниже — не критичные, а "наблюдательные" проверки: в реальных данных такое
    # бывает всегда, важно не падать, а знать масштаб проблемы.
    (
        "fact_orders: доля заказов без оплаты (informational)",
        "SELECT ROUND(100.0 * SUM(CASE WHEN NOT is_paid THEN 1 ELSE 0 END) / COUNT(*), 1) FROM fact_orders",
        False,
    ),
    (
        "fact_orders: доля заказов с расхождением суммы оплаты (informational)",
        "SELECT ROUND(100.0 * SUM(CASE WHEN payment_mismatch THEN 1 ELSE 0 END) / COUNT(*), 1) FROM fact_orders",
        False,
    ),
]


def run_checks(wh: Warehouse) -> bool:
    all_critical_passed = True
    print("\n=== Отчёт о качестве данных ===")
    for name, query, is_critical in CHECKS:
        value = wh.read_df(query).iloc[0, 0]
        if is_critical:
            ok = (value == 0)
            status = "OK " if ok else "FAIL"
            print(f"[{status}] {name}: {value}")
            if not ok:
                all_critical_passed = False
        else:
            print(f"[INFO] {name}: {value}%")
    print("================================\n")
    return all_critical_passed


if __name__ == "__main__":
    wh = Warehouse(engine="duckdb", path="warehouse.duckdb")
    passed = run_checks(wh)
    wh.close()
    sys.exit(0 if passed else 1)
