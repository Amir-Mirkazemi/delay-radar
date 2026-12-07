"""Last accuracy pass, on the strict future test only (train before the last 61 days).
Compares four variants so each idea's gain is visible, not assumed:
  A  current model (one model, current features)
  B  A + hub congestion from ALL airlines
  C  B with separate departure and arrival models
  D  C with a blend of three model settings"""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, roc_auc_score

from delay_radar import hub_traffic, train_baseline as tb, tune
from delay_radar.config import ROOT

DEEPER = {"max_iter": 400, "learning_rate": 0.05, "max_leaf_nodes": 255, "min_samples_leaf": 100,
          "l2_regularization": 0.5}
SHALLOW = {"max_iter": 300, "learning_rate": 0.08, "max_leaf_nodes": 31, "min_samples_leaf": 200,
           "l2_regularization": 2.0}


def _predict(train: pd.DataFrame, test: pd.DataFrame, features: list[str], params: dict) -> np.ndarray:
    cats = {c: train[c].astype("category").cat.categories for c in tb.CAT}
    model = tb.fit(train, features, params)
    return model.predict_proba(tb.to_X(test, features, cats))[:, 1]


def predict_single(train, test, features, params_list) -> np.ndarray:
    return np.mean([_predict(train, test, features, p) for p in params_list], axis=0)


def predict_separate(train, test, features, params_list) -> np.ndarray:
    """One specialist per direction; each averages over `params_list` models."""
    out = np.zeros(len(test))
    for d in ["departure", "arrival"]:
        tr, mask = train[train["direction"] == d], (test["direction"] == d).to_numpy()
        out[mask] = predict_single(tr, test[mask], features, params_list)
    return out


def score(name: str, test: pd.DataFrame, p: np.ndarray) -> dict:
    row = {"variant": name}
    for label, mask in [("arr", test["direction"] == "arrival"), ("dep", test["direction"] == "departure"),
                        ("all", test["direction"].notna())]:
        m = mask.to_numpy()
        y = test["delayed"].to_numpy()[m]
        row[f"{label}_acc"] = accuracy_score(y, p[m] > 0.5)
        row[f"{label}_auc"] = roc_auc_score(y, p[m])
    return row


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    df = tb.load_features()
    df = hub_traffic.attach(df, pd.read_parquet(hub_traffic.OUT))
    print(f"All-airline congestion known for {df['all_sched_now'].notna().mean():.1%} of flights")
    train, test = tb.split_future(df)
    base = tb.NUM + tb.WEATHER + tb.CHAIN + tb.HISTORY + tb.RECENT + tb.ROUTE + tb.INFLIGHT + tb.EXTRA + tb.DIRRECENT
    more = base + hub_traffic.FEATURES
    best = tune.clean_params(json.loads((ROOT / "models" / "best_params.json").read_text()))
    rows = []
    for name, fn, feats, plist in [
            ("A current: one model", predict_single, base, [best]),
            ("B + all-airline hub congestion", predict_single, more, [best]),
            ("C + separate departure/arrival models", predict_separate, more, [best]),
            ("D + blend of 3 settings", predict_separate, more, [best, DEEPER, SHALLOW])]:
        print(f"Fitting {name} ...", flush=True)
        rows.append(score(name, test, fn(train, test, feats, plist)))
        print(pd.DataFrame(rows).round(3).to_string(index=False), "\n", flush=True)
    print("=== STRICT FUTURE TEST (last 61 days) ===")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
