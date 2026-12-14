import math

import numpy as np
import pandas as pd
import pytest

from delay_radar import live_features as lf
from delay_radar import weather_words as ww


def frame(**kw):
    base = {"airline": "Delta", "direction": "departure", "month": 6, "day_of_week": 2, "sched_hour": 12,
            "temp_f": 70.0, "vis_mi": 10.0, "wind_kt": 5.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": 0}
    base.update(kw)
    return pd.DataFrame([base])


def test_new_columns_are_added_without_changing_the_input():
    df = frame()
    out = lf.add(df)
    assert set(lf.NEW) <= set(out.columns) and set(lf.NEW).isdisjoint(df.columns)
    assert len(out) == len(df)


def test_flight_category_code_agrees_with_the_words_module_on_a_grid():
    vis = [10, 6, 5, 4, 3, 2.9, 1, 0.9, 0.2, 10, 10, 10, 10, 10, 2, 0.5]
    ceil = [30000, 5000, 30000, 3500, 1000, 30000, 30000, 30000, 30000, 3001, 3000, 1000, 999, 499, 700, 200]
    got = lf.flight_cat_code(pd.Series(vis), pd.Series(ceil))
    want = [lf.CATEGORY_CODE[ww.flight_category(v, c)] for v, c in zip(vis, ceil)]
    assert got.tolist() == want


def test_flight_category_code_is_nan_only_when_both_inputs_are_missing():
    got = lf.flight_cat_code(pd.Series([np.nan, np.nan, 2.0]), pd.Series([np.nan, 800.0, np.nan]))
    assert math.isnan(got[0]) and got[1] == 2 and got[2] == 2


@pytest.mark.parametrize("kw,col,value", [
    ({"vis_mi": 2.0}, "low_vis", 1), ({"vis_mi": 3.0}, "low_vis", 0),
    ({"ceiling_ft": 900.0}, "low_ceiling", 1), ({"ceiling_ft": 1000.0}, "low_ceiling", 0),
    ({"temp_f": 32.0}, "freezing", 1), ({"temp_f": 33.0}, "freezing", 0),
    ({"temp_f": 95.0}, "hot", 1), ({"temp_f": 94.0}, "hot", 0),
    ({"day_of_week": 5}, "weekend", 1), ({"day_of_week": 4}, "weekend", 0)])
def test_flags_switch_exactly_at_their_thresholds(kw, col, value):
    assert lf.add(frame(**kw))[col].iloc[0] == value


def test_gust_spread_and_peak_wind_handle_calm_and_missing_gusts():
    out = lf.add(frame(wind_kt=10.0, gust_kt=24.0))
    assert out["gust_spread"].iloc[0] == 14 and out["wind_peak"].iloc[0] == 24
    out = lf.add(frame(wind_kt=10.0, gust_kt=0.0))
    assert out["gust_spread"].iloc[0] == 0 and out["wind_peak"].iloc[0] == 10
    out = lf.add(frame(wind_kt=np.nan, gust_kt=np.nan))
    assert out["gust_spread"].iloc[0] == 0 and out["wind_peak"].iloc[0] == 0


def test_weather_flags_count_each_kind_of_trouble_once():
    assert lf.add(frame())["weather_flags"].iloc[0] == 0
    storm = lf.add(frame(thunder=1, vis_mi=2.0, ceiling_ft=500.0, gust_kt=30.0, temp_f=20.0))
    assert storm["weather_flags"].iloc[0] == 5


def test_hour_and_month_wrap_around_the_clock_and_the_year():
    a = lf.add(frame(sched_hour=23)).iloc[0]
    b = lf.add(frame(sched_hour=0)).iloc[0]
    assert math.dist((a["hour_sin"], a["hour_cos"]), (b["hour_sin"], b["hour_cos"])) < 0.3     # 11 pm is next to midnight
    far = lf.add(frame(sched_hour=12)).iloc[0]
    assert math.dist((far["hour_sin"], far["hour_cos"]), (b["hour_sin"], b["hour_cos"])) == pytest.approx(2)
    dec, jan = lf.add(frame(month=12)).iloc[0], lf.add(frame(month=1)).iloc[0]
    assert math.dist((dec["month_sin"], dec["month_cos"]), (jan["month_sin"], jan["month_cos"])) < 0.6
    assert all(abs(lf.add(frame(sched_hour=h))["hour_sin"].iloc[0] ** 2 + lf.add(frame(sched_hour=h))["hour_cos"].iloc[0] ** 2 - 1) < 1e-9 for h in range(24))


def test_add_works_on_many_rows_with_missing_weather_and_keeps_the_index():
    df = pd.concat([frame(sched_hour=h, vis_mi=(np.nan if h % 5 == 0 else 8.0)) for h in range(24)], ignore_index=True)
    out = lf.add(df)
    assert out.index.equals(df.index) and len(out) == 24
    assert not out[[c for c in lf.NEW if c != "flight_cat"]].isna().any().any()
