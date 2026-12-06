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
