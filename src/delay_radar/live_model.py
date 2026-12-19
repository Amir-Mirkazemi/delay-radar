"""Weather-only model for LIVE scoring.

Free live feeds give current weather but no per-flight schedule, so this model uses only
what we can know right now for a hub: airline, direction, month, weekday, local hour, and
weather. It cannot see an individual flight's aircraft history, so it answers "how likely
is a typical flight of this airline at this hub, this hour, to be 15+ minutes late?".

Only weather fields the live METAR can provide are used (no precipitation amount)."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score

from delay_radar import train_baseline as tb
from delay_radar.config import ROOT

CAT = ["airline", "direction"]
NUM = ["month", "day_of_week", "sched_hour"]
WEATHER = ["temp_f", "vis_mi", "wind_kt", "gust_kt", "ceiling_ft", "thunder"]
FEATURES = CAT + NUM + WEATHER
MODELS = ROOT / "models"


def to_X(df: pd.DataFrame, cats: dict) -> pd.DataFrame:
    X = df[FEATURES].copy()
    for c in CAT:
        X[c] = pd.Categorical(X[c], categories=cats[c])
    return X


def fit(train: pd.DataFrame):
    cats = {c: train[c].astype("category").cat.categories for c in CAT}
    model = HistGradientBoostingClassifier(categorical_features="from_dtype", random_state=42,
                                           max_iter=200, learning_rate=0.1)
    return model.fit(to_X(train, cats), train["delayed"]), cats


def reliability(y: np.ndarray, p: np.ndarray, bins: int = 5) -> list[dict]:
    """Predicted risk versus what happened, per probability band. This is what tells a reader
    whether '40% risk' really means about 40% of such flights were late."""
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[-1] += 1e-9
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({"predicted": round(float(p[m].mean()), 3),
                        "observed": round(float(y[m].mean()), 3), "n": int(m.sum())})
    return out


def train_and_save(df: pd.DataFrame, models_dir: Path = MODELS, test_days: int = 61) -> dict:
    """df needs FEATURES + delayed + flight_date. Scores on the strict future, then refits on all."""
    train, test = tb.split_future(df, test_days)
    model, cats = fit(train)
    p = model.predict_proba(to_X(test, cats))[:, 1]
    y = test["delayed"].to_numpy()
    metrics = {"n_test": int(len(y)), "late_rate": float(y.mean()),
               "accuracy": float(accuracy_score(y, p > 0.5)),
               "accuracy_always_on_time": float(1 - y.mean()),
               "auc": float(roc_auc_score(y, p)),
               "brier": float(brier_score_loss(y, p)),
               "brier_constant": float(brier_score_loss(y, np.full(len(y), train["delayed"].mean()))),
               "reliability": reliability(y, p),
               "sklearn_version": sklearn.__version__}
    final, cats = fit(df)
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "categories": cats, "features": FEATURES}, models_dir / "live.joblib")
    (models_dir / "live.json").write_text(json.dumps(metrics, indent=2))
    from delay_radar import registry
    registry.write(models_dir / "live.joblib")
    return metrics


def load_bundle(path: Path = MODELS / "live.joblib") -> dict:
    """Load the saved model, but refuse with a clear message if scikit-learn differs from the
    version that saved it (pickled models do not load reliably across versions)."""
    meta = path.with_name("live.json")
    if meta.exists():
        trained = json.loads(meta.read_text()).get("sklearn_version")
        if trained and trained != sklearn.__version__:
            raise RuntimeError(
                f"The live model was saved with scikit-learn {trained}, but {sklearn.__version__} "
                f"is installed. Install scikit-learn=={trained}, or retrain with "
                "`python -m delay_radar.live_model`.")
    from delay_radar import registry
    why = registry.problem(path)
    if why:
        raise RuntimeError(why)
    return joblib.load(path)


def load_training_table() -> pd.DataFrame:
    from delay_radar.config import hubs, load_config
    from delay_radar.ingest import iem
    df = pd.read_parquet(ROOT / "data" / "processed" / "training.parquet")
    return tb.add_weather(df, iem.load_all(hubs(load_config())))


if __name__ == "__main__":
    m = train_and_save(load_training_table())
    print(f"Weather-only live model, strict future test ({m['n_test']:,} flights)")
    print(f"  accuracy {m['accuracy']:.1%} (always 'on time': {m['accuracy_always_on_time']:.1%})")
    print(f"  AUC {m['auc']:.3f}   Brier {m['brier']:.4f} (constant guess: {m['brier_constant']:.4f})")
    for r in m["reliability"]:
        print(f"  predicted {r['predicted']:.0%} -> observed {r['observed']:.0%}  (n={r['n']:,})")
