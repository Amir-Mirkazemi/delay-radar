"""Check logged live predictions against what BTS later reports.

The live model scores a TYPICAL flight of an airline at a hub for one local hour, so the
fair comparison is that hour's observed late share among the airline's flights, not any
single flight. We report how far off the predictions were (bias, MAE), whether higher
predicted risk went with more actual lateness (correlation), and the same numbers for the
dumbest alternative: always predicting the overall late rate."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from delay_radar.config import ROOT, log_path

KEYS = ["hub", "airline", "direction", "local_date", "local_hour"]
MIN_FLIGHTS = 3   # an hour with 1-2 flights is noise, not evidence


def observed_rates(training: pd.DataFrame) -> pd.DataFrame:
    g = training.assign(local_date=training["flight_date"].dt.strftime("%Y-%m-%d"),
                        local_hour=training["sched_hour"]).groupby(KEYS)["delayed"]
    return g.agg(observed="mean", flights="size").reset_index()


def compare(log: pd.DataFrame, observed: pd.DataFrame, overall_late_rate: float) -> dict:
    """Latest prediction per hub-airline-direction-hour joined to what happened."""
    latest = log.sort_values("logged_at_utc").drop_duplicates(KEYS, keep="last")
    m = latest.merge(observed, on=KEYS, how="inner")
    m = m[m["flights"] >= MIN_FLIGHTS]
    if len(m) < 2:
        return {"matched_hours": int(len(m)), "note": "not enough matched hours yet"}
    err = m["risk"] - m["observed"]
    base_err = overall_late_rate - m["observed"]
    corr = float(np.corrcoef(m["risk"], m["observed"])[0, 1]) if m["risk"].nunique() > 1 else None
    return {"matched_hours": int(len(m)),
            "mean_predicted": round(float(m["risk"].mean()), 3),
            "mean_observed": round(float(m["observed"].mean()), 3),
            "bias": round(float(err.mean()), 3),
            "mae": round(float(err.abs().mean()), 3),
            "mae_always_overall_rate": round(float(base_err.abs().mean()), 3),
            "correlation": None if corr is None else round(corr, 3)}


def run(log_file: Path | None = None,
        training_path: Path = ROOT / "data" / "processed" / "training.parquet",
        out_path: Path = ROOT / "models" / "live_monitor.json") -> dict:
    log_file = log_file or log_path()
    if not log_file.exists():
        return {"matched_hours": 0, "note": "no predictions logged yet"}
    training = pd.read_parquet(training_path)
    result = compare(pd.read_csv(log_file), observed_rates(training), float(training["delayed"].mean()))
    out_path.write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
