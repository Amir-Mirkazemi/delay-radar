"""What would change the number? Re-score each hub's current reading under made-up weather.

The live model is weather-only, so the honest way to show what it has learned is to hold everything
else fixed (airline, direction, hour, weekday) and change only the weather. Each case here is the
model's own answer to a made-up situation. It is not a forecast, and it needs no training data:
only the saved model."""
import pandas as pd

from delay_radar import live_model as lm
from delay_radar.site_data import level_of_pct

# (key, label, the weather values to put in place of the real ones)
CASES = [
    ("clear", "Clear and calm", {"vis_mi": 10.0, "ceiling_ft": 30000.0, "wind_kt": 5.0,
                                 "gust_kt": 0.0, "thunder": 0}),
    ("fog", "Dense fog", {"vis_mi": 0.5, "ceiling_ft": 300.0, "thunder": 0}),
    ("gusts", "Strong gusts", {"wind_kt": 22.0, "gust_kt": 38.0}),
    ("storm", "Thunderstorm", {"thunder": 1, "vis_mi": 2.0, "ceiling_ft": 1500.0,
                               "wind_kt": 18.0, "gust_kt": 30.0}),
]


def rescore(bundle: dict, rows: pd.DataFrame, overrides: dict) -> pd.Series:
    """The model's risk for these rows with some weather columns replaced. The input is not changed."""
    changed = rows.copy()
    for column, value in overrides.items():
        changed[column] = value
    p = bundle["model"].predict_proba(lm.to_X(changed, bundle["categories"]))[:, 1]
    return pd.Series(p, index=rows.index)


def for_scored(bundle: dict, scored: pd.DataFrame, cases: list = CASES) -> list[dict]:
    """One entry per hub: its worst reading now and the worst reading under each made-up case.

    Empty when the table lacks the model's columns (older snapshots, tests), so callers can pass
    any scored table and the page simply shows nothing."""
    if scored.empty or not set(lm.FEATURES) | {"hub", "risk"} <= set(scored.columns):
        return []
    out = []
    for hub, rows in scored.groupby("hub", sort=False):
        now = int(round(float(rows["risk"].max()) * 100))
        row = {"hub": hub, "now_pct": now, "now_level": level_of_pct(now), "cases": []}
        for key, label, overrides in cases:
            pct = int(round(float(rescore(bundle, rows, overrides).max()) * 100))
            row["cases"].append({"key": key, "label": label, "pct": pct,
                                 "level": level_of_pct(pct), "change": pct - now})
        out.append(row)
    return out
