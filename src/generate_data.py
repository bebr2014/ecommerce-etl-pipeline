"""
Генератор "сырых" данных — имитирует выгрузки из разных источников
(CRM, платёжная система, каталог товаров), с которыми реально приходится
иметь дело в ETL: разные форматы дат, дубликаты, пропуски, рассинхрон
между заказом и оплатой. Это намеренно — на этом тренируется этап transform.

Запуск: python src/generate_data.py [--seed 42] [--orders 6000]
"""
import argparse
import csv
import os
import random
from datetime import datetime, timedelta

from faker import Faker

REGIONS = [
    ("Калининград", "Северо-Западный"),
    ("Москва", "Центральный"),
    ("Санкт-Петербург", "Северо-Западный"),
    ("Казань", "Приволжский"),
    ("Новосибирск", "Сибирский"),
    ("Екатеринбург", "Уральский"),
    ("Краснодар", "Южный"),
    ("Владивосток", "Дальневосточный"),
]

CATEGORIES = {
    "Электроника": [("Наушники", 2500, 6900), ("Powerbank", 1500, 3900), ("Смарт-часы", 4500, 15900)],
    "Дом и сад": [("Набор кастрюль", 3200, 8900), ("Светильник", 900, 3500), ("Органайзер", 400, 1500)],
    "Одежда": [("Куртка", 3500, 9900), ("Кроссовки", 2900, 7900), ("Рюкзак", 1900, 4900)],
    "Красота": [("Крем для лица", 800, 2900), ("Фен", 1900, 5900), ("Электробритва", 2500, 6500)],
    "Спорт": [("Коврик для йоги", 900, 2200), ("Гантели", 1200, 4500), ("Термос", 700, 1900)],
    "Книги": [("Роман", 350, 900), ("Учебник", 600, 1800), ("Комикс", 400, 1100)],
}

PAYMENT_METHODS = ["card", "sbp", "cash_on_delivery", "installment"]
CHANNELS = ["web", "mobile_app", "marketplace"]
ORDER_STATUSES = ["delivered", "delivered", "delivered", "delivered", "cancelled", "returned", "processing"]


def build_products():
    products = []
    pid = 1
    for category, items in CATEGORIES.items():
        for name, lo, hi in items:
            for variant in range(1, 9):  # неск. вариантов на позицию, чтобы каталог был больше
                price = round(random.uniform(lo, hi), -1)
                cost = round(price * random.uniform(0.45, 0.7), -1)
                products.append({
                    "product_id": pid,
                    "product_name": f"{name} {variant}",
                    "category": category,
                    "price": price,
                    "cost": cost,
                })
                pid += 1
    return products


def build_customers(fake, n):
    customers = []
    for cid in range(1, n + 1):
        city, region = random.choice(REGIONS)
        signup_date = fake.date_between(start_date="-2y", end_date="-30d")
        email = fake.unique.email() if random.random() > 0.02 else ""  # ~2% пропусков — источник "грязных" данных
        customers.append({
            "customer_id": cid,
            "first_name": fake.first_name(),
            "last_name": fake.last_name(),
            "email": email,
            "city": city,
            "region": region,
            "signup_date": signup_date.isoformat(),
        })
    return customers


DATE_FORMATS = ["%Y-%m-%d %H:%M:%S", "%d.%m.%Y %H:%M", "%Y-%m-%dT%H:%M:%S"]  # источники пишут дату по-разному


def fmt_date(dt):
    return dt.strftime(random.choice(DATE_FORMATS))


def build_orders_items_payments(fake, customers, products, n_orders):
    orders, items, payments = [], [], []
    order_item_id = 1
    payment_id = 1
    start = datetime.now() - timedelta(days=450)

    for oid in range(1, n_orders + 1):
        customer = random.choice(customers)
        order_dt = start + timedelta(
            days=random.randint(0, 449), hours=random.randint(0, 23), minutes=random.randint(0, 59)
        )
        status = random.choice(ORDER_STATUSES)
        channel = random.choice(CHANNELS)

        orders.append({
            "order_id": oid,
            "customer_id": customer["customer_id"],
            "order_date": fmt_date(order_dt),
            "status": status,
            "channel": channel,
            "region": customer["region"],
        })

        n_items = random.randint(1, 4)
        chosen = random.sample(products, n_items)
        order_total = 0
        for p in chosen:
            qty = random.randint(1, 3)
            discount = random.choice([0, 0, 0, 0.1, 0.15]) if random.random() > 0.85 else 0
            unit_price = p["price"]
            items.append({
                "order_item_id": order_item_id,
                "order_id": oid,
                "product_id": p["product_id"],
                "quantity": qty,
                "unit_price": unit_price,
                "discount": discount,
            })
            order_total += round(unit_price * qty * (1 - discount), 2)
            order_item_id += 1

        # ~3% заказов намеренно без оплаты (например ещё не прошла) — для data quality проверок
        if random.random() > 0.03:
            # ~2% случаев — сумма оплаты не совпадает с суммой позиций (ошибка источника)
            amount = order_total if random.random() > 0.02 else round(order_total * random.uniform(0.5, 0.9), 2)
            paid_dt = order_dt + timedelta(minutes=random.randint(1, 120))
            payments.append({
                "payment_id": payment_id,
                "order_id": oid,
                "payment_method": random.choice(PAYMENT_METHODS),
                "amount": amount,
                "paid_at": fmt_date(paid_dt),
                "status": "success" if status != "cancelled" else random.choice(["success", "refunded"]),
            })
            payment_id += 1

    # немного дублей строк в orders — типичный артефакт повторной выгрузки из источника
    dup_sample = random.sample(orders, max(1, n_orders // 200))
    orders.extend(dup_sample)

    return orders, items, payments


def write_csv(path, rows, fieldnames):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  {path}  ({len(rows)} строк)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--customers", type=int, default=600)
    parser.add_argument("--orders", type=int, default=6000)
    parser.add_argument("--outdir", default=os.path.join(os.path.dirname(__file__), "..", "data", "raw"))
    args = parser.parse_args()

    random.seed(args.seed)
    fake = Faker("ru_RU")
    Faker.seed(args.seed)

    print("Генерирую сырые данные (имитация выгрузок из CRM / платёжки / каталога)...")
    products = build_products()
    customers = build_customers(fake, args.customers)
    orders, items, payments = build_orders_items_payments(fake, customers, products, args.orders)

    write_csv(os.path.join(args.outdir, "customers.csv"), customers,
              ["customer_id", "first_name", "last_name", "email", "city", "region", "signup_date"])
    write_csv(os.path.join(args.outdir, "products.csv"), products,
              ["product_id", "product_name", "category", "price", "cost"])
    write_csv(os.path.join(args.outdir, "orders.csv"), orders,
              ["order_id", "customer_id", "order_date", "status", "channel", "region"])
    write_csv(os.path.join(args.outdir, "order_items.csv"), items,
              ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount"])
    write_csv(os.path.join(args.outdir, "payments.csv"), payments,
              ["payment_id", "order_id", "payment_method", "amount", "paid_at", "status"])
    print("Готово.")


if __name__ == "__main__":
    main()
