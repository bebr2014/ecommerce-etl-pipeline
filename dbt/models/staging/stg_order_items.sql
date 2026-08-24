-- Аналог clean_order_items() в src/transform.py
select
    order_item_id,
    order_id,
    product_id,
    quantity,
    unit_price,
    discount,
    round(quantity * unit_price * (1 - discount), 2) as line_total
from raw_order_items
