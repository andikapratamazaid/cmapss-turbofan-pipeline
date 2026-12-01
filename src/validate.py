"""Validasi kualitas data (data quality checks) untuk telemetri C-MAPSS.

Setiap pemeriksaan menghasilkan satu baris hasil: nama, tingkat keparahan
(critical/warning), lolos atau tidak, dan detail angka. Pemeriksaan critical
yang gagal menghentikan pipeline, supaya data buruk tidak masuk warehouse.
"""
from __future__ import annotations

import pandas as pd

from . import config

# Sensor yang secara fisik harus selalu positif pada FD001.
POSITIVE_SENSORS = ["s_2", "s_3", "s_4", "s_7", "s_8", "s_9", "s_11", "s_13", "s_14"]


def _check(name, severity, passed, detail):
    return {"check_name": name, "severity": severity, "passed": bool(passed), "detail": detail}


def run_checks(df: pd.DataFrame, split: str, expected_units: int | None = None) -> pd.DataFrame:
    checks = []

    checks.append(_check(
        "row_count_positive", "critical", len(df) > 0,
        f"{split}: {len(df):,} baris"))

    null_cols = [c for c in config.ALL_COLS if df[c].isna().any()]
    checks.append(_check(
        "no_nulls_in_telemetry", "critical", not null_cols,
        f"kolom berisi null: {null_cols if null_cols else 'tidak ada'}"))

    dup = int(df.duplicated(subset=["unit", "cycle"]).sum())
    checks.append(_check(
        "no_duplicate_unit_cycle", "critical", dup == 0,
        f"duplikat (unit, cycle): {dup}"))

    def _monotonic(g):
        return g["cycle"].is_monotonic_increasing and g["cycle"].is_unique

    bad_units = [int(u) for u, g in df.groupby("unit") if not _monotonic(g)]
    checks.append(_check(
        "cycle_monotonic_per_unit", "critical", not bad_units,
        f"unit dengan siklus tidak urut/unik: {bad_units if bad_units else 'tidak ada'}"))

    neg = {c: int((df[c] <= 0).sum()) for c in POSITIVE_SENSORS}
    neg = {k: v for k, v in neg.items() if v > 0}
    checks.append(_check(
        "physical_sensors_positive", "warning", not neg,
        f"nilai <= 0 pada sensor fisik: {neg if neg else 'tidak ada'}"))

    if expected_units is not None:
        n_units = int(df["unit"].nunique())
        checks.append(_check(
            "expected_unit_count", "critical", n_units == expected_units,
            f"unit terdeteksi: {n_units}, diharapkan: {expected_units}"))

    result = pd.DataFrame(checks)
    result["split"] = split
    return result


def assert_critical_passed(results: pd.DataFrame) -> None:
    failed = results[(results["severity"] == "critical") & (~results["passed"])]
    if not failed.empty:
        names = ", ".join(failed["check_name"])
        raise ValueError(f"Pemeriksaan kualitas data critical gagal: {names}")


if __name__ == "__main__":
    from .ingest import ingest

    frames = ingest()
    all_results = []
    for split in ("train", "test"):
        r = run_checks(frames[split], split, expected_units=100)
        all_results.append(r)
        print(r.to_string(index=False))
    assert_critical_passed(pd.concat(all_results))
    print("[validate] semua pemeriksaan critical lolos")
