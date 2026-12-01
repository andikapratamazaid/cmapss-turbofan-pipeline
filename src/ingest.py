"""Ingest: baca berkas teks mentah NASA C-MAPSS, simpan sebagai bronze Parquet.

Bronze berarti data disimpan apa adanya (26 kolom asli) plus metadata muat:
nama berkas sumber, subset (train/test), dan waktu muat. Tidak ada perubahan
nilai pada tahap ini.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import pandas as pd

from . import config


def _file_md5(path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_raw_file(path, split: str) -> pd.DataFrame:
    df = pd.read_csv(path, sep=r"\s+", header=None, names=config.ALL_COLS)
    df["unit"] = df["unit"].astype(int)
    df["cycle"] = df["cycle"].astype(int)
    df["split"] = split
    df["source_file"] = path.name
    df["source_md5"] = _file_md5(path)
    df["loaded_at"] = datetime.now(timezone.utc)
    return df


def read_rul_file(path) -> pd.DataFrame:
    rul = pd.read_csv(path, header=None, names=["rul_at_last_cycle"])
    rul["unit"] = range(1, len(rul) + 1)
    return rul[["unit", "rul_at_last_cycle"]]


def ingest(dataset: str = config.DATASET) -> dict[str, pd.DataFrame]:
    """Baca train, test, dan RUL untuk satu subset FD00x. Kembalikan dict DataFrame."""
    config.BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    frames = {}
    for split in ("train", "test"):
        path = config.RAW_DIR / f"{split}_{dataset}.txt"
        df = read_raw_file(path, split)
        out = config.BRONZE_DIR / f"bronze_{split}_{dataset}.parquet"
        df.to_parquet(out, index=False)
        frames[split] = df
        print(f"[ingest] {path.name}: {len(df):,} baris -> {out.name}")
    rul = read_rul_file(config.RAW_DIR / f"RUL_{dataset}.txt")
    rul.to_parquet(config.BRONZE_DIR / f"bronze_rul_{dataset}.parquet", index=False)
    frames["rul"] = rul
    print(f"[ingest] RUL_{dataset}.txt: {len(rul):,} mesin")
    return frames


if __name__ == "__main__":
    ingest()
