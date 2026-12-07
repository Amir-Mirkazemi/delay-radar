"""Hub-wide congestion from ALL airlines (not just our one airline per hub).

Hourly counts per (hub, direction) are built from the monthly BTS files, then turned into
features that only look at COMPLETED earlier hours, plus the number of flights SCHEDULED in the
current hour (the schedule is known in advance, so that one is fair to use)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from delay_radar.config import ROOT, load_config, hubs as cfg_hubs
from delay_radar.ingest import bts

FEATURES = ["all_sched_now", "all_recent_late_rate", "all_recent_mean_delay", "all_recent_cancel_rate",
            "all_last_hour_mean_delay", "all_last_hour_cancel_rate"]
OUT = ROOT / "data" / "processed" / "hub_traffic.parquet"


def hourly_counts(df: pd.DataFrame, hubs: list[str], thr: int = 15) -> pd.DataFrame:
    parts = []
    for direction, hub_col, time_col, delay_col in [("departure", "Origin", "CRSDepTime", "DepDelay"),
                                                    ("arrival", "Dest", "CRSArrTime", "ArrDelay")]:
        d = df[df[hub_col].isin(hubs)]
        delay = d[delay_col]
        flown = (d["Cancelled"] == 0) & (d["Diverted"] == 0) & delay.notna()
        t = pd.DataFrame({
            "hub": d[hub_col], "direction": direction,
            "flight_date": pd.to_datetime(d["FlightDate"]).dt.normalize(),
            "sched_hour": (pd.to_numeric(d[time_col], errors="coerce") // 100).clip(upper=23),
            "one": 1, "cancelled": (d["Cancelled"] == 1).astype(int), "flown": flown.astype(int),
            "late": ((delay >= thr) & flown).astype(int),
            "dsum": delay.where(flown).clip(-30, 240).fillna(0)})
        parts.append(t.dropna(subset=["sched_hour"]).groupby(
            ["hub", "direction", "flight_date", "sched_hour"], as_index=False).agg(
            n_sched=("one", "sum"), cancelled=("cancelled", "sum"), n_flown=("flown", "sum"),
            late=("late", "sum"), dsum=("dsum", "sum")))
    return pd.concat(parts, ignore_index=True)


def _zip_key(p: Path):
    m = re.search(r"_(\d{4})_(\d{1,2})\.zip$", p.name)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def build(raw_dir: Path, hubs: list[str], thr: int = 15) -> pd.DataFrame:
    parts = []
    for z in sorted(raw_dir.glob("*On_Time*.zip"), key=_zip_key):
        h = hourly_counts(bts.load_hub_traffic(z, hubs), hubs, thr)
        print(f"{z.name}: {len(h)} hub-hours", flush=True)
        parts.append(h)
    out = pd.concat(parts, ignore_index=True)
    return out.groupby(["hub", "direction", "flight_date", "sched_hour"], as_index=False).sum()


def features(hourly: pd.DataFrame) -> pd.DataFrame:
    """One row per (hub, direction, hour) with congestion features (completed hours only)."""
    h = hourly.assign(ts=hourly["flight_date"] + pd.to_timedelta(hourly["sched_hour"], unit="h"))
    cols = ["n_sched", "cancelled", "n_flown", "late", "dsum"]
    parts = []
    for (hub, direction), g in h.groupby(["hub", "direction"]):
        g = g.set_index("ts")[cols].sort_index()
        g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="h"), fill_value=0)
        r3 = g.rolling(3, min_periods=1).sum().shift(1)
        r1 = g.shift(1)
        f = pd.DataFrame({
            "all_sched_now": g["n_sched"],
            "all_recent_late_rate": r3["late"] / r3["n_flown"].where(r3["n_flown"] > 0),
            "all_recent_mean_delay": r3["dsum"] / r3["n_flown"].where(r3["n_flown"] > 0),
            "all_recent_cancel_rate": r3["cancelled"] / r3["n_sched"].where(r3["n_sched"] > 0),
            "all_last_hour_mean_delay": r1["dsum"] / r1["n_flown"].where(r1["n_flown"] > 0),
            "all_last_hour_cancel_rate": r1["cancelled"] / r1["n_sched"].where(r1["n_sched"] > 0)})
        f.insert(0, "direction", direction)
        f.insert(0, "hub", hub)
        parts.append(f.rename_axis("ts").reset_index())
    return pd.concat(parts, ignore_index=True)


def attach(df: pd.DataFrame, hourly: pd.DataFrame) -> pd.DataFrame:
    """Left-join the congestion features onto the flight table (missing stays NaN)."""
    d = df.assign(ts=df["flight_date"].dt.normalize() + pd.to_timedelta(df["sched_hour"], unit="h"))
    return d.merge(features(hourly), on=["hub", "direction", "ts"], how="left").drop(columns="ts")


if __name__ == "__main__":
    out = build(ROOT / "data" / "raw" / "bts", cfg_hubs(load_config()))
    out.to_parquet(OUT, index=False)
    print(f"\nSaved {len(out):,} hub-hours to {OUT}")
