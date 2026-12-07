"""Build the training table from every BTS zip in data/raw/bts.

One row = one flight of one of our airlines touching that airline's own hub.
Target `delayed` is measured AT the hub: departure delay for flights leaving the hub,
arrival delay for flights arriving at it. Cancelled/diverted flights are dropped.

In-flight features (own_dep_delay, taxi_out) exist only for arrivals: the prediction is then
made AFTER the plane takes off. Departures are always forecast BEFORE departure.

Aircraft-history features come from the same tail number's earlier legs. ASSUMPTION
(stated in the README): a prediction is made once the previous leg has landed, so those
values are known at prediction time.

Memory: months are processed one at a time; the last 2 days of the previous month are
carried over so chains that cross a month boundary are not broken."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from delay_radar.config import ROOT, load_config
from delay_radar.ingest import bts

HISTORY_COLS = ["prev_dep_delay", "prev_arr_delay", "prev2_arr_delay",
                "turnaround_slack_min", "leg_number_today",
                "slack_after_prev_delay", "prev_gain", "tail_avg_delay_today"]


def _minutes(hhmm: pd.Series) -> pd.Series:
    h = pd.to_numeric(hhmm, errors="coerce")
    return (h // 100) * 60 + (h % 100)


def add_previous_leg(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["tail"] = df["Tail_Number"].astype("string").str.strip()
    df.loc[df["tail"].isin(["", "UNKNOW", "UNKNOWN"]), "tail"] = pd.NA
    df["date"] = pd.to_datetime(df["FlightDate"])
    df = df.sort_values(["tail", "date", "CRSDepTime"], kind="stable")
    g = df.groupby("tail", sort=False)

    prev_dest, prev_date, prev_origin = g["Dest"].shift(1), g["date"].shift(1), g["Origin"].shift(1)
    ok1 = (prev_dest == df["Origin"]) & ((df["date"] - prev_date).dt.days <= 1)  # unbroken chain
    df["prev_dep_delay"] = g["DepDelay"].shift(1).where(ok1)
    df["prev_arr_delay"] = g["ArrDelay"].shift(1).where(ok1)

    prev2_dest, prev2_date = g["Dest"].shift(2), g["date"].shift(2)
    ok2 = ok1 & (prev2_dest == prev_origin) & ((prev_date - prev2_date).dt.days <= 1)
    df["prev2_arr_delay"] = g["ArrDelay"].shift(2).where(ok2)

    # Scheduled slack at the airport between the previous landing and this departure.
    # Both clocks are LOCAL TIME AT THIS FLIGHT'S ORIGIN (prev leg's destination), so no
    # time-zone conversion is needed. Tight slack passes delay on; long slack absorbs it.
    prev_arr = _minutes(g["CRSArrTime"].shift(1))
    overnight = (g["CRSArrTime"].shift(1) < g["CRSDepTime"].shift(1)).astype(float) * 1440
    gap_days = (df["date"] - prev_date).dt.days * 1440
    slack = gap_days + _minutes(df["CRSDepTime"]) - (prev_arr + overnight)
    df["turnaround_slack_min"] = slack.where(ok1 & (slack >= 0)).clip(upper=1440)

    leg = df.groupby(["tail", "date"], sort=False).cumcount() + 1
    df["leg_number_today"] = leg.where(df["tail"].notna())

    # Minutes of slack LEFT once the previous leg's actual lateness is subtracted. Negative
    # means the plane lands after this flight was scheduled to leave.
    df["slack_after_prev_delay"] = df["turnaround_slack_min"] - df["prev_arr_delay"]
    # Did the previous leg make up time in the air (negative) or lose more (positive)?
    df["prev_gain"] = df["prev_arr_delay"] - df["prev_dep_delay"]
    # Average arrival delay of this aircraft's EARLIER legs the same day (this flight excluded).
    keys = [df["tail"], df["date"]]
    arr = df["ArrDelay"]
    notna = arr.notna().astype(float)
    before_sum = arr.groupby(keys, sort=False).cumsum() - arr.fillna(0)
    before_cnt = notna.groupby(keys, sort=False).cumsum() - notna
    df["tail_avg_delay_today"] = before_sum / before_cnt.where(before_cnt > 0)
    return df.drop(columns=["tail", "date"])


def _zip_key(p: Path):
    m = re.search(r"_(\d{4})_(\d{1,2})\.zip$", p.name)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def _finalize(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    thr = cfg["delay_threshold_minutes"]
    hub_of = {a["bts_code"]: a["hub"] for a in cfg["airlines"]}
    name_of = {a["bts_code"]: a["name"] for a in cfg["airlines"]}
    df = df.copy()
    df["hub"] = df["Reporting_Airline"].map(hub_of)
    df = df[(df["Origin"] == df["hub"]) | (df["Dest"] == df["hub"])]
    df = df[(df["Cancelled"] == 0) & (df["Diverted"] == 0)].copy()

    df["direction"] = (df["Origin"] == df["hub"]).map({True: "departure", False: "arrival"})
    df["other_airport"] = df["Dest"].where(df["direction"] == "departure", df["Origin"])
    delay = df["DepDelay"].where(df["direction"] == "departure", df["ArrDelay"])
    # Hour that matters is the hour AT THE HUB (local): scheduled departure for departures,
    # scheduled arrival for arrivals (CRSDepTime of an arrival is the origin's clock).
    sched = df["CRSDepTime"].where(df["direction"] == "departure", df["CRSArrTime"])
    df = df.assign(delay_min=delay, sched_time=sched).dropna(subset=["delay_min", "sched_time"])
    df["delayed"] = (df["delay_min"] >= thr).astype(int)

    date = pd.to_datetime(df["FlightDate"])
    out = pd.DataFrame({
        "flight_date": date,
        "airline": df["Reporting_Airline"].map(name_of),
        "hub": df["hub"],
        "direction": df["direction"],
        "other_airport": df["other_airport"],
        "month": date.dt.month,
        "day_of_week": date.dt.dayofweek,
        "sched_hour": (df["sched_time"].astype(int) // 100).clip(upper=23),
        **{c: df[c] for c in HISTORY_COLS},
        # Route facts known from the schedule, for every flight:
        "sched_elapsed_min": df["CRSElapsedTime"],
        "distance": df["Distance"],
        # In-flight facts: known only AFTER takeoff, so only meaningful for ARRIVALS at the hub
        # (the plane has left its origin). They are left empty for departures on purpose.
        "own_dep_delay": df["DepDelay"].where(df["direction"] == "arrival"),
        "taxi_out": df["TaxiOut"].where(df["direction"] == "arrival"),
        "delay_min": df["delay_min"],
        "delayed": df["delayed"],
    })
    return out


def build(raw_dir: Path, cfg: dict) -> pd.DataFrame:
    codes = [a["bts_code"] for a in cfg["airlines"]]
    zips = sorted(raw_dir.glob("*On_Time*.zip"), key=_zip_key)
    if not zips:
        raise SystemExit(f"No On_Time zip files found in {raw_dir}")
    results, carry = [], None
    for z in zips:
        cur = bts.load_chain(z, codes)
        cur["_cur"] = True
        both = cur if carry is None else pd.concat([carry, cur], ignore_index=True)
        both = add_previous_leg(both)
        res = _finalize(both[both["_cur"].fillna(False).astype(bool)], cfg)
        print(f"{z.name}: {len(cur)} flights read, {len(res)} kept")
        results.append(res)
        last_days = sorted(cur["FlightDate"].unique())[-2:]
        carry = cur[cur["FlightDate"].isin(last_days)].copy()
        carry["_cur"] = False
    return pd.concat(results, ignore_index=True).drop_duplicates().reset_index(drop=True)


if __name__ == "__main__":
    cfg = load_config()
    out = build(ROOT / "data" / "raw" / "bts", cfg)
    dest = ROOT / "data" / "processed"
    dest.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest / "training.parquet", index=False)
    print(f"\nSaved {len(out)} rows, {out.flight_date.min().date()} to {out.flight_date.max().date()}")
    print(f"Previous-leg known for {out.prev_arr_delay.notna().mean():.1%} of flights, "
          f"turnaround slack for {out.turnaround_slack_min.notna().mean():.1%}")
    print(out.groupby(["airline", "direction"]).delayed.agg(["count", "mean"]).round(3))
