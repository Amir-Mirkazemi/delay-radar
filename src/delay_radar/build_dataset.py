"""Build the training table from every BTS zip in data/raw/bts.

One row = one flight of one of our airlines touching that airline's own hub.
Target `delayed` is measured AT the hub: departure delay for flights leaving the hub,
arrival delay for flights arriving at it. Cancelled/diverted flights are dropped
(they have no delay value); report their share separately later."""
import sys
from pathlib import Path

import pandas as pd

from delay_radar.config import ROOT, load_config
from delay_radar.ingest import bts


def build(raw_dir: Path, cfg: dict) -> pd.DataFrame:
    codes = [a["bts_code"] for a in cfg["airlines"]]
    hubs = sorted({a["hub"] for a in cfg["airlines"]})
    thr = cfg["delay_threshold_minutes"]
    hub_of = {a["bts_code"]: a["hub"] for a in cfg["airlines"]}
    name_of = {a["bts_code"]: a["name"] for a in cfg["airlines"]}

    frames = []
    for z in sorted(raw_dir.glob("*On_Time*.zip")):
        df = bts.load_zip(z, codes, hubs, thr)
        df["hub"] = df["Reporting_Airline"].map(hub_of)
        df = df[(df["Origin"] == df["hub"]) | (df["Dest"] == df["hub"])].copy()
        print(f"{z.name}: {len(df)} rows")
        frames.append(df)
    if not frames:
        raise SystemExit(f"No On_Time zip files found in {raw_dir}")
    df = pd.concat(frames, ignore_index=True)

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
    print(out.groupby(["airline", "direction"]).delayed.agg(["count", "mean"]).round(3))
