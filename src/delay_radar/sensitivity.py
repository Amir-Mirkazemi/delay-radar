"""How does the model's answer move as one weather input changes? (A partial-dependence curve.)

For each weather input we take the current readings, replace just that input with each value on a
grid, ask the saved model for its risk, and average over the readings. The result is the model's own
learned shape, e.g. "risk climbs as visibility drops". It is what the model says, not a measurement
of the real world, and it needs only the saved model, no training data."""
import pandas as pd

from delay_radar import live_model as lm
from delay_radar.scenarios import rescore

# (column, label, unit, grid of values to try). Grids stay inside what a METAR can plausibly report.
INPUTS = [
    ("vis_mi", "Visibility", "mi", [0.25, 0.5, 1, 2, 3, 5, 7, 10]),
    ("wind_kt", "Wind", "kt", [0, 5, 10, 15, 20, 25, 30, 35]),
    ("gust_kt", "Gusts", "kt", [0, 10, 20, 25, 30, 35, 40, 50]),
    ("ceiling_ft", "Cloud ceiling", "ft", [200, 500, 1000, 2000, 3000, 5000, 10000, 30000]),
    ("temp_f", "Temperature", "F", [0, 15, 30, 45, 60, 75, 90, 105]),
]


def curves(bundle: dict, scored: pd.DataFrame, inputs: list = INPUTS) -> list[dict]:
    """One curve per input: {"key","label","unit","points":[{"x","pct"}]}, risk averaged over the rows.

    Empty when the table lacks the model's columns, so any scored table can be passed safely."""
    if scored.empty or not set(lm.FEATURES) <= set(scored.columns):
        return []
    out = []
    for key, label, unit, grid in inputs:
        pts = [{"x": x, "pct": round(float(rescore(bundle, scored, {key: x}).mean()) * 100, 1)} for x in grid]
        out.append({"key": key, "label": label, "unit": unit, "points": pts})
    return out


def swing(curve: dict) -> float:
    """How much the curve moves from its lowest to its highest point, in percentage points."""
    ys = [p["pct"] for p in curve["points"]]
    return round(max(ys) - min(ys), 1) if ys else 0.0
