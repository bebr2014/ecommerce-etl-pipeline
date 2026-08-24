-- Дедупликация заказов (источник иногда присылает повторы) и разбор даты,
-- которая в raw_orders приходит в 3 разных форматах (см.
-- src/generate_data.py DATE_FORMATS) — аналог clean_orders() в
-- src/transform.py, только декларативно средствами dbt/DuckDB.
with source as (
    select
        *,
        coalesce(
            try_strptime(order_date, '%Y-%m-%d %H:%M:%S'),
            try_strptime(order_date, '%d.%m.%Y %H:%M'),
            try_strptime(order_date, '%Y-%m-%dT%H:%M:%S')
        ) as order_date_parsed
    from raw_orders
),
deduped as (
    select
        *,
        row_number() over (partition by order_id order by order_date_parsed) as rn
    from source
)
select
    order_id,
    customer_id,
    order_date_parsed as order_date,
    status,
    channel,
    region
from deduped
where rn = 1
  and order_date_parsed is not null
