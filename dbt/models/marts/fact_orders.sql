-- Витрина уровня заказа — аналог build_fact_orders() в src/transform.py,
-- выраженный декларативно средствами dbt поверх staging-моделей.
with orders as (
    select * from {{ ref('stg_orders') }}
),
items as (
    select order_id, sum(line_total) as items_total
    from {{ ref('stg_order_items') }}
    group by order_id
),
payments as (
    select order_id, sum(amount) as paid_amount
    from raw_payments
    group by order_id
),
customers as (
    select customer_id, city, region from raw_customers
)

select
    o.order_id,
    o.customer_id,
    o.order_date,
    o.status,
    o.channel,
    o.region,
    coalesce(i.items_total, 0)                         as items_total,
    p.paid_amount,
    (p.paid_amount is not null)                         as is_paid,
    (p.paid_amount is not null
        and abs(p.paid_amount - coalesce(i.items_total, 0)) > 1.0)  as payment_mismatch,
    strftime(o.order_date, '%Y-%m')                     as order_month
from orders o
left join items i on i.order_id = o.order_id
left join payments p on p.order_id = o.order_id
left join customers c on c.customer_id = o.customer_id
