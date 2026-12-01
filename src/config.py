"""Konfigurasi pipeline C-MAPSS.

Semua nilai bisa dioverride lewat environment variable, supaya kode yang sama
jalan di laptop (PostgreSQL lokal), di Docker Compose (host = warehouse),
dan di cloud tanpa diubah.
"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.environ.get("CMAPSS_RAW_DIR", PROJECT_ROOT / "data" / "raw"))
BRONZE_DIR = Path(os.environ.get("CMAPSS_BRONZE_DIR", PROJECT_ROOT / "data" / "bronze"))
OUTPUT_DIR = Path(os.environ.get("CMAPSS_OUTPUT_DIR", PROJECT_ROOT / "outputs"))

PGHOST = os.environ.get("PGHOST", "127.0.0.1")
PGPORT = os.environ.get("PGPORT", "5432")
PGDATABASE = os.environ.get("PGDATABASE", "cmapss_wh")
PGUSER = os.environ.get("PGUSER", "postgres")
PGPASSWORD = os.environ.get("PGPASSWORD", "postgres")

DATABASE_URL = (
    f"postgresql+psycopg2://{PGUSER}:{PGPASSWORD}@{PGHOST}:{PGPORT}/{PGDATABASE}"
)

DATASET = os.environ.get("CMAPSS_DATASET", "FD001")
ROLLING_WINDOW = int(os.environ.get("CMAPSS_ROLLING_WINDOW", "10"))
RUL_CAP = int(os.environ.get("CMAPSS_RUL_CAP", "125"))

SETTING_COLS = ["setting_1", "setting_2", "setting_3"]
SENSOR_COLS = [f"s_{i}" for i in range(1, 22)]
ALL_COLS = ["unit", "cycle"] + SETTING_COLS + SENSOR_COLS

# Nama dan satuan sensor sesuai readme resmi NASA C-MAPSS.
SENSOR_INFO = {
    "s_1": ("T2", "Total temperature at fan inlet", "degR"),
    "s_2": ("T24", "Total temperature at LPC outlet", "degR"),
    "s_3": ("T30", "Total temperature at HPC outlet", "degR"),
    "s_4": ("T50", "Total temperature at LPT outlet", "degR"),
    "s_5": ("P2", "Total pressure at fan inlet", "psia"),
    "s_6": ("P15", "Total pressure in bypass duct", "psia"),
    "s_7": ("P30", "Total pressure at HPC outlet", "psia"),
    "s_8": ("Nf", "Physical fan speed", "rpm"),
    "s_9": ("Nc", "Physical core speed", "rpm"),
    "s_10": ("epr", "Engine pressure ratio (P50/P2)", "ratio"),
    "s_11": ("Ps30", "Static pressure at HPC outlet", "psia"),
    "s_12": ("phi", "Ratio of fuel flow to Ps30", "pps/psi"),
    "s_13": ("NRf", "Corrected fan speed", "rpm"),
    "s_14": ("NRc", "Corrected core speed", "rpm"),
    "s_15": ("BPR", "Bypass ratio", "ratio"),
    "s_16": ("farB", "Burner fuel-air ratio", "ratio"),
    "s_17": ("htBleed", "Bleed enthalpy", "n/a"),
    "s_18": ("Nf_dmd", "Demanded fan speed", "rpm"),
    "s_19": ("PCNfR_dmd", "Demanded corrected fan speed", "rpm"),
    "s_20": ("W31", "HPT coolant bleed", "lbm/s"),
    "s_21": ("W32", "LPT coolant bleed", "lbm/s"),
}
