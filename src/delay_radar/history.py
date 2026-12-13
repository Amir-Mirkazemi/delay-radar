"""Turn the prediction log into short per-hub histories the page can draw.

Every scheduled run appends one row per airline and direction to the log (see live_score.py), so the
log is a time series of the risk readings. This module only reads it: a missing, empty or partly
broken log gives an empty history, never an error, because the page must still build."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

KEY = ["hub", "airline", "direction"]
WINDOW_HOURS = 24


def load(path: Path) -> pd.DataFrame:
    """Read the log, keeping only rows with a valid time, hub, direction and risk between 0 and 1."""
    cols = ["logged_at_utc", "hub", "airline", "direction", "risk"]
    if not path.exists():
        return pd.DataFrame(columns=cols)
    try:
        df = pd.read_csv(path, usecols=lambda c: c in cols)
    except (pd.errors.EmptyDataError, ValueError):
        return pd.DataFrame(columns=cols)
    if not set(cols) <= set(df.columns):
        return pd.DataFrame(columns=cols)
    df["logged_at_utc"] = pd.to_datetime(df["logged_at_utc"], errors="coerce", utc=True)
    df["risk"] = pd.to_numeric(df["risk"], errors="coerce")
    df = df.dropna(subset=cols)
    df = df[df["direction"].isin(["departure", "arrival"]) & df["risk"].between(0, 1)]
    return df.drop_duplicates(["logged_at_utc"] + KEY, keep="last").sort_values("logged_at_utc")[cols]


def series(log: pd.DataFrame, now: datetime, hours: int = WINDOW_HOURS) -> dict[tuple, list[tuple]]:
    """(hub, airline, direction) -> [(time, whole-percent risk), ...] for the last `hours`, oldest first.

    Readings dated after `now` are ignored, so a wrong clock cannot draw the future."""
    if log.empty:
        return {}
    start = pd.Timestamp(now - timedelta(hours=hours))
    end = pd.Timestamp(now)
    window = log[(log["logged_at_utc"] >= start) & (log["logged_at_utc"] <= end)]
    out: dict[tuple, list[tuple]] = {}
    for (hub, airline, direction), g in window.groupby(KEY, sort=True):
        out[(hub, airline, direction)] = [(t.to_pydatetime(), int(round(r * 100)))
                                          for t, r in zip(g["logged_at_utc"], g["risk"])]
    return out


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)
