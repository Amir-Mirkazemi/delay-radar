"""Retrain the delay model and record how good it is.

Every run writes a metrics file to models/runs/. The numbers come from the strict future
test (train before the last 61 days, score those days). The new model only replaces
models/latest.* if it is not clearly worse than the one already there, so a bad month of
data cannot silently ship a worse model."""
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd

from delay_radar import train_baseline as tb
from delay_radar.config import ROOT

MODELS = ROOT / "models"
MAX_AUC_DROP = 0.01
BEST_PARAMS = MODELS / "best_params.json"


def load_params(path: Path = BEST_PARAMS) -> dict:
    """Tuned parameters from the tuning pass if the file exists, otherwise the defaults."""
    if path.exists():
        from delay_radar.tune import clean_params
        return clean_params(json.loads(path.read_text()))
    return dict(tb.DEFAULT_PARAMS)


def score(df: pd.DataFrame, num: list[str], params: dict | None = None) -> dict:
    """Strict future test, split by when the forecast is made."""
    t = tb.by_direction(df, num, tb.split_future, params).set_index("forecast")
    def pick(row):
        return {"n": int(t.loc[row, "n"]), "accuracy": float(t.loc[row, "acc_model"]),
                "auc": float(t.loc[row, "auc"]),
                "baseline_always_on_time": float(t.loc[row, "acc_always_on_time"]),
                "baseline_simple_rule": (None if pd.isna(t.loc[row, "acc_simple_rule"])
                                         else float(t.loc[row, "acc_simple_rule"]))}
    return {"arrivals_after_takeoff": pick("arrivals (after takeoff)"),
            "departures_before_departure": pick("departures (before departure)"),
            "all_flights": pick("ALL flights")}


def should_promote(new: dict, old: dict | None, max_drop: float = MAX_AUC_DROP) -> tuple[bool, str]:
    if old is None:
        return True, "no previous model"
    for part in ("arrivals_after_takeoff", "departures_before_departure"):
        drop = old["metrics"][part]["auc"] - new["metrics"][part]["auc"]
        if drop > max_drop:
            return False, f"{part} AUC fell by {drop:.3f} (limit {max_drop})"
    return True, "no meaningful drop versus the current model"


def run(df: pd.DataFrame, num: list[str], models_dir: Path = MODELS,
        now: datetime | None = None, params: dict | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    params = params if params is not None else load_params(models_dir / "best_params.json")
    runs = models_dir / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    latest_json = models_dir / "latest.json"
    old = json.loads(latest_json.read_text()) if latest_json.exists() else None

    record = {"trained_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "rows": int(len(df)),
              "data_from": str(df["flight_date"].min().date()),
              "data_to": str(df["flight_date"].max().date()),
              "features": num, "params": params,
              "metrics": score(df, num, params)}
    promote, reason = should_promote(record, old)
    record.update(promoted=promote, reason=reason)
    (runs / f"{now.strftime('%Y%m%dT%H%M%SZ')}.json").write_text(json.dumps(record, indent=2))

    if promote:
        model = tb.fit(df, num, params)   # final model uses every row, including the test days
        cats = {c: df[c].astype("category").cat.categories for c in tb.CAT}
        joblib.dump({"model": model, "categories": cats, "features": num}, models_dir / "latest.joblib")
        latest_json.write_text(json.dumps(record, indent=2))
    return record


if __name__ == "__main__":
    data = tb.load_features()
    feats = (tb.NUM + tb.WEATHER + tb.CHAIN + tb.HISTORY + tb.RECENT + tb.ROUTE
             + tb.INFLIGHT + tb.EXTRA + tb.DIRRECENT)
    result = run(data, feats)
    m = result["metrics"]
    print(f"Arrivals {m['arrivals_after_takeoff']['accuracy']:.1%}, "
          f"departures {m['departures_before_departure']['accuracy']:.1%}, "
          f"all {m['all_flights']['accuracy']:.1%}")
    print(f"Promoted: {result['promoted']} ({result['reason']})")
