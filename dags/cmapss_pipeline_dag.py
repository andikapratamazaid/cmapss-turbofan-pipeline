"""DAG Airflow: cmapss_pipeline.

Mengorkestrasi pipeline telemetri mesin turbofan NASA C-MAPSS tahap demi
tahap: ingest -> validate -> transform -> load_staging -> build_warehouse.
Setiap task memanggil fungsi yang sama dengan src/run_pipeline.py, jadi
perilaku terjadwal dan sekali tembak selalu identik.

Jadwal: harian pukul 02.00 (sesuai zona waktu deployment). Untuk muat ulang
historis, picu manual dari UI Airflow; pipeline bersifat idempotent karena
DDL memakai DROP IF EXISTS dan staging ditulis ulang setiap run.

Koneksi warehouse dibaca dari environment variable PG* (lihat src/config.py),
di Docker Compose diarahkan ke service "warehouse".
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from airflow import DAG
from airflow.operators.python import PythonOperator

from src import config
from src.ingest import ingest
from src.load import build_warehouse, get_engine, write_staging
from src.transform import transform
from src.validate import assert_critical_passed, run_checks

BRONZE = config.BRONZE_DIR


def _read_bronze(**context):
    import pandas as pd

    frames = {}
    for split in ("train", "test"):
        frames[split] = pd.read_parquet(BRONZE / f"bronze_{split}_{config.DATASET}.parquet")
    frames["rul"] = pd.read_parquet(BRONZE / f"bronze_rul_{config.DATASET}.parquet")
    return frames


def task_ingest(**context):
    ingest()


def task_validate(**context):
    import pandas as pd

    frames = _read_bronze()
    expected = len(frames["rul"])
    dq = pd.concat(
        [run_checks(frames[s], s, expected_units=expected) for s in ("train", "test")],
        ignore_index=True,
    )
    assert_critical_passed(dq)
    dq.to_parquet(BRONZE / f"dq_{config.DATASET}.parquet", index=False)


def task_transform(**context):
    import pandas as pd

    frames = _read_bronze()
    silver = transform(frames)
    for split, df in silver.items():
        df.to_parquet(BRONZE / f"silver_{split}_{config.DATASET}.parquet", index=False)


def task_load_staging(**context):
    import pandas as pd

    silver = {s: pd.read_parquet(BRONZE / f"silver_{s}_{config.DATASET}.parquet")
              for s in ("train", "test")}
    dq = pd.read_parquet(BRONZE / f"dq_{config.DATASET}.parquet")
    write_staging(get_engine(), silver, dq)


def task_build_warehouse(**context):
    counts = build_warehouse(get_engine())
    for table, n in counts.items():
        print(f"wh.{table}: {n:,} baris")


default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="cmapss_pipeline",
    description="Pipeline telemetri NASA C-MAPSS FD001 ke PostgreSQL warehouse",
    default_args=default_args,
    start_date=datetime(2026, 12, 1),
    schedule="0 2 * * *",
    catchup=False,
    tags=["cmapss", "telemetry", "warehouse"],
) as dag:
    t_ingest = PythonOperator(task_id="ingest", python_callable=task_ingest)
    t_validate = PythonOperator(task_id="validate", python_callable=task_validate)
    t_transform = PythonOperator(task_id="transform", python_callable=task_transform)
    t_load = PythonOperator(task_id="load_staging", python_callable=task_load_staging)
    t_build = PythonOperator(task_id="build_warehouse", python_callable=task_build_warehouse)

    t_ingest >> t_validate >> t_transform >> t_load >> t_build
