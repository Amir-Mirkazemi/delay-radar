import numpy as np
import pandas as pd
import pytest

from delay_radar.config import load_config
from delay_radar.quality import DataQualityError, assert_ok, check_training

CFG = load_config()
TODAY = pd.Timestamp("2026-12-01")


def good(n_per_month=400, months=6, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for m in range(months):
        start = pd.Timestamp("2026-01-01") + pd.DateOffset(months=m)
        a = rng.choice(CFG["airlines"], n_per_month)
        delay = np.where(rng.random(n_per_month) < 0.25, 30, 0)
        rows.append(pd.DataFrame({
            "flight_date": start + pd.to_timedelta(rng.integers(0, 27, n_per_month), unit="D"),
            "airline": [x["name"] for x in a], "hub": [x["hub"] for x in a],
            "direction": rng.choice(["arrival", "departure"], n_per_month),
            "other_airport": rng.choice(["JFK", "LAX", "ORD"], n_per_month),
            "sched_hour": rng.integers(0, 24, n_per_month),
            "delay_min": delay, "delayed": (delay >= 15).astype(int)}))
    d = pd.concat(rows, ignore_index=True)
    d["month"] = d.flight_date.dt.month
    d["day_of_week"] = d.flight_date.dt.dayofweek
    return d.drop_duplicates().reset_index(drop=True)


def test_clean_data_passes():
    assert check_training(good(), CFG, TODAY) == []
    assert_ok([])


def test_missing_columns_reported():
    assert "missing columns" in check_training(good().drop(columns=["hub"]), CFG, TODAY)[0]


def test_nulls_in_required_field_flagged():
    d = good(); d.loc[:5, "airline"] = None
    assert any("airline" in p and "null" in p for p in check_training(d, CFG, TODAY))


def test_delayed_flag_must_match_minutes():
    d = good(); d.loc[0, "delayed"] = 1 - d.loc[0, "delayed"]
    assert any("does not match" in p for p in check_training(d, CFG, TODAY))


def test_wrong_hub_flagged():
    d = good(); d.loc[0, "hub"] = "ZZZ"
    assert any("not the airline's own hub" in p for p in check_training(d, CFG, TODAY))


def test_future_dates_flagged():
    d = good(); d.loc[0, "flight_date"] = pd.Timestamp("2027-06-01")
    assert any("future" in p for p in check_training(d, CFG, TODAY))


def test_truncated_month_flagged_but_newest_may_be_partial():
    d = good()
    first = d.flight_date.dt.to_period("M") == d.flight_date.dt.to_period("M").min()
    cut = d[~first | (np.arange(len(d)) % 10 == 0)]       # first month keeps ~10%
    assert any("only" in p for p in check_training(cut, CFG, TODAY))
    last = d.flight_date.dt.to_period("M") == d.flight_date.dt.to_period("M").max()
    partial = d[~last | (np.arange(len(d)) % 10 == 0)]    # newest month trimmed: allowed
    assert not any("only" in p for p in check_training(partial, CFG, TODAY))


def test_implausible_late_rate_flagged():
    d = good(); m = d.flight_date.dt.to_period("M") == d.flight_date.dt.to_period("M").min()
    d.loc[m, "delay_min"] = 60; d.loc[m, "delayed"] = 1
    assert any("late rate" in p for p in check_training(d, CFG, TODAY))


def test_assert_ok_raises_with_all_problems():
    with pytest.raises(DataQualityError) as e:
        assert_ok(["a", "b"])
    assert "- a" in str(e.value) and "- b" in str(e.value)
