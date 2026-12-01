"""Transform: dari bronze menjadi silver.

Pekerjaan transformasi:
1. Label RUL (Remaining Useful Life). Untuk data train, RUL satu baris adalah
   siklus maksimum mesin itu dikurangi siklus baris tersebut (mesin dilatih
   sampai rusak). Untuk data test, RUL baris terakhir diambil dari berkas RUL
   resmi NASA, baris sebelumnya dihitung mundur.
2. RUL dibatasi (capped) pada nilai RUL_CAP, praktik standar C-MAPSS karena
   sensor mesin sehat hampir tidak berubah di awal hidupnya.
3. Fitur rolling: rata-rata dan simpangan baku jendela ROLLING_WINDOW siklus
   untuk setiap sensor, dihitung per mesin tanpa bocor antar mesin.
"""
from __future__ import annotations

import pandas as pd

from . import config


def add_rul_train(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    max_cycle = df.groupby("unit")["cycle"].transform("max")
    df["rul"] = (max_cycle - df["cycle"]).astype(int)
    return df


def add_rul_test(df: pd.DataFrame, rul: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    max_cycle = df.groupby("unit")["cycle"].transform("max")
    df = df.merge(rul, on="unit", how="left", validate="many_to_one")
    df["rul"] = (df["rul_at_last_cycle"] + (max_cycle - df["cycle"])).astype(int)
    return df.drop(columns=["rul_at_last_cycle"])


def add_rolling_features(df: pd.DataFrame, window: int = config.ROLLING_WINDOW) -> pd.DataFrame:
    df = df.sort_values(["unit", "cycle"]).copy()
    grouped = df.groupby("unit")[config.SENSOR_COLS]
    means = grouped.transform(
        lambda s: s.rolling(window, min_periods=1).mean())
    stds = grouped.transform(
        lambda s: s.rolling(window, min_periods=1).std())
    means.columns = [f"{c}_rmean{window}" for c in config.SENSOR_COLS]
    stds.columns = [f"{c}_rstd{window}" for c in config.SENSOR_COLS]
    stds = stds.fillna(0.0)
    return pd.concat([df, means, stds], axis=1)


def transform(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = {}
    train = add_rul_train(frames["train"])
    test = add_rul_test(frames["test"], frames["rul"])
    for split, df in (("train", train), ("test", test)):
        df = add_rolling_features(df)
        df["rul_capped"] = df["rul"].clip(upper=config.RUL_CAP)
        df["dataset"] = config.DATASET
        out[split] = df
        print(f"[transform] {split}: {len(df):,} baris, "
              f"{df.shape[1]} kolom, RUL maks {df['rul'].max()}")
    return out


if __name__ == "__main__":
    from .ingest import ingest

    transform(ingest())
