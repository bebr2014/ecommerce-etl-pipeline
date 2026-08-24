-- Аналитические запросы поверх витрины fact_orders / stg_order_items.
-- Рассчитаны на движок DuckDB (по умолчанию) — синтаксис почти 1-в-1 с
-- PostgreSQL, при работе с --engine postgres отличий практически нет.
--
-- Запустить всё разом:
--   python -c "import duckdb; duckdb.connect('warehouse.duckdb').sql(open('sql/analysis_queries.sql').read()).show()"
-- либо открыть warehouse.duckdb любым SQL-клиентом и выполнять по одному.

-- 1) Выручка по месяцам + рост к прошлому месяцу (оконная функция LAG)
WITH monthly AS (
    SELECT order_month, SUM(items_total) AS revenue, COUNT(*) AS orders
    FROM fact_orders
    WHERE status != 'cancelled'
    GROUP BY order_month
)
SELECT
    order_month,
    revenue,
    orders,
    ROUND(revenue / NULLIF(orders, 0), 2) AS avg_order_value,
    ROUND(
        100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
        / NULLIF(LAG(revenue) OVER (ORDER BY order_month), 0),
        1
    ) AS mom_growth_pct
FROM monthly
ORDER BY order_month;


-- 2) Топ-3 товара по выручке в каждой категории (ROW_NUMBER + PARTITION BY)
WITH product_revenue AS (
    SELECT
        p.category,
        p.product_name,
        SUM(i.line_total) AS revenue,
        SUM(i.quantity)   AS units_sold
    FROM stg_order_items i
    JOIN dim_products p ON p.product_id = i.product_id
    GROUP BY p.category, p.product_name
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC) AS rnk
    FROM product_revenue
)
SELECT category, product_name, revenue, units_sold
FROM ranked
WHERE rnk <= 3
ORDER BY category, rnk;


-- 3) Выручка и количество заказов по регионам и каналам продаж
SELECT
    region,
    channel,
    COUNT(*)                         AS orders,
    SUM(items_total)                 AS revenue,
    ROUND(AVG(items_total), 2)       AS avg_order_value
FROM fact_orders
WHERE status != 'cancelled'
GROUP BY region, channel
ORDER BY revenue DESC;


-- 4) Когортный анализ "новый / повторный" клиент по месяцу первого заказа
WITH first_order AS (
    SELECT customer_id, MIN(order_month) AS cohort_month
    FROM fact_orders
    GROUP BY customer_id
)
SELECT
    f.cohort_month,
    o.order_month,
    COUNT(DISTINCT o.customer_id) AS active_customers,
    SUM(o.items_total)            AS revenue
FROM fact_orders o
JOIN first_order f ON f.customer_id = o.customer_id
WHERE o.status != 'cancelled'
GROUP BY f.cohort_month, o.order_month
ORDER BY f.cohort_month, o.order_month;


-- 5) Данные, требующие внимания data-владельца (то, что поймал quality_checks.py)
SELECT
    order_id,
    order_date,
    items_total,
    paid_amount,
    payment_mismatch
FROM fact_orders
WHERE payment_mismatch = TRUE
ORDER BY order_date DESC
LIMIT 50;
