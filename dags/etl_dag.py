"""
Иллюстративный Airflow DAG — показывает, как этот пайплайн лёг бы в
продовую оркестрацию (ежедневный батч, ретраи, алерт на падение).

Этот файл НЕ входит в requirements.txt и не запускается в CI/тестах —
он не исполняется напрямую, а показывает понимание структуры DAG.
Чтобы реально его запустить, нужен установленный Apache Airflow
(pip install apache-airflow) и подключённая среда исполнения.

Тот же граф стадий (extract -> transform -> load -> quality checks)
одинаково ложится и на Dagster (assets extract_raw -> stg_* -> fact_orders
-> data_quality_check) — набор задач и их зависимости не привязаны к
конкретному оркестратору.
"""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.extract import extract
from src.transform import transform
from src.load import load
from src.quality_checks import run_checks

default_args = {
    "owner": "data-team",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": True,
}

with DAG(
    dag_id="ecommerce_etl_daily",
    description="Ежедневная перезаливка витрины fact_orders из CRM/платёжки/каталога",
    schedule_interval="0 3 * * *",  # каждый день в 03:00
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["ecommerce", "etl", "portfolio"],
) as dag:

    def _extract(**_):
        return extract()

    def _transform(**context):
        raw = context["ti"].xcom_pull(task_ids="extract")
        return transform(raw)

    def _load(**context):
        clean = context["ti"].xcom_pull(task_ids="transform")
        wh = load(clean, engine="postgres")
        context["ti"].xcom_push(key="warehouse_ready", value=True)
        wh.close()

    def _quality_checks(**_):
        from src.db import Warehouse
        wh = Warehouse(engine="postgres")
        passed = run_checks(wh)
        wh.close()
        if not passed:
            raise ValueError("Критичные проверки качества данных не пройдены — задача помечена как failed")

    extract_task = PythonOperator(task_id="extract", python_callable=_extract)
    transform_task = PythonOperator(task_id="transform", python_callable=_transform)
    load_task = PythonOperator(task_id="load", python_callable=_load)
    quality_task = PythonOperator(task_id="data_quality_check", python_callable=_quality_checks)

    extract_task >> transform_task >> load_task >> quality_task
