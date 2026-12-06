"""Baseline delay model. No weather yet, so this is the bar the weather features must beat.

Split: whole DAYS are held out (20%), never single flights, because flights on the same
day share weather/ATC conditions and would leak across a flight-level random split."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, roc_auc_score, brier_score_loss

from delay_radar.config import ROOT

CAT = ["airline", "direction", "other_airport"]
NUM = ["month", "day_of_week", "sched_hour"]
WEATHER = ["temp_f", "vis_mi", "wind_kt", "gust_kt", "precip_in", "ceiling_ft", "thunder"]


def split_by_day(df: pd.DataFrame, test_frac: float = 0.2, seed: int = 42):
    days = df["flight_date"].dt.normalize().unique()
    rng = np.random.default_rng(seed)
    test_days = set(rng.choice(days, size=int(len(days) * test_frac), replace=False))
    is_test = df["flight_date"].dt.normalize().isin(test_days)
    return df[~is_test], df[is_test]


def add_weather(df: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Left-join hub weather for the scheduled hour. Missing hours stay NaN (the model
    handles NaN natively) instead of being dropped or guessed."""
    return df.merge(weather, on=["hub", "flight_date", "sched_hour"], how="left")


def fit(train: pd.DataFrame, num: list[str] = NUM) -> HistGradientBoostingClassifier:
    X = train[CAT + num].copy()
    for c in CAT:
        X[c] = X[c].astype("category")
    model = HistGradientBoostingClassifier(categorical_features="from_dtype", max_iter=200,
                                           learning_rate=0.1, random_state=42)
    return model.fit(X, train["delayed"])


def predict(model, df: pd.DataFrame, categories: dict, num: list[str] = NUM) -> np.ndarray:
    X = df[CAT + num].copy()
    for c in CAT:
        X[c] = pd.Categorical(X[c], categories=categories[c])
    return model.predict_proba(X)[:, 1]


def evaluate(df: pd.DataFrame, num: list[str] = NUM) -> pd.DataFrame:
    train, test = split_by_day(df)
    model = fit(train, num)
    cats = {c: train[c].astype("category").cat.categories for c in CAT}
    p = predict(model, test, cats, num)
    y = test["delayed"].to_numpy()
    base = float(train["delayed"].mean())
    rows = [{"group": "ALL", "n": len(test), "late_rate": y.mean(),
             "acc_always_on_time": 1 - y.mean(), "acc_model": accuracy_score(y, p > 0.5),
             "auc": roc_auc_score(y, p), "brier_model": brier_score_loss(y, p),
             "brier_constant": brier_score_loss(y, np.full(len(y), base))}]
    for (a, d), g in test.assign(p=p).groupby(["airline", "direction"]):
        if g["delayed"].nunique() == 2:
            rows.append({"group": f"{a} {d}", "n": len(g), "late_rate": g["delayed"].mean(),
                         "acc_always_on_time": 1 - g["delayed"].mean(),
                         "acc_model": accuracy_score(g["delayed"], g["p"] > 0.5),
                         "auc": roc_auc_score(g["delayed"], g["p"]),
                         "brier_model": brier_score_loss(g["delayed"], g["p"]),
                         "brier_constant": brier_score_loss(g["delayed"], np.full(len(g), base))})
    return pd.DataFrame(rows).round(3)


if __name__ == "__main__":
    from delay_radar.config import load_config, hubs
    from delay_radar.ingest import iem
    df = pd.read_parquet(ROOT / "data" / "processed" / "training.parquet")
    pd.set_option("display.width", 200)
    print("=== Without weather ===")
    print(evaluate(df).to_string(index=False))
    if all(iem.raw_path(h).exists() for h in hubs(load_config())):
        dfw = add_weather(df, iem.load_all(hubs(load_config())))
        print(f"\nWeather matched for {dfw['temp_f'].notna().mean():.1%} of flights")
        print("=== With weather ===")
        print(evaluate(dfw, NUM + WEATHER).to_string(index=False))
    else:
        print("\nNo weather files yet: run  python3 -m delay_radar.fetch_weather")
