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


def test_previous_leg_follows_the_same_aircraft(tmp_path):
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 3, "Tail_Number": ["N1", "N1", "N1"],
        "Origin": ["JFK", "ATL", "MIA"], "Dest": ["ATL", "MIA", "ORD"],   # last leg: MIA->ORD but prev landed in MIA: ok
        "CRSDepTime": [600, 900, 1500], "DepDelay": [35, 10, 0], "ArrDelay": [40, 12, 0]})
    out = add_previous_leg(rows).reset_index(drop=True)
    assert out.prev_arr_delay.isna().iloc[0]
    assert out.prev_arr_delay.iloc[1] == 40 and out.prev_dep_delay.iloc[1] == 35
    assert out.prev_arr_delay.iloc[2] == 12


def test_broken_chain_gives_no_previous_leg():
    from delay_radar.build_dataset import add_previous_leg
    rows = pd.DataFrame({
        "FlightDate": ["2026-08-01"] * 2, "Tail_Number": ["N1", "N1"],
        "Origin": ["JFK", "DEN"], "Dest": ["ATL", "SEA"],  # plane teleported ATL -> DEN: missing leg
        "CRSDepTime": [600, 900], "DepDelay": [35, 10], "ArrDelay": [40, 12]})
    assert add_previous_leg(rows).prev_arr_delay.isna().all()
