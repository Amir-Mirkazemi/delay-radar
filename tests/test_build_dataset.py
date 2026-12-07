import zipfile
from pathlib import Path
import pandas as pd
from delay_radar.build_dataset import build

CFG = {"delay_threshold_minutes": 15, "airlines": [
    {"name": "Delta", "bts_code": "DL", "hub": "ATL"}, {"name": "Alaska", "bts_code": "AS", "hub": "SEA"}]}


def make_zip(path: Path):
    rows = [  # FlightDate, airline, origin, dest, CRSDepTime, CRSArrTime, DepDelay, ArrDelay, ArrDel15, Cancelled, Diverted
        ("2026-08-01", "DL", "ATL", "JFK", 1830, 2130, 20, 5, 0, 0, 0),    # departure late at hub -> delayed
        ("2026-08-01", "DL", "JFK", "ATL", 900, 1200, 0, 30, 1, 0, 0),     # arrival late at hub -> delayed
        ("2026-08-01", "DL", "JFK", "ATL", 1000, 1300, 40, 2, 0, 0, 0),    # left JFK late but arrived on time -> not delayed
        ("2026-08-01", "DL", "SEA", "ATL", 1200, 1500, 0, 0, 0, 0, 0),     # Delta flight, ATL is dest: kept
        ("2026-08-01", "DL", "LAX", "SEA", 1200, 1500, 0, 99, 1, 0, 0),    # Delta not touching ATL: dropped
        ("2026-08-01", "AS", "SEA", "LAX", 700, 1000, 0, 0, 0, 1, 0),      # cancelled: dropped
    ]
    df = pd.DataFrame(rows, columns=["FlightDate", "Reporting_Airline", "Origin", "Dest", "CRSDepTime", "CRSArrTime",
                                     "DepDelay", "ArrDelay", "ArrDel15", "Cancelled", "Diverted"])
    df.insert(2, "Tail_Number", ["N1", "N1", "N2", "N3", "N4", "N5"])
    df["TaxiOut"], df["CRSElapsedTime"], df["Distance"] = 15, 180, 760
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("x.csv", df.to_csv(index=False))


def test_build_target_is_measured_at_hub(tmp_path):
    make_zip(tmp_path / "On_Time_test.zip")
    out = build(tmp_path, CFG)
    assert len(out) == 4
    dep = out[out.direction == "departure"].iloc[0]
    assert dep.delayed == 1 and dep.sched_hour == 18
    arr = out[(out.direction == "arrival") & (out.other_airport == "JFK")].sort_values("sched_hour")
    assert list(arr.delayed) == [1, 0]
    assert list(arr.sched_hour) == [12, 13]  # hour is the arrival hour at the hub (dep 9/10 + 3h)


def test_previous_leg_follows_the_same_aircraft():
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 3, "Tail_Number": ["N1", "N1", "N1"],
        "Origin": ["JFK", "ATL", "MIA"], "Dest": ["ATL", "MIA", "ORD"],
        "CRSDepTime": [600, 900, 1500], "CRSArrTime": [830, 1130, 1800],
        "DepDelay": [35, 10, 0], "ArrDelay": [40, 12, 0]})
    out = add_previous_leg(rows).reset_index(drop=True)
    assert out.prev_arr_delay.isna().iloc[0]
    assert out.prev_arr_delay.iloc[1] == 40 and out.prev_dep_delay.iloc[1] == 35
    assert out.prev_arr_delay.iloc[2] == 12
    assert out.prev2_arr_delay.iloc[2] == 40 and pd.isna(out.prev2_arr_delay.iloc[1])
    # slack: leg2 lands ATL 08:30, leg3... leg2 departs ATL 09:00 -> 30 min; leg3 departs MIA 15:00, leg2 lands 11:30 -> 210
    assert out.turnaround_slack_min.iloc[1] == 30 and out.turnaround_slack_min.iloc[2] == 210
    assert list(out.leg_number_today) == [1, 2, 3]


def test_overnight_arrival_slack():
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01", "2026-08-02"], "Tail_Number": ["N1", "N1"],
        "Origin": ["SEA", "ATL"], "Dest": ["ATL", "MIA"],
        "CRSDepTime": [2200, 700], "CRSArrTime": [550, 900],   # red-eye lands 05:50 next day
        "DepDelay": [0, 0], "ArrDelay": [0, 0]})
    out = add_previous_leg(rows).reset_index(drop=True)
    assert out.turnaround_slack_min.iloc[1] == 70   # 05:50 -> 07:00


def test_broken_chain_gives_no_previous_leg():
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 2, "Tail_Number": ["N1", "N1"],
        "Origin": ["JFK", "DEN"], "Dest": ["ATL", "SEA"],  # plane teleported ATL -> DEN: missing leg
        "CRSDepTime": [600, 900], "CRSArrTime": [830, 1100], "DepDelay": [35, 10], "ArrDelay": [40, 12]})
    out = add_previous_leg(rows)
    assert out.prev_arr_delay.isna().all() and out.turnaround_slack_min.isna().all()


def test_chain_survives_month_boundary(tmp_path):
    import zipfile
    from delay_radar.build_dataset import build
    def z(name, rows):
        df = pd.DataFrame(rows, columns=["FlightDate", "Reporting_Airline", "Tail_Number", "Origin", "Dest",
                                         "CRSDepTime", "CRSArrTime", "DepDelay", "ArrDelay", "Cancelled", "Diverted"])
        df["TaxiOut"], df["CRSElapsedTime"], df["Distance"] = 15, 180, 760
        with zipfile.ZipFile(tmp_path / name, "w") as f:
            f.writestr("x.csv", df.to_csv(index=False))
    # file names chosen so lexicographic order (2025_10 < 2025_9) is WRONG; numeric order is right
    z("On_Time_x_2025_9.zip", [("2025-09-30", "DL", "N1", "JFK", "ATL", 1800, 2100, 50, 55, 0, 0)])
    z("On_Time_x_2025_10.zip", [("2025-10-01", "DL", "N1", "ATL", "MIA", 600, 800, 0, 0, 0, 0)])
    cfg = {"delay_threshold_minutes": 15, "airlines": [{"name": "Delta", "bts_code": "DL", "hub": "ATL"}]}
    out = build(tmp_path, cfg)
    dep = out[out.direction == "departure"].iloc[0]
    assert dep.prev_arr_delay == 55   # found the Sept 30 flight from the previous month's file


def test_in_flight_features_exist_only_for_arrivals(tmp_path):
    make_zip(tmp_path / "On_Time_test.zip")
    out = build(tmp_path, CFG)
    arr, dep = out[out.direction == "arrival"], out[out.direction == "departure"]
    assert arr.own_dep_delay.notna().all() and arr.taxi_out.eq(15).all()
    assert dep.own_dep_delay.isna().all() and dep.taxi_out.isna().all()   # unknown before departure
    assert out.distance.eq(760).all() and out.sched_elapsed_min.eq(180).all()
    # the JFK->ATL arrival that left JFK 40 min late carries that 40
    assert 40 in set(arr.own_dep_delay)


def test_slack_after_delay_prev_gain_and_tail_average():
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 3, "Tail_Number": ["N1"] * 3,
        "Origin": ["JFK", "ATL", "MIA"], "Dest": ["ATL", "MIA", "ORD"],
        "CRSDepTime": [600, 900, 1500], "CRSArrTime": [830, 1130, 1800],
        "DepDelay": [35, 10, 0], "ArrDelay": [40, 12, 0]})
    out = add_previous_leg(rows).reset_index(drop=True)
    # leg2: scheduled slack 30, previous leg landed 40 late -> -10 left
    assert out.slack_after_prev_delay.iloc[1] == -10
    # leg2: previous leg left 35 late and landed 40 late -> lost 5 more
    assert out.prev_gain.iloc[1] == 5
    # earlier-legs average delay today: leg1 none; leg2 = 40; leg3 = (40+12)/2 = 26
    assert pd.isna(out.tail_avg_delay_today.iloc[0])
    assert out.tail_avg_delay_today.iloc[1] == 40 and out.tail_avg_delay_today.iloc[2] == 26
