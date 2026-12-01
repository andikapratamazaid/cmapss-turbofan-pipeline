"""Load: muat hasil transformasi ke PostgreSQL warehouse.

Pola ELT dua langkah:
1. DataFrame silver ditulis ke tabel staging (stg_telemetry, stg_features)
   dan hasil pemeriksaan kualitas data ke wh.dq_results.
2. Berkas SQL dijalankan: 01_schema.sql membuat tabel warehouse,
   02_marts.sql mengisi dimensi, fakta, dan mart dari staging.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

from . import config

SQL_DIR = config.PROJECT_ROOT / "sql"
KEY_COLS = ["dataset", "split", "unit", "cycle"]


def get_engine():
    return create_engine(config.DATABASE_URL)


def _run_sql_file(conn, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    conn.exec_driver_sql(sql)


def write_staging(engine, silver: dict[str, pd.DataFrame], dq: pd.DataFrame) -> None:
    combined = pd.concat([silver["train"], silver["test"]], ignore_index=True)
    telemetry_cols = KEY_COLS + config.SETTING_COLS + config.SENSOR_COLS + ["rul", "rul_capped"]
    feature_cols = [c for c in combined.columns
                    if c.endswith(f"_rmean{config.ROLLING_WINDOW}")
                    or c.endswith(f"_rstd{config.ROLLING_WINDOW}")]
    telemetry = combined[telemetry_cols].copy()
    features = combined[KEY_COLS + feature_cols].copy()
    with engine.begin() as conn:
        _run_sql_file(conn, SQL_DIR / "01_schema.sql")
        telemetry.to_sql("stg_telemetry", conn, if_exists="replace", index=False)
        features.to_sql("stg_features", conn, if_exists="replace", index=False)
        dq_out = dq.rename(columns={})[["split", "check_name", "severity", "passed", "detail"]].copy()
        dq_out.insert(0, "dataset", config.DATASET)
        dq_out.to_sql("dq_results", conn, schema="wh", if_exists="append", index=False)
    print(f"[load] staging: stg_telemetry {len(telemetry):,} baris, "
          f"stg_features {len(features):,} baris, dq {len(dq_out)} pemeriksaan")


def build_warehouse(engine) -> dict[str, int]:
    with engine.begin() as conn:
        _run_sql_file(conn, SQL_DIR / "02_marts.sql")
    counts = {}
    tables = ["dim_engine", "dim_sensor", "fact_telemetry", "fact_cycle_features",
              "mart_rul_training", "mart_engine_health", "dq_results"]
    with engine.connect() as conn:
        for t in tables:
            counts[t] = conn.exec_driver_sql(f"SELECT COUNT(*) FROM wh.{t}").scalar_one()
            print(f"[load] wh.{t}: {counts[t]:,} baris")
    return counts


def load(silver: dict[str, pd.DataFrame], dq: pd.DataFrame) -> dict[str, int]:
    engine = get_engine()
    write_staging(engine, silver, dq)
    return build_warehouse(engine)


if __name__ == "__main__":
    from .ingest import ingest
    from .transform import transform
    from .validate import run_checks

    frames = ingest()
    dq = pd.concat([run_checks(frames[s], s, expected_units=len(frames["rul"]))
                    for s in ("train", "test")], ignore_index=True)
    load(transform(frames), dq)
