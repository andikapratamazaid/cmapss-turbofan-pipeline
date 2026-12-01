-- Skema warehouse C-MAPSS (PostgreSQL).
-- Pola ELT: Python memuat staging (stg_*), berkas SQL ini menyiapkan tabel
-- warehouse, lalu 02_marts.sql mengisi tabel fakta, dimensi, dan mart.
-- Semua DROP IF EXISTS supaya pipeline aman dijalankan ulang (idempotent).

CREATE SCHEMA IF NOT EXISTS wh;

DROP TABLE IF EXISTS wh.mart_rul_training;
DROP TABLE IF EXISTS wh.mart_engine_health;
DROP TABLE IF EXISTS wh.fact_cycle_features;
DROP TABLE IF EXISTS wh.fact_telemetry;
DROP TABLE IF EXISTS wh.dim_engine;
DROP TABLE IF EXISTS wh.dim_sensor;
DROP TABLE IF EXISTS wh.dq_results;

CREATE TABLE wh.dim_sensor (
    sensor_col      TEXT PRIMARY KEY,
    symbol          TEXT NOT NULL,
    description     TEXT NOT NULL,
    unit_of_measure TEXT NOT NULL
);

CREATE TABLE wh.dim_engine (
    dataset       TEXT NOT NULL,
    unit          INTEGER NOT NULL,
    split         TEXT NOT NULL,
    total_cycles  INTEGER NOT NULL,
    max_rul       INTEGER NOT NULL,
    PRIMARY KEY (dataset, split, unit)
);

CREATE TABLE wh.fact_telemetry (
    dataset     TEXT NOT NULL,
    split       TEXT NOT NULL,
    unit        INTEGER NOT NULL,
    cycle       INTEGER NOT NULL,
    setting_1   DOUBLE PRECISION,
    setting_2   DOUBLE PRECISION,
    setting_3   DOUBLE PRECISION,
    s_1  DOUBLE PRECISION, s_2  DOUBLE PRECISION, s_3  DOUBLE PRECISION,
    s_4  DOUBLE PRECISION, s_5  DOUBLE PRECISION, s_6  DOUBLE PRECISION,
    s_7  DOUBLE PRECISION, s_8  DOUBLE PRECISION, s_9  DOUBLE PRECISION,
    s_10 DOUBLE PRECISION, s_11 DOUBLE PRECISION, s_12 DOUBLE PRECISION,
    s_13 DOUBLE PRECISION, s_14 DOUBLE PRECISION, s_15 DOUBLE PRECISION,
    s_16 DOUBLE PRECISION, s_17 DOUBLE PRECISION, s_18 DOUBLE PRECISION,
    s_19 DOUBLE PRECISION, s_20 DOUBLE PRECISION, s_21 DOUBLE PRECISION,
    rul         INTEGER NOT NULL,
    rul_capped  INTEGER NOT NULL,
    PRIMARY KEY (dataset, split, unit, cycle)
);

-- Kolom fitur rolling dibuat oleh 02_marts.sql lewat CREATE TABLE AS,
-- karena jumlah kolomnya mengikuti daftar sensor di src/config.py.
CREATE TABLE wh.dq_results (
    run_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    dataset     TEXT NOT NULL,
    split       TEXT NOT NULL,
    check_name  TEXT NOT NULL,
    severity    TEXT NOT NULL,
    passed      BOOLEAN NOT NULL,
    detail      TEXT
);

CREATE TABLE wh.mart_rul_training (
    LIKE wh.fact_telemetry INCLUDING ALL
);

CREATE TABLE wh.mart_engine_health (
    dataset             TEXT NOT NULL,
    split               TEXT NOT NULL,
    unit                INTEGER NOT NULL,
    total_cycles        INTEGER NOT NULL,
    rul_at_last_cycle   INTEGER NOT NULL,
    drift_s_2_pct       DOUBLE PRECISION,
    drift_s_4_pct       DOUBLE PRECISION,
    drift_s_7_pct       DOUBLE PRECISION,
    drift_s_11_pct      DOUBLE PRECISION,
    drift_s_15_pct      DOUBLE PRECISION,
    dominant_drift_sensor TEXT,
    PRIMARY KEY (dataset, split, unit)
);
