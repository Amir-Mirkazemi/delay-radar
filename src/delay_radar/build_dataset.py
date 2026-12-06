"""Build the training table from every BTS zip in data/raw/bts.

One row = one flight of one of our airlines touching that airline's own hub.
Target `delayed` is measured AT the hub: departure delay for flights leaving the hub,
arrival delay for flights arriving at it. Cancelled/diverted flights are dropped.

Previous-leg features (prev_dep_delay, prev_arr_delay) come from the same aircraft's
previous flight (by tail number). ASSUMPTION stated in the README: a prediction is made
once that previous leg has landed, so those values are known at prediction time."""
from pathlib import Path

import numpy as np
import pandas as pd

from delay_radar.config import ROOT, load_config
from delay_radar.ingest import bts


def add_previous_leg(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["tail"] = df["Tail_Number"].astype("string").str.strip()
    df.loc[df["tail"].isin(["", "UNKNOW", "UNKNOWN"]), "tail"] = pd.NA
    df["date"] = pd.to_datetime(df["FlightDate"])
    df = df.sort_values(["tail", "date", "CRSDepTime"], kind="stable")
    g = df.groupby("tail", sort=False)
    prev_dest = g["Dest"].shift(1)
    prev_date = g["date"].shift(1)
    ok = (prev_dest == df["Origin"]) & ((df["date"] - prev_date).dt.days <= 1)  # unbroken chain
    df["prev_dep_delay"] = g["DepDelay"].shift(1).where(ok)
    df["prev_arr_delay"] = g["ArrDelay"].shift(1).where(ok)
    return df.drop(columns=["tail", "date"])


def build(raw_dir: Path, cfg: dict) -> pd.DataFrame:
    codes = [a["bts_code"] for a in cfg["airlines"]]
    thr = cfg["delay_threshold_minutes"]
    hub_of = {a["bts_code"]: a["hub"] for a in cfg["airlines"]}
    name_of = {a["bts_code"]: a["name"] for a in cfg["airlines"]}

    parts = []
    for z in sorted(raw_dir.glob("*On_Time*.zip")):
        d = bts.load_chain(z, codes)
        print(f"{z.name}: {len(d)} flights read")
        parts.append(d)
    if not parts:
        raise SystemExit(f"No On_Time zip files found in {raw_dir}")
    df = add_previous_leg(pd.concat(parts, ignore_index=True))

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
        "prev_dep_delay": df["prev_dep_delay"],
        "prev_arr_delay": df["prev_arr_delay"],
        "delay_min": df["delay_min"],
        "delayed": df["delayed"],
    })
    return out.drop_duplicates().reset_index(drop=True)


if __name__ == "__main__":
    cfg = load_config()
    out = build(ROOT / "data" / "raw" / "bts", cfg)
    dest = ROOT / "data" / "processed"
    dest.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest / "training.parquet", index=False)
    print(f"\nSaved {len(out)} rows, {out.flight_date.min().date()} to {out.flight_date.max().date()}")
    print(f"Previous-leg known for {out.prev_arr_delay.notna().mean():.1%} of flights")
    print(out.groupby(["airline", "direction"]).delayed.agg(["count", "mean"]).round(3))
