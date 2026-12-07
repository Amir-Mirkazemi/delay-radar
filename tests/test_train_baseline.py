import numpy as np
import pandas as pd
from delay_radar.train_baseline import split_by_day, evaluate


def fake(n=6000):
    rng = np.random.default_rng(0)
    d = pd.DataFrame({
        "flight_date": pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 120, n), unit="D"),
        "airline": rng.choice(["Delta", "American"], n), "hub": "ATL",
        "direction": rng.choice(["arrival", "departure"], n),
        "other_airport": rng.choice(["JFK", "LAX", "ORD"], n),
        "sched_hour": rng.integers(5, 23, n)})
    d["month"] = d.flight_date.dt.month; d["day_of_week"] = d.flight_date.dt.dayofweek
    p = 0.1 + 0.03 * (d.sched_hour - 5)  # later in day -> more delays (a learnable signal)
    d["delayed"] = (rng.random(n) < p).astype(int); d["delay_min"] = d.delayed * 30
    return d


def test_split_never_shares_a_day():
    tr, te = split_by_day(fake())
    assert set(tr.flight_date.dt.normalize()).isdisjoint(set(te.flight_date.dt.normalize()))


def test_model_learns_planted_signal():
    res = evaluate(fake())
    assert res.loc[res.group == "ALL", "auc"].iloc[0] > 0.6


def test_weather_signal_improves_model():
    from delay_radar.train_baseline import add_weather, evaluate, NUM, WEATHER
    d = fake(8000)
    rng = np.random.default_rng(1)
    keys = d[["hub", "flight_date", "sched_hour"]].drop_duplicates().reset_index(drop=True)
    keys["thunder"] = rng.integers(0, 2, len(keys))
    for c in ["temp_f", "vis_mi", "wind_kt", "gust_kt", "precip_in", "ceiling_ft"]:
        keys[c] = rng.random(len(keys))
    d = add_weather(d, keys)
    d["delayed"] = (rng.random(len(d)) < (0.08 + 0.6 * d["thunder"])).astype(int)  # thunder drives delays
    no_w = evaluate(d).loc[0, "auc"]
    with_w = evaluate(d, NUM + WEATHER).loc[0, "auc"]
    assert with_w > no_w + 0.1


def test_previous_leg_signal_improves_model():
    from delay_radar.train_baseline import evaluate, NUM, CHAIN
    d = fake(8000)
    rng = np.random.default_rng(2)
    d["prev_arr_delay"] = rng.normal(5, 25, len(d)); d["prev_dep_delay"] = d["prev_arr_delay"] + 3
    d["delayed"] = (rng.random(len(d)) < np.where(d.prev_arr_delay > 15, 0.8, 0.08)).astype(int)
    assert evaluate(d, NUM + CHAIN).loc[0, "auc"] > evaluate(d, NUM).loc[0, "auc"] + 0.1


def test_recent_hub_delays_only_use_past_hours():
    from delay_radar.train_baseline import add_recent_hub_delays
    d = pd.DataFrame({"flight_date": pd.to_datetime(["2026-08-01"] * 4), "hub": "ATL",
                      "sched_hour": [8, 9, 10, 10], "delayed": [1, 0, 1, 0]})
    out = add_recent_hub_delays(d).sort_values("sched_hour").reset_index(drop=True)
    # 10:00 rows look at hours 7,8,9 -> 2 flights (8:00 late, 9:00 on time) -> rate 0.5, NOT using 10:00 itself
    assert out.loc[2, "hub_recent_n"] == 2 and out.loc[2, "hub_recent_late_rate"] == 0.5
    assert out.loc[2, "hub_recent_n"] == out.loc[3, "hub_recent_n"]


def test_future_split_has_no_overlap_in_time():
    from delay_radar.train_baseline import split_future
    tr, te = split_future(fake(), test_days=20)
    assert tr.flight_date.max() < te.flight_date.min()


def test_inflight_info_lifts_arrivals_only_and_by_direction_reports_both():
    from delay_radar.train_baseline import by_direction, NUM, INFLIGHT
    d = fake(10000)
    rng = np.random.default_rng(3)
    arr = d.direction == "arrival"
    d["own_dep_delay"] = np.where(arr, rng.normal(5, 25, len(d)), np.nan)
    d["taxi_out"] = np.where(arr, rng.normal(15, 5, len(d)), np.nan)
    d["delayed"] = np.where(arr, (d.own_dep_delay > 15).astype(int), d.delayed)  # planted: arrival late iff left late
    base, withf = by_direction(d, NUM), by_direction(d, NUM + INFLIGHT)
    a0 = base.loc[base.forecast.str.startswith("arrivals"), "auc"].iloc[0]
    a1 = withf.loc[withf.forecast.str.startswith("arrivals"), "auc"].iloc[0]
    assert a1 > a0 + 0.2 and list(withf.forecast)[-1] == "ALL flights"


def test_recent_by_direction_is_separate_per_direction_and_past_only():
    from delay_radar.train_baseline import add_recent_by_direction
    d = pd.DataFrame({"flight_date": pd.to_datetime(["2026-08-01"] * 5), "hub": "ATL",
                      "direction": ["departure", "departure", "arrival", "departure", "arrival"],
                      "sched_hour": [8, 9, 9, 10, 10], "delayed": [1, 0, 1, 0, 0],
                      "delay_min": [40, 0, 50, 5, 5]})
    out = add_recent_by_direction(d).sort_values(["direction", "sched_hour"]).reset_index(drop=True)
    dep10 = out[(out.direction == "departure") & (out.sched_hour == 10)].iloc[0]
    # 10:00 departures look at 7-9 departures only: 2 flights, delays 40 and 0 -> mean 20; last hour (9:00) -> 0
    assert dep10.dir_recent_n == 2 and dep10.dir_recent_mean_delay == 20
    assert dep10.dir_last_hour_n == 1 and dep10.dir_last_hour_mean_delay == 0
    arr10 = out[(out.direction == "arrival") & (out.sched_hour == 10)].iloc[0]
    assert arr10.dir_recent_n == 1 and arr10.dir_recent_mean_delay == 50   # arrivals ignore departures


def test_simple_rule_is_reported_when_columns_exist():
    from delay_radar.train_baseline import simple_rule
    t = pd.DataFrame({"direction": ["arrival", "arrival", "departure", "departure"],
                      "own_dep_delay": [20, 5, np.nan, np.nan],
                      "turnaround_slack_min": [np.nan, np.nan, 30, 30],
                      "prev_arr_delay": [np.nan, np.nan, 50, 10]})
    assert list(simple_rule(t)) == [True, False, True, False]   # dep: 30-50=-20 <= -15 -> late
