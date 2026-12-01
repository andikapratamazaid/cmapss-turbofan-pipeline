"""Jalankan seluruh pipeline C-MAPSS sekali tembak, tanpa Airflow.

Urutan: ingest -> validate -> transform -> load.
Dipakai untuk muat awal dan pengujian lokal. Di produksi, DAG Airflow
memanggil fungsi yang sama tahap demi tahap.

Contoh:
    python -m src.run_pipeline
    PGHOST=warehouse PGPORT=5432 python -m src.run_pipeline
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from . import config
from .ingest import ingest
from .load import load
from .transform import transform
from .validate import assert_critical_passed, run_checks


def main() -> dict:
    started = datetime.now(timezone.utc)
    print(f"=== C-MAPSS pipeline | dataset {config.DATASET} | mulai {started.isoformat()} ===")

    frames = ingest()

    expected_units = len(frames["rul"])
    dq = pd.concat(
        [run_checks(frames[s], s, expected_units=expected_units) for s in ("train", "test")],
        ignore_index=True,
    )
    assert_critical_passed(dq)
    n_warn_fail = int(((dq["severity"] == "warning") & (~dq["passed"])).sum())
    print(f"[validate] {int(dq['passed'].sum())}/{len(dq)} pemeriksaan lolos, "
          f"{n_warn_fail} warning gagal")

    silver = transform(frames)
    counts = load(silver, dq)

    summary = {
        "dataset": config.DATASET,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "raw_rows": {s: int(len(frames[s])) for s in ("train", "test")},
        "dq_checks": {
            "total": int(len(dq)),
            "passed": int(dq["passed"].sum()),
            "warning_failed": n_warn_fail,
        },
        "warehouse_rows": counts,
    }
    config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = config.OUTPUT_DIR / "run_summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"=== selesai | ringkasan -> {out} ===")
    return summary


if __name__ == "__main__":
    main()
