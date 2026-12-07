"""Tuning pass. Three time-ordered slices so the final test is never used to choose anything:
   train  = everything before the last 122 days
   val    = the 61 days before the test window   (used to pick model settings AND thresholds)
   test   = the last 61 days                     (touched once, for the final report)"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, brier_score_loss, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import ParameterSampler

from delay_radar import train_baseline as tb
from delay_radar.config import ROOT

FEATURES = tb.NUM + tb.WEATHER + tb.CHAIN + tb.HISTORY + tb.RECENT + tb.ROUTE + tb.INFLIGHT + tb.EXTRA + tb.DIRRECENT
SPACE = {"learning_rate": [0.03, 0.05, 0.08, 0.12], "max_iter": [300, 500, 800],
         "max_leaf_nodes": [31, 63, 127], "min_samples_leaf": [20, 50, 100, 200],
         "l2_regularization": [0.0, 0.5, 2.0]}


def split3(df: pd.DataFrame, days: int = 61):
    end = df["flight_date"].max()
    test_start, val_start = end - pd.Timedelta(days=days), end - pd.Timedelta(days=2 * days)
    return (df[df["flight_date"] <= val_start],
            df[(df["flight_date"] > val_start) & (df["flight_date"] <= test_start)],
            df[df["flight_date"] > test_start])


def predict(model, df, features, cats) -> np.ndarray:
    return model.predict_proba(tb.to_X(df, features, cats))[:, 1]


def search(train, val, features, n_iter=10, sample_n=1_000_000, seed=0) -> pd.DataFrame:
    """Random search on a sample of train (fast), scored on val."""
    cats = {c: train[c].astype("category").cat.categories for c in tb.CAT}
    sample = train.sample(min(sample_n, len(train)), random_state=seed)
    rows = []
    for i, params in enumerate(ParameterSampler(SPACE, n_iter=n_iter, random_state=seed)):
        model = tb.fit(sample, features, params)
        p = predict(model, val, features, cats)
        rows.append({**params, "val_auc": roc_auc_score(val["delayed"], p),
                     "val_brier": brier_score_loss(val["delayed"], p)})
        print(f"  [{i + 1}/{n_iter}] {params} -> val AUC {rows[-1]['val_auc']:.4f}", flush=True)
    return pd.DataFrame(rows).sort_values("val_auc", ascending=False).reset_index(drop=True)


INT_PARAMS = ("max_iter", "max_leaf_nodes", "min_samples_leaf")


def clean_params(raw: dict) -> dict:
    """pandas turns a mixed int/float row into all floats (300.0); the model needs real ints."""
    out = {k: raw[k] for k in SPACE if k in raw}
    return {k: (int(v) if k in INT_PARAMS else float(v)) for k, v in out.items()}


def best_threshold(y: np.ndarray, p: np.ndarray, grid=np.arange(0.2, 0.81, 0.02)) -> float:
    accs = [accuracy_score(y, p > t) for t in grid]
    return float(grid[int(np.argmax(accs))])


def group_thresholds(val: pd.DataFrame, p: np.ndarray) -> dict:
    v = val.assign(p=p)
    return {k: best_threshold(g["delayed"].to_numpy(), g["p"].to_numpy())
            for k, g in v.groupby(["airline", "direction"])}


def apply_thresholds(df: pd.DataFrame, p: np.ndarray, thr: dict) -> np.ndarray:
    t = np.array([thr.get((a, d), 0.5) for a, d in zip(df["airline"], df["direction"])])
    return p > t


def report(name, y, p, pred) -> dict:
    return {"model": name, "accuracy": accuracy_score(y, pred), "auc": roc_auc_score(y, p),
            "brier": brier_score_loss(y, p),
            "late_precision": precision_score(y, pred, zero_division=0),
            "late_recall": recall_score(y, pred, zero_division=0)}


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    df = tb.load_features()
    train, val, test = split3(df)
    print(f"train {len(train):,} rows | val {len(val):,} | test {len(test):,}\n")
    cats = {c: train[c].astype("category").cat.categories for c in tb.CAT}

    params_file = ROOT / "models" / "best_params.json"
    if "--reuse" in sys.argv and params_file.exists():
        best = clean_params(json.loads(params_file.read_text()))
        print("Reusing saved settings:", best)
    else:
        print("Random search (10 settings, on a 1M-row sample of train):")
        res = search(train, val, FEATURES)
        print("\n" + res.round(4).to_string(index=False))
        best = clean_params(res.iloc[0].to_dict())
        (ROOT / "models").mkdir(exist_ok=True)
        params_file.write_text(json.dumps(best, indent=2))
        print("\nBest settings:", best)

    print("\nFitting default and tuned models on the full train set...")
    default = tb.fit(train, FEATURES)
    tuned = tb.fit(train, FEATURES, best)
    p_def_val, p_tun_val = predict(default, val, FEATURES, cats), predict(tuned, val, FEATURES, cats)
    thr = group_thresholds(val, p_tun_val)           # thresholds chosen on VAL only
    y = test["delayed"].to_numpy()
    p_def, p_tun = predict(default, test, FEATURES, cats), predict(tuned, test, FEATURES, cats)

    rows = [{"model": "always predict on time", "accuracy": 1 - y.mean(), "auc": 0.5,
             "brier": np.nan, "late_precision": np.nan, "late_recall": 0.0},
            report("default settings, threshold 0.5", y, p_def, p_def > 0.5),
            report("tuned settings, threshold 0.5", y, p_tun, p_tun > 0.5),
            report("tuned settings + per-group thresholds", y, p_tun, apply_thresholds(test, p_tun, thr))]
    print("\n=== FINAL TEST (last 61 days, used once) ===")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    print("\nThresholds picked on validation:")
    print({f"{a} {d}": round(t, 2) for (a, d), t in thr.items()})
