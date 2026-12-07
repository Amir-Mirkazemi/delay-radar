import numpy as np
import pandas as pd
from delay_radar import hub_traffic, improve
from delay_radar.train_baseline import NUM
from tests.test_train_baseline import fake


def flights():
    return pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 6, "Origin": ["ATL", "ATL", "ATL", "JFK", "JFK", "LAX"],
        "Dest": ["JFK", "JFK", "LAX", "ATL", "ATL", "SEA"],
        "CRSDepTime": [800, 830, 900, 600, 700, 800], "CRSArrTime": [1100, 1130, 1200, 900, 1000, 1000],
        "DepDelay": [40, 0, np.nan, 5, 5, 99], "ArrDelay": [30, 0, np.nan, 20, 0, 99],
        "Cancelled": [0, 0, 1, 0, 0, 0], "Diverted": [0, 0, 0, 0, 0, 0]})


def test_hourly_counts_cover_all_airlines_and_both_directions():
    h = hub_traffic.hourly_counts(flights(), ["ATL"])
    dep8 = h[(h.direction == "departure") & (h.sched_hour == 8)].iloc[0]
    assert dep8.n_sched == 2 and dep8.late == 1 and dep8.dsum == 40          # 08:00 and 08:30 ATL departures
    dep9 = h[(h.direction == "departure") & (h.sched_hour == 9)].iloc[0]
    assert dep9.n_sched == 1 and dep9.cancelled == 1 and dep9.n_flown == 0   # the cancelled one
    arr9 = h[(h.direction == "arrival") & (h.sched_hour == 9)].iloc[0]
    assert arr9.n_sched == 1 and arr9.late == 1                              # JFK->ATL scheduled 09:00, 20 late
    assert not ((h.hub == "LAX") | (h.hub == "SEA")).any()                    # only our hubs


def test_features_use_only_completed_earlier_hours_but_current_schedule():
    h = hub_traffic.hourly_counts(flights(), ["ATL"])
    f = hub_traffic.features(h)
    dep9 = f[(f.direction == "departure") & (f.ts == pd.Timestamp("2026-08-01 09:00"))].iloc[0]
    assert dep9.all_sched_now == 1                       # schedule for the current hour is known in advance
    assert dep9.all_last_hour_mean_delay == 20           # 08:xx departures: delays 40 and 0 -> mean 20, no 09:00 data
    dep8 = f[(f.direction == "departure") & (f.ts == pd.Timestamp("2026-08-01 08:00"))].iloc[0]
    assert pd.isna(dep8.all_last_hour_mean_delay)        # nothing before 08:00 yet: not filled with current-hour data


def test_attach_joins_on_hub_direction_hour():
    h = hub_traffic.hourly_counts(flights(), ["ATL"])
    d = pd.DataFrame({"flight_date": pd.to_datetime(["2026-08-01"]), "hub": "ATL",
                      "direction": "departure", "sched_hour": [9]})
    out = hub_traffic.attach(d, h)
    assert out.loc[0, "all_sched_now"] == 1 and len(out) == 1


def test_separate_models_and_blend_run():
    d = fake(6000)
    tr, te = d.iloc[:4500], d.iloc[4500:]
    p = {"max_iter": 20, "learning_rate": 0.1}
    p1 = improve.predict_separate(tr, te, NUM, [p])
    p2 = improve.predict_separate(tr, te, NUM, [p, {"max_iter": 30, "learning_rate": 0.05}])
    assert len(p1) == len(te) and ((p1 >= 0) & (p1 <= 1)).all() and not np.allclose(p1, p2)
    row = improve.score("x", te, p2)
    assert {"arr_acc", "dep_acc", "all_acc", "all_auc"} <= set(row)
