"""
Автотесты пайплайна. Идея простая и знакомая по QA: не верить на слово,
что данные "наверное норм" — а формально проверить инварианты после
каждого прогона. Гоняются в CI на каждый push (см. .github/workflows/ci.yml).
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.extract import extract
from src.transform import transform
from src.load import load
from src.quality_checks import run_checks


@pytest.fixture(scope="module")
def pipeline_result(tmp_path_factory):
    raw = extract()
    clean = transform(raw)
    db_path = str(tmp_path_factory.mktemp("wh") / "warehouse.duckdb")
    wh = load(clean, engine="duckdb", path=db_path)
    yield clean, wh
    wh.close()


def test_extract_returns_all_sources():
    raw = extract()
    assert set(raw.keys()) == {"customers", "products", "orders", "order_items", "payments"}
    for name, df in raw.items():
        assert len(df) > 0, f"источник {name} пуст"


def test_no_duplicate_order_ids(pipeline_result):
    clean, _ = pipeline_result
    fact = clean["fact_orders"]
    assert fact["order_id"].is_unique, "в fact_orders есть дублирующиеся order_id"


def test_no_duplicate_customer_ids(pipeline_result):
    clean, _ = pipeline_result
    dim = clean["dim_customers"]
    assert dim["customer_id"].is_unique


def test_order_items_reference_existing_products(pipeline_result):
    clean, _ = pipeline_result
    items = clean["stg_order_items"]
    products = set(clean["dim_products"]["product_id"])
    assert set(items["product_id"]).issubset(products), "есть order_items со ссылкой на несуществующий товар"


def test_items_total_is_non_negative(pipeline_result):
    clean, _ = pipeline_result
    assert (clean["fact_orders"]["items_total"] >= 0).all()


def test_quality_checks_pass_on_clean_warehouse(pipeline_result):
    _, wh = pipeline_result
    assert run_checks(wh) is True, "критичные проверки качества данных не прошли"
