"""Does a feature set actually help the live model? Measure it, don't assume it.

Trains the shipped feature set (A) and the shipped set plus live_features.NEW (B) on the same
data, scores both on the strict future test (train before the last 61 days, test on those days),
and bootstraps the AUC difference. B is only RECOMMENDED when its AUC is better by a margin AND
the 95% range of that gain stays above zero AND its probabilities (Brier score) are not worse.

Run:  python -m delay_radar.live_compare      (needs the training table; see live_model.py)
It writes models/live_compare.json and prints the table. It never replaces the shipped model."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score

from delay_radar import live_features as lf
from delay_radar import live_model as lm
from delay_radar import train_baseline as tb

MIN_AUC_GAIN = 0.003      # a gain smaller than this is not worth changing the model for
MAX_BRIER_WORSE = 0.0005
PARAMS = dict(random_state=42, max_iter=200, learning_rate=0.1)


def _X(df: pd.DataFrame, features: list[str], cats: dict) -> pd.DataFrame:
    X = df[features].copy()
    for c in lm.CAT:
        X[c] = pd.Categorical(X[c], categories=cats[c])
    return X


def predict(train: pd.DataFrame, test: pd.DataFrame, features: list[str]) -> np.ndarray:
    cats = {c: train[c].astype("category").cat.categories for c in lm.CAT}
    model = HistGradientBoostingClassifier(categorical_features="from_dtype", **PARAMS)
    model.fit(_X(train, features, cats), train["delayed"])
    return model.predict_proba(_X(test, features, cats))[:, 1]


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    return {"auc": float(roc_auc_score(y, p)), "brier": float(brier_score_loss(y, p)),
            "accuracy": float(accuracy_score(y, p > 0.5))}


def bootstrap_gain(y: np.ndarray, pa: np.ndarray, pb: np.ndarray, n_boot: int = 100, seed: int = 0) -> tuple[float, float]:
    """95% range of AUC(B) - AUC(A) over resamples of the test rows (same rows for both models)."""
    rng = np.random.default_rng(seed)
    gains = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() == y[idx].max():
            continue
        gains.append(roc_auc_score(y[idx], pb[idx]) - roc_auc_score(y[idx], pa[idx]))
    lo, hi = np.percentile(gains, [2.5, 97.5])
    return float(lo), float(hi)


def recommend(a: dict, b: dict, gain_range: tuple[float, float]) -> tuple[bool, str]:
    """The rule, on its own so it can be tested without training anything."""
    gain = b["auc"] - a["auc"]
    if gain < MIN_AUC_GAIN:
        return False, f"AUC gain {gain:+.4f} is below the {MIN_AUC_GAIN} margin"
    if gain_range[0] <= 0:
        return False, f"AUC gain {gain:+.4f} is not clearly above zero (95% range {gain_range[0]:+.4f} to {gain_range[1]:+.4f})"
    if b["brier"] - a["brier"] > MAX_BRIER_WORSE:
        return False, f"probabilities got worse (Brier {a['brier']:.4f} -> {b['brier']:.4f})"
    return True, f"AUC {a['auc']:.4f} -> {b['auc']:.4f}, 95% range of the gain {gain_range[0]:+.4f} to {gain_range[1]:+.4f}"


def compare(df: pd.DataFrame, test_days: int = 61, n_boot: int = 100) -> dict:
    """df needs lm.FEATURES, delayed and flight_date. Returns both scorecards and the verdict."""
    df = lf.add(df)
    train, test = tb.split_future(df, test_days)
    y = test["delayed"].to_numpy()
    pa = predict(train, test, lm.FEATURES)
    pb = predict(train, test, lm.FEATURES + lf.NEW)
    a, b = metrics(y, pa), metrics(y, pb)
    rng = bootstrap_gain(y, pa, pb, n_boot)
    ok, why = recommend(a, b, rng)
    return {"n_train": int(len(train)), "n_test": int(len(y)), "late_rate": float(y.mean()),
            "shipped": a, "with_new_features": b, "new_features": lf.NEW,
            "auc_gain": b["auc"] - a["auc"], "auc_gain_95_range": list(rng),
            "recommend": ok, "reason": why}


def run(df: pd.DataFrame, out_dir: Path = lm.MODELS, n_boot: int = 100) -> dict:
    result = compare(df, n_boot=n_boot)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "live_compare.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    r = run(lm.load_training_table())
    print(f"Strict future test: {r['n_test']:,} flights, trained on {r['n_train']:,}")
    for name, key in [("shipped features", "shipped"), ("+ new features", "with_new_features")]:
        m = r[key]
        print(f"  {name:<18} AUC {m['auc']:.4f}  Brier {m['brier']:.4f}  accuracy {m['accuracy']:.1%}")
    print(f"AUC gain {r['auc_gain']:+.4f}, 95% range {r['auc_gain_95_range'][0]:+.4f} to {r['auc_gain_95_range'][1]:+.4f}")
    print(("RECOMMENDED: " if r["recommend"] else "NOT recommended: ") + r["reason"])
