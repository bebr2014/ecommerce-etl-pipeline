# E-commerce ETL Pipeline

Учебный/портфолио-проект: batch ETL-пайплайн для условного маркетплейса —
от «сырых» выгрузок из CRM/платёжной системы/каталога товаров до чистой
витрины `fact_orders`, готовой для BI-инструмента или аналитика.

**Почему так, а не просто «SELECT из одной таблицы»:** цель — показать
весь путь данных и типичные проблемы на нём, а не просто написать SQL.
Синтетические данные специально сделаны «грязными» (дубли строк, три
разных формата дат в одной колонке, пропуски, расхождения между суммой
заказа и суммой оплаты) — это то, с чем реально сталкивается дата-инженер,
а не идеальный случай из учебника.

## Архитектура

```mermaid
flowchart LR
    subgraph Источники["Источники (имитация)"]
        A1[customers.csv<br/>CRM]
        A2[products.csv<br/>каталог]
        A3[orders.csv / order_items.csv<br/>сайт]
        A4[payments.csv<br/>платёжная система]
    end

    subgraph Pipeline["src/ — extract → transform → load"]
        E[extract.py]
        T[transform.py<br/>dedupe · парсинг дат · расчёт сумм]
        L[load.py]
    end

    W[(warehouse.duckdb<br/>или PostgreSQL)]
    Q[quality_checks.py]
    BI[BI / аналитик /<br/>ecommerce-bi-dashboard]

    A1 & A2 & A3 & A4 --> E --> T --> L --> W
    W --> Q
    W --> BI
```

Оркестрация в проде выглядела бы как DAG `extract → transform → load →
data_quality_check` — иллюстративный пример на Airflow лежит в
[`dags/etl_dag.py`](dags/etl_dag.py) (не запускается в этом репозитории,
просто показывает, как граф пайплайна ложится на оркестратор; тот же граф
стадий одинаково подходит и Dagster-ассетам).

## Быстрый старт

```bash
pip install -r requirements.txt
python src/generate_data.py          # генерирует "сырые" CSV в data/raw/
python -m src.run_pipeline           # extract -> transform -> load -> quality checks
pytest -v                            # 6 тестов на инварианты данных
```

После этого `warehouse.duckdb` — обычный файл, который можно открыть DBeaver/
DataGrip/`duckdb` CLI и погонять запросы из [`sql/analysis_queries.sql`](sql/analysis_queries.sql):
выручка по месяцам с ростом м/м (оконная функция `LAG`), топ-3 товара в
категории (`ROW_NUMBER() OVER (PARTITION BY ...)`), когортный анализ,
разрез по регионам/каналам, и отдельно — список заказов с расхождением
суммы оплаты (то, что поймал `quality_checks.py`).

### Postgres-режим (опционально)

```bash
docker compose up -d
pip install -r requirements-postgres.txt
python -m src.run_pipeline --engine postgres
```

### Бонусный dbt-слой (опционально)

Та же логика трансформаций, но декларативно на dbt — см.
[`dbt/README.md`](dbt/README.md). Основной пайплайн от него не зависит.

## Что именно показывает этот проект

- **ETL от источника до витрины**: `extract.py` → `transform.py` → `load.py`,
  идемпотентный запуск (полная перезаливка витрины).
- **Работа с «грязными» данными**: дедупликация, разбор дат в трёх форматах
  из одной колонки (`parse_mixed_dates`), явная политика для пропусков.
- **SQL**: JOIN, GROUP BY, CTE, оконные функции (`LAG`, `ROW_NUMBER() OVER
  PARTITION BY`) — в [`sql/analysis_queries.sql`](sql/analysis_queries.sql).
- **Контроль качества данных** — вынесен в отдельный модуль
  (`quality_checks.py`) и продублирован автотестами (`tests/`), которые
  гоняются в CI на каждый push ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).
  Это осознанный перенос привычки из тестирования: не верить, что данные
  «наверное в порядке», а формально это проверять.
- **Переносимость движка**: одна и та же логика пишет в DuckDB (по
  умолчанию, без сервера) или в PostgreSQL (`docker-compose.yml`).
- **Понимание оркестрации и dbt** — иллюстративные `dags/etl_dag.py` и
  `dbt/`, не обязательные для запуска основного пайплайна.

## Структура репозитория

```
src/
  generate_data.py   генератор синтетических "сырых" данных
  extract.py         чтение источников + базовая валидация
  transform.py        очистка, парсинг дат, построение fact_orders
  load.py             запись в DuckDB/Postgres
  quality_checks.py   проверки качества данных после загрузки
  run_pipeline.py     точка входа: extract -> transform -> load -> quality
sql/analysis_queries.sql   5 аналитических запросов поверх витрины
tests/                     pytest, гоняются в CI
dags/etl_dag.py             иллюстративный Airflow DAG (не исполняется в CI)
dbt/                         бонусный слой тех же трансформаций на dbt
docker-compose.yml           Postgres для "production-like" режима
```

## Ограничения (честно)

Это портфолио-проект на синтетических данных, а не продовая система:
нет инкрементальной загрузки (только full reload), нет секретов/CI-деплоя
в облако, `dags/etl_dag.py` не запускался живьём (нужен установленный
Airflow). Каждое из этих ограничений — осознанный компромисс ради того,
чтобы проект можно было честно собрать и проверить за один вечер, а не
незамеченный пробел.
