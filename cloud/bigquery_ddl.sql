-- Varian BigQuery dari sql/01_schema.sql (Pola B, lihat cloud/README.md).
-- Dataset: cmapss_wh. Tipe disesuaikan: DOUBLE PRECISION -> FLOAT64,
-- TIMESTAMPTZ -> TIMESTAMP. Partisi dan clustering mengikuti pola akses
-- utama pipeline: per subset/split, lalu per mesin dan siklus.

CREATE SCHEMA IF NOT EXISTS cmapss_wh;

CREATE OR REPLACE TABLE cmapss_wh.dim_sensor (
    sensor_col      STRING NOT NULL,
    symbol          STRING NOT NULL,
    description     STRING NOT NULL,
    unit_of_measure STRING NOT NULL
);

CREATE OR REPLACE TABLE cmapss_wh.dim_engine (
    dataset      STRING NOT NULL,
    unit         INT64 NOT NULL,
    split        STRING NOT NULL,
    total_cycles INT64 NOT NULL,
    max_rul      INT64 NOT NULL
);

CREATE OR REPLACE TABLE cmapss_wh.fact_telemetry (
    dataset    STRING NOT NULL,
    split      STRING NOT NULL,
    unit       INT64 NOT NULL,
    cycle      INT64 NOT NULL,
    setting_1  FLOAT64, setting_2 FLOAT64, setting_3 FLOAT64,
    s_1 FLOAT64, s_2 FLOAT64, s_3 FLOAT64, s_4 FLOAT64, s_5 FLOAT64,
    s_6 FLOAT64, s_7 FLOAT64, s_8 FLOAT64, s_9 FLOAT64, s_10 FLOAT64,
    s_11 FLOAT64, s_12 FLOAT64, s_13 FLOAT64, s_14 FLOAT64, s_15 FLOAT64,
    s_16 FLOAT64, s_17 FLOAT64, s_18 FLOAT64, s_19 FLOAT64, s_20 FLOAT64,
    s_21 FLOAT64,
    rul        INT64 NOT NULL,
    rul_capped INT64 NOT NULL
)
PARTITION BY RANGE_BUCKET(unit, GENERATE_ARRAY(1, 400, 100))
CLUSTER BY dataset, split, cycle;

CREATE OR REPLACE TABLE cmapss_wh.dq_results (
    run_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP(),
    dataset    STRING NOT NULL,
    split      STRING NOT NULL,
    check_name STRING NOT NULL,
    severity   STRING NOT NULL,
    passed     BOOL NOT NULL,
    detail     STRING
);

CREATE OR REPLACE TABLE cmapss_wh.mart_engine_health (
    dataset               STRING NOT NULL,
    split                 STRING NOT NULL,
    unit                  INT64 NOT NULL,
    total_cycles          INT64 NOT NULL,
    rul_at_last_cycle     INT64 NOT NULL,
    drift_s_2_pct         FLOAT64,
    drift_s_4_pct         FLOAT64,
    drift_s_7_pct         FLOAT64,
    drift_s_11_pct        FLOAT64,
    drift_s_15_pct        FLOAT64,
    dominant_drift_sensor STRING
);
