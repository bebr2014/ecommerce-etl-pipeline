# Бонусный слой: те же трансформации на dbt

Основной пайплайн (`src/`) не зависит от dbt — он гарантированно работает
через `python -m src.run_pipeline`. Этот каталог — необязательный, но
показательный слой: те же витрины, что строит `transform.py`, переписаны
как dbt-модели, потому что dbt прямо упоминается в части вакансий
(например Data Engineer / BI, Лоция).

## Структура

```
dbt/
  models/
    staging/
      stg_orders.sql        -- дедупликация + чистка дат (аналог clean_orders)
      stg_order_items.sql   -- line_total
    marts/
      fact_orders.sql       -- витрина уровня заказа (аналог build_fact_orders)
    schema.yml               -- источники + тесты (unique, not_null, relationships)
  dbt_project.yml
  profiles.yml.example
```

## Как запустить (опционально)

```bash
pip install dbt-duckdb
cd dbt
cp profiles.yml.example profiles.yml   # укажите путь к тому же warehouse.duckdb
dbt run
dbt test
```

Тесты в `schema.yml` — ровно те же инварианты, что проверяет
`src/quality_checks.py`, только выраженные средствами dbt (`unique`,
`not_null`, `relationships`) — специально, чтобы показать, что один и
тот же смысл проверок можно выразить и явным Python-кодом, и
декларативно средствами dbt.
