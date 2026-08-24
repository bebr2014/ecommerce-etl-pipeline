"""
Transform: приводит "сырые" таблицы к чистому виду и строит витрину
fact_orders — то, с чем в реальности работает аналитик/BI-инструмент.

Сознательно воспроизведены типичные проблемы качества данных и их починка:
  - даты в разных форматах в одной колонке -> parse_mixed_dates()
  - дубли строк в orders (повторная выгрузка из источника) -> dedupe
  - пропуски в email -> явный маркер "unknown" вместо NaN
  - расхождение суммы оплаты и суммы позиций заказа -> флаг payment_mismatch
    (не выбрасываем строки, а помечаем — в реальной жизни это решение для
    аналитика/владельца данных, а не для ETL-скрипта)
"""
import logging

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)s  %(message)s")
log = logging.getLogger("transform")

DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M", "%Y-%m-%dT%H:%M:%S"]


def parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Пробует несколько форматов дат поочерёдно, пока не разберёт всю колонку."""
    result = pd.Series(pd.NaT, index=series.index)
    remaining = series.notna()
    for fmt in DATE_FORMATS:
        if not remaining.any():
            break
        parsed = pd.to_datetime(series[remaining], format=fmt, errors="coerce")
        result.loc[remaining] = result.loc[remaining].combine_first(parsed)
        remaining = result.isna() & series.notna()
    return result


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates(subset="customer_id").copy()
    df["email"] = df["email"].fillna("").replace("", "unknown@unknown.local")
    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")
    log.info("customers   %d -> %d строк после дедупликации", before, len(df))
    return df


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    before = len(df)
    df = df.drop_duplicates(subset="order_id").copy()
    df["order_date"] = parse_mixed_dates(df["order_date"])
    bad_dates = df["order_date"].isna().sum()
    if bad_dates:
        log.warning("orders      %d строк с датой, которую не удалось разобрать — отброшены", bad_dates)
    df = df.dropna(subset=["order_date"])
    log.info("orders      %d -> %d строк после дедупликации и чистки дат", before, len(df))
    return df


def clean_order_items(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["line_total"] = (df["quantity"] * df["unit_price"] * (1 - df["discount"])).round(2)
    return df


def clean_payments(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["paid_at"] = parse_mixed_dates(df["paid_at"])
    return df


def build_fact_orders(orders, order_items, payments, customers) -> pd.DataFrame:
    """Витрина уровня заказа — то, что реально пойдёт в BI-дашборд."""
    order_revenue = order_items.groupby("order_id", as_index=False)["line_total"].sum() \
        .rename(columns={"line_total": "items_total"})

    pay = payments.groupby("order_id", as_index=False).agg(
        paid_amount=("amount", "sum"), payment_method=("payment_method", "first")
    )

    fact = (
        orders
        .merge(order_revenue, on="order_id", how="left")
        .merge(pay, on="order_id", how="left")
        .merge(customers[["customer_id", "city", "region", "email"]], on="customer_id", how="left",
               suffixes=("", "_customer"))
    )

    fact["items_total"] = fact["items_total"].fillna(0)
    fact["is_paid"] = fact["paid_amount"].notna()
    fact["payment_mismatch"] = fact["is_paid"] & (
        (fact["paid_amount"] - fact["items_total"]).abs() > 1.0
    )
    fact["order_month"] = fact["order_date"].dt.to_period("M").astype(str)

    log.info(
        "fact_orders  %d заказов, из них без оплаты: %d, с расхождением суммы: %d",
        len(fact), (~fact["is_paid"]).sum(), fact["payment_mismatch"].sum(),
    )
    return fact


def transform(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    customers = clean_customers(tables["customers"])
    orders = clean_orders(tables["orders"])
    order_items = clean_order_items(tables["order_items"])
    payments = clean_payments(tables["payments"])
    products = tables["products"].drop_duplicates(subset="product_id")

    fact_orders = build_fact_orders(orders, order_items, payments, customers)

    return {
        "dim_customers": customers,
        "dim_products": products,
        "stg_order_items": order_items,
        "fact_orders": fact_orders,
    }
