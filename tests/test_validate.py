"""Unit test pemeriksaan kualitas data."""
import pandas as pd
import pytest

from src import config
from src.validate import assert_critical_passed, run_checks


def _clean():
    rows = []
    for unit in (1, 2):
        for c in (1, 2, 3):
            row = {"unit": unit, "cycle": c,
                   "setting_1": 0.0, "setting_2": 0.0, "setting_3": 0.0}
            for s in config.SENSOR_COLS:
                row[s] = 10.0
            rows.append(row)
    return pd.DataFrame(rows)


def _by_name(results):
    return {r.check_name: r.passed for r in results.itertuples()}


def test_clean_data_passes_all():
    res = run_checks(_clean(), "train", expected_units=2)
    assert res["passed"].all()


def test_duplicate_cycle_detected():
    df = pd.concat([_clean(), _clean().iloc[[0]]], ignore_index=True)
    res = _by_name(run_checks(df, "train"))
    assert res["no_duplicate_unit_cycle"] is False or res["no_duplicate_unit_cycle"] == False  # noqa: E712


def test_non_monotonic_cycle_detected():
    df = _clean()
    df.loc[(df.unit == 1) & (df.cycle == 2), "cycle"] = 99
    res = _by_name(run_checks(df, "train"))
    assert not res["cycle_monotonic_per_unit"]


def test_null_detected_and_critical_assert_raises():
    df = _clean()
    df.loc[0, "s_2"] = None
    res = run_checks(df, "train")
    assert not _by_name(res)["no_nulls_in_telemetry"]
    with pytest.raises(ValueError):
        assert_critical_passed(res)


def test_wrong_unit_count_detected():
    res = _by_name(run_checks(_clean(), "train", expected_units=100))
    assert not res["expected_unit_count"]
