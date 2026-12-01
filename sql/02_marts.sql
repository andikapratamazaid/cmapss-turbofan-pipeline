-- Mengisi warehouse dari staging (stg_telemetry diisi src/load.py).
-- Urutan: dimensi sensor (statis), dimensi mesin, fakta telemetri,
-- fakta fitur rolling, lalu dua mart.

INSERT INTO wh.dim_sensor (sensor_col, symbol, description, unit_of_measure) VALUES
('s_1','T2','Total temperature at fan inlet','degR'),
('s_2','T24','Total temperature at LPC outlet','degR'),
('s_3','T30','Total temperature at HPC outlet','degR'),
('s_4','T50','Total temperature at LPT outlet','degR'),
('s_5','P2','Total pressure at fan inlet','psia'),
('s_6','P15','Total pressure in bypass duct','psia'),
('s_7','P30','Total pressure at HPC outlet','psia'),
('s_8','Nf','Physical fan speed','rpm'),
('s_9','Nc','Physical core speed','rpm'),
('s_10','epr','Engine pressure ratio (P50/P2)','ratio'),
('s_11','Ps30','Static pressure at HPC outlet','psia'),
('s_12','phi','Ratio of fuel flow to Ps30','pps/psi'),
('s_13','NRf','Corrected fan speed','rpm'),
('s_14','NRc','Corrected core speed','rpm'),
('s_15','BPR','Bypass ratio','ratio'),
('s_16','farB','Burner fuel-air ratio','ratio'),
('s_17','htBleed','Bleed enthalpy','n/a'),
('s_18','Nf_dmd','Demanded fan speed','rpm'),
('s_19','PCNfR_dmd','Demanded corrected fan speed','rpm'),
('s_20','W31','HPT coolant bleed','lbm/s'),
('s_21','W32','LPT coolant bleed','lbm/s');

INSERT INTO wh.dim_engine (dataset, unit, split, total_cycles, max_rul)
SELECT dataset, unit, split, COUNT(*) AS total_cycles, MAX(rul) AS max_rul
FROM stg_telemetry
GROUP BY dataset, unit, split;

INSERT INTO wh.fact_telemetry
SELECT dataset, split, unit, cycle,
       setting_1, setting_2, setting_3,
       s_1, s_2, s_3, s_4, s_5, s_6, s_7, s_8, s_9, s_10, s_11, s_12, s_13,
       s_14, s_15, s_16, s_17, s_18, s_19, s_20, s_21,
       rul, rul_capped
FROM stg_telemetry;

-- Fitur rolling: semua kolom stg_features selain kunci dan kolom telemetri.
DROP TABLE IF EXISTS wh.fact_cycle_features;
CREATE TABLE wh.fact_cycle_features AS
SELECT * FROM stg_features;

CREATE INDEX idx_features_key
    ON wh.fact_cycle_features (dataset, split, unit, cycle);

-- Mart 1: dataset siap latih model RUL (train saja, telemetri + fitur).
TRUNCATE wh.mart_rul_training;
INSERT INTO wh.mart_rul_training
SELECT * FROM wh.fact_telemetry WHERE split = 'train';

-- Mart 2: kesehatan per mesin. Drift adalah perubahan rata-rata sensor pada
-- 10 siklus terakhir dibanding 10 siklus pertama, dalam persen. Sensor yang
-- dipantau: s_2, s_4, s_7, s_11, s_15 (temperatur, tekanan, bypass ratio),
-- yang secara fisik paling responsif terhadap degradasi turbofan.
TRUNCATE wh.mart_engine_health;
WITH ranked AS (
    SELECT dataset, split, unit, cycle, rul,
           s_2, s_4, s_7, s_11, s_15,
           ROW_NUMBER() OVER (PARTITION BY dataset, split, unit ORDER BY cycle) AS rn_asc,
           ROW_NUMBER() OVER (PARTITION BY dataset, split, unit ORDER BY cycle DESC) AS rn_desc
    FROM wh.fact_telemetry
),
head10 AS (
    SELECT dataset, split, unit,
           AVG(s_2) AS h2, AVG(s_4) AS h4, AVG(s_7) AS h7,
           AVG(s_11) AS h11, AVG(s_15) AS h15
    FROM ranked WHERE rn_asc <= 10 GROUP BY dataset, split, unit
),
tail10 AS (
    SELECT dataset, split, unit,
           AVG(s_2) AS t2, AVG(s_4) AS t4, AVG(s_7) AS t7,
           AVG(s_11) AS t11, AVG(s_15) AS t15
    FROM ranked WHERE rn_desc <= 10 GROUP BY dataset, split, unit
),
lastrow AS (
    SELECT dataset, split, unit, MAX(cycle) AS total_cycles,
           (ARRAY_AGG(rul ORDER BY cycle DESC))[1] AS rul_at_last_cycle
    FROM ranked GROUP BY dataset, split, unit
),
drift AS (
    SELECT l.dataset, l.split, l.unit, l.total_cycles, l.rul_at_last_cycle,
           100.0 * (t.t2 - h.h2) / NULLIF(h.h2, 0) AS d2,
           100.0 * (t.t4 - h.h4) / NULLIF(h.h4, 0) AS d4,
           100.0 * (t.t7 - h.h7) / NULLIF(h.h7, 0) AS d7,
           100.0 * (t.t11 - h.h11) / NULLIF(h.h11, 0) AS d11,
           100.0 * (t.t15 - h.h15) / NULLIF(h.h15, 0) AS d15
    FROM lastrow l
    JOIN head10 h USING (dataset, split, unit)
    JOIN tail10 t USING (dataset, split, unit)
)
INSERT INTO wh.mart_engine_health
SELECT dataset, split, unit, total_cycles, rul_at_last_cycle,
       d2, d4, d7, d11, d15,
       CASE GREATEST(ABS(d2), ABS(d4), ABS(d7), ABS(d11), ABS(d15))
           WHEN ABS(d2) THEN 's_2'
           WHEN ABS(d4) THEN 's_4'
           WHEN ABS(d7) THEN 's_7'
           WHEN ABS(d11) THEN 's_11'
           ELSE 's_15'
       END AS dominant_drift_sensor
FROM drift;
