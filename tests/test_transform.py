"""Unit test transformasi: label RUL dan fitur rolling."""
import pandas as pd
import pytest

from src import config
from src.transform import add_rolling_features, add_rul_test, add_rul_train


def _mini_train():
    rows = []
    for unit, cycles in ((1, 5), (2, 3)):
        for c in range(1, cycles + 1):
            row = {"unit": unit, "cycle": c,
                   "setting_1": 0.0, "setting_2": 0.0, "setting_3": 0.0}
            for s in config.SENSOR_COLS:
                row[s] = float(c)
            rows.append(row)
    return pd.DataFrame(rows)


def test_rul_train_counts_down_to_zero():
    df = add_rul_train(_mini_train())
    u1 = df[df.unit == 1].sort_values("cycle")["rul"].tolist()
    u2 = df[df.unit == 2].sort_values("cycle")["rul"].tolist()
    assert u1 == [4, 3, 2, 1, 0]
    assert u2 == [2, 1, 0]


def test_rul_test_uses_official_rul_at_last_cycle():
    df = _mini_train()
    rul = pd.DataFrame({"unit": [1, 2], "rul_at_last_cycle": [10, 7]})
    out = add_rul_test(df, rul)
    last1 = out[(out.unit == 1) & (out.cycle == 5)]["rul"].iloc[0]
    first1 = out[(out.unit == 1) & (out.cycle == 1)]["rul"].iloc[0]
    assert last1 == 10
    assert first1 == 14


def test_rolling_features_do_not_leak_across_units():
    df = add_rolling_features(_mini_train(), window=3)
    col = "s_1_rmean3"
    u2_first = df[(df.unit == 2) & (df.cycle == 1)][col].iloc[0]
    assert u2_first == 1.0  # hanya dari siklus mesin 2 sendiri
    u1_c3 = df[(df.unit == 1) & (df.cycle == 3)][col].iloc[0]
    assert u1_c3 == pytest.approx(2.0)  # rata-rata siklus 1,2,3


def test_rolling_std_first_row_is_zero_not_nan():
    df = add_rolling_features(_mini_train(), window=10)
    assert df["s_1_rstd10"].notna().all()
    assert df[(df.unit == 1) & (df.cycle == 1)]["s_1_rstd10"].iloc[0] == 0.0
