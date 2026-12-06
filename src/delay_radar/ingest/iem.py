"""Historical hourly weather from the Iowa Environmental Mesonet ASOS archive (free, no key).
Docs: https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?help
Raw CSV is saved untouched; `hourly()` turns it into one row per (hub, local date, local hour)
using the WORST condition seen in that hour, since a single bad observation is what delays flights."""
import io
import time
from pathlib import Path

import pandas as pd
import requests

from delay_radar.config import ROOT

URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
HUB_TZ = {"ATL": "America/New_York", "DFW": "America/Chicago", "IAH": "America/Chicago",
          "LAS": "America/Los_Angeles", "SEA": "America/Los_Angeles"}
VARS = ["tmpf", "vsby", "sknt", "gust", "p01i", "skyl1", "wxcodes"]


def raw_path(hub: str) -> Path:
    return ROOT / "data" / "raw" / "weather" / f"{hub}.csv"


def _get(params, attempts: int = 4) -> str:
    """The IEM server drops very large requests and rate-limits by IP, so retry with backoff."""
    for k in range(attempts):
        try:
            r = requests.get(URL, params=params, timeout=180)
            r.raise_for_status()
            return r.text
        except requests.RequestException:
            if k == attempts - 1:
                raise
            time.sleep(10 * (k + 1))


def fetch(hub: str, start: str, end: str, chunk_days: int = 90) -> Path:
    """start/end as 'YYYY-MM-DD' (UTC). Downloads in ~90-day chunks (one giant request gets
    disconnected) and saves ONE csv: data/raw/weather/<hub>.csv."""
    edges = list(pd.date_range(start, end, freq=f"{chunk_days}D"))
    if edges[-1] < pd.Timestamp(end):
        edges.append(pd.Timestamp(end))
    texts = []
    for a, b in zip(edges[:-1], edges[1:]):
        params = [("station", hub), ("sts", f"{a:%Y-%m-%d}T00:00Z"), ("ets", f"{b:%Y-%m-%d}T00:00Z"),
                  ("format", "onlycomma"), ("latlon", "no"), ("elev", "no"), ("missing", "empty"),
                  ("trace", "0.0001"), ("direct", "no"), ("report_type", "3"), ("report_type", "4")]
        params += [("data", v) for v in VARS]
        text = _get(params)
        lines = text.splitlines()
        texts.append("\n".join(lines if not texts else lines[1:]))  # keep the header once
        time.sleep(2)
    p = raw_path(hub)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(texts) + "\n")
    return p


def hourly(csv_text: str, hub: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(csv_text), na_values=["", "M"])
    ts = pd.to_datetime(df["valid"], utc=True).dt.tz_convert(HUB_TZ[hub])
    for c in ["tmpf", "vsby", "sknt", "gust", "p01i", "skyl1"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = ts.dt.tz_localize(None).dt.normalize()
    df["hour"] = ts.dt.hour
    df["thunder"] = df["wxcodes"].fillna("").str.contains("TS").astype(int)
    df["gust"] = df["gust"].fillna(0)
    df["skyl1"] = df["skyl1"].fillna(30000)  # no ceiling reported = clear/high
    df = df.drop_duplicates(subset=["valid", "wxcodes", "tmpf"])
    g = df.groupby(["date", "hour"]).agg(
        temp_f=("tmpf", "mean"), vis_mi=("vsby", "min"), wind_kt=("sknt", "max"),
        gust_kt=("gust", "max"), precip_in=("p01i", "sum"), ceiling_ft=("skyl1", "min"),
        thunder=("thunder", "max")).reset_index()
    g.insert(0, "hub", hub)
    return g.rename(columns={"date": "flight_date", "hour": "sched_hour"})


def load_all(hubs: list[str]) -> pd.DataFrame:
    return pd.concat([hourly(raw_path(h).read_text(), h) for h in hubs], ignore_index=True)
