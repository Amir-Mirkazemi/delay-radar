"""Extra features for the weather-only live model, all computed from columns it already has.

Nothing here needs a new data feed, so a model trained with these can still be scored live.
They are CANDIDATES: live_compare.py trains with and without them on the strict future test
and only recommends them if they help. Nothing in this file changes the shipped model."""
import numpy as np
import pandas as pd

CATEGORY_CODE = {"VFR": 0, "MVFR": 1, "IFR": 2, "LIFR": 3}
NEW = ["flight_cat", "low_vis", "low_ceiling", "gust_spread", "wind_peak", "freezing", "hot",
       "weather_flags", "hour_sin", "hour_cos", "month_sin", "month_cos", "weekend"]


def flight_cat_code(vis: pd.Series, ceiling: pd.Series) -> pd.Series:
    """0 VFR, 1 MVFR, 2 IFR, 3 LIFR (same thresholds as weather_words), NaN if both are unknown.
    Vectorized so it can run over millions of training rows."""
    v, c = vis.astype(float), ceiling.astype(float)
    code = pd.Series(0.0, index=vis.index)
    code[(v <= 5) | (c <= 3000)] = 1
    code[(v < 3) | (c < 1000)] = 2
    code[(v < 1) | (c < 500)] = 3
    code[v.isna() & c.isna()] = np.nan
    return code


def add(df: pd.DataFrame) -> pd.DataFrame:
    """A copy of df with the NEW columns added. Needs the live model's weather and time columns."""
    out = df.copy()
    vis, ceil = out["vis_mi"], out["ceiling_ft"]
    out["flight_cat"] = flight_cat_code(vis, ceil)
    out["low_vis"] = (vis < 3).astype(int)
    out["low_ceiling"] = (ceil < 1000).astype(int)
    gust, wind = out["gust_kt"].fillna(0), out["wind_kt"].fillna(0)
    out["gust_spread"] = (gust - wind).clip(lower=0)
    out["wind_peak"] = np.maximum(gust, wind)
    out["freezing"] = (out["temp_f"] <= 32).astype(int)
    out["hot"] = (out["temp_f"] >= 95).astype(int)
    out["weather_flags"] = (out["thunder"].fillna(0).astype(int) + out["low_vis"] + out["low_ceiling"]
                            + (out["wind_peak"] >= 25).astype(int) + out["freezing"])
    hour = out["sched_hour"].astype(float)
    out["hour_sin"], out["hour_cos"] = np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24)
    month = out["month"].astype(float)
    out["month_sin"], out["month_cos"] = np.sin(2 * np.pi * month / 12), np.cos(2 * np.pi * month / 12)
    out["weekend"] = (out["day_of_week"] >= 5).astype(int)
    return out
