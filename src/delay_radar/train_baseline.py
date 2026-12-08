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
CHAIN = ["prev_dep_delay", "prev_arr_delay"]
HISTORY = ["prev2_arr_delay", "turnaround_slack_min", "leg_number_today"]
ROUTE = ["sched_elapsed_min", "distance"]
INFLIGHT = ["own_dep_delay", "taxi_out"]  # arrivals only: known after takeoff
EXTRA = ["slack_after_prev_delay", "prev_gain", "tail_avg_delay_today"]
DIRRECENT = ["dir_recent_n", "dir_recent_late_rate", "dir_recent_mean_delay",
             "dir_last_hour_n", "dir_last_hour_mean_delay"]
RECENT = ["hub_recent_n", "hub_recent_late_rate"]
WEATHER = ["temp_f", "vis_mi", "wind_kt", "gust_kt", "precip_in", "ceiling_ft", "thunder"]


def split_by_day(df: pd.DataFrame, test_frac: float = 0.2, seed: int = 42):
    days = df["flight_date"].dt.normalize().unique()
    rng = np.random.default_rng(seed)
    test_days = set(rng.choice(days, size=int(len(days) * test_frac), replace=False))
    is_test = df["flight_date"].dt.normalize().isin(test_days)
    return df[~is_test], df[is_test]


def split_future(df: pd.DataFrame, test_days: int = 61):
    """Strict future test: train on everything before the last `test_days` days, test on those.
    This is how the model would really be used (never sees the future)."""
    cutoff = df["flight_date"].max() - pd.Timedelta(days=test_days)
    return df[df["flight_date"] <= cutoff], df[df["flight_date"] > cutoff]


def add_weather(df: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Left-join hub weather for the scheduled hour. Missing hours stay NaN (the model
    handles NaN natively) instead of being dropped or guessed."""
    return df.merge(weather, on=["hub", "flight_date", "sched_hour"], how="left")


def add_recent_hub_delays(df: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    """For each flight: how many of our flights at this hub, and what share were late, in the
    previous `window` COMPLETED hours (current hour excluded, so nothing from the future leaks).
    Computed from our own 5 airlines only, so it is a proxy for hub congestion."""
    d = df.assign(ts=df["flight_date"].dt.normalize() + pd.to_timedelta(df["sched_hour"], unit="h"))
    hourly = d.groupby(["hub", "ts"]).agg(n=("delayed", "size"), late=("delayed", "sum"))
    parts = []
    for hub, g in hourly.groupby(level="hub"):
        g = g.droplevel("hub").sort_index()
        g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="h"), fill_value=0)
        r = g.rolling(window, min_periods=1).sum().shift(1)  # hours t-window .. t-1
        r["hub_recent_late_rate"] = r["late"] / r["n"].where(r["n"] > 0)
        r = r.rename(columns={"n": "hub_recent_n"})[["hub_recent_n", "hub_recent_late_rate"]]
        r.insert(0, "hub", hub)
        parts.append(r.rename_axis("ts").reset_index())
    return d.merge(pd.concat(parts), on=["hub", "ts"], how="left").drop(columns="ts")


DEFAULT_PARAMS = {"max_iter": 200, "learning_rate": 0.1}


def to_X(df: pd.DataFrame, num: list[str], cats: dict) -> pd.DataFrame:
    """Feature matrix with the categorical levels FIXED from the training set, so train,
    validation and test are encoded identically."""
    X = df[CAT + num].copy()
    for c in CAT:
        X[c] = pd.Categorical(X[c], categories=cats[c])
    return X


def add_recent_by_direction(df: pd.DataFrame, window: int = 3) -> pd.DataFrame:
    """Like add_recent_hub_delays but separate for departures and arrivals, and in MINUTES:
    how many flights, what late share, and what average delay over the previous `window`
    completed hours, plus the same for just the last completed hour. Current hour excluded."""
    d = df.assign(ts=df["flight_date"].dt.normalize() + pd.to_timedelta(df["sched_hour"], unit="h"),
                  dm=df["delay_min"].clip(-30, 240))
    hourly = d.groupby(["hub", "direction", "ts"]).agg(
        n=("delayed", "size"), late=("delayed", "sum"), dsum=("dm", "sum"))
    parts = []
    for (hub, direction), g in hourly.groupby(level=["hub", "direction"]):
        g = g.droplevel(["hub", "direction"]).sort_index()
        g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="h"), fill_value=0)
        r3 = g.rolling(window, min_periods=1).sum().shift(1)
        r1 = g.shift(1)
        out = pd.DataFrame({
            "dir_recent_n": r3["n"],
            "dir_recent_late_rate": r3["late"] / r3["n"].where(r3["n"] > 0),
            "dir_recent_mean_delay": r3["dsum"] / r3["n"].where(r3["n"] > 0),
            "dir_last_hour_n": r1["n"],
            "dir_last_hour_mean_delay": r1["dsum"] / r1["n"].where(r1["n"] > 0)})
        out.insert(0, "direction", direction)
        out.insert(0, "hub", hub)
        parts.append(out.rename_axis("ts").reset_index())
    return d.merge(pd.concat(parts), on=["hub", "direction", "ts"], how="left").drop(columns=["ts", "dm"])


def fit(train: pd.DataFrame, num: list[str] = NUM, params: dict | None = None) -> HistGradientBoostingClassifier:
    cats = {c: train[c].astype("category").cat.categories for c in CAT}
    model = HistGradientBoostingClassifier(categorical_features="from_dtype", random_state=42,
                                           **(params or DEFAULT_PARAMS))
    return model.fit(to_X(train, num, cats), train["delayed"])


def load_features() -> pd.DataFrame:
    """Training table + hub weather + recent-hub-delay features (everything the model uses)."""
    from delay_radar.config import load_config, hubs
    from delay_radar.ingest import iem
    df = pd.read_parquet(ROOT / "data" / "processed" / "training.parquet")
    df = add_weather(df, iem.load_all(hubs(load_config())))
    return add_recent_by_direction(add_recent_hub_delays(df))


def predict(model, df: pd.DataFrame, categories: dict, num: list[str] = NUM) -> np.ndarray:
    X = df[CAT + num].copy()
    for c in CAT:
        X[c] = pd.Categorical(X[c], categories=categories[c])
    return model.predict_proba(X)[:, 1]


def evaluate(df: pd.DataFrame, num: list[str] = NUM, split=split_by_day) -> pd.DataFrame:
    train, test = split(df)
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


def simple_rule(test: pd.DataFrame):
    """The 'obvious' baseline a skeptic would propose, with no model at all:
    arrivals: late if the plane left its origin 15+ min late;
    departures: late if the previous leg landed 15+ min AFTER this flight's scheduled slack ran out."""
    need = ["own_dep_delay", "turnaround_slack_min", "prev_arr_delay"]
    if not all(c in test for c in need):
        return None
    arr = (test["own_dep_delay"] >= 15).fillna(False)
    dep = ((test["turnaround_slack_min"] - test["prev_arr_delay"]) <= -15).fillna(False)
    return np.where(test["direction"] == "arrival", arr, dep).astype(bool)


def by_direction(df: pd.DataFrame, num: list[str], split=split_by_day, params: dict | None = None) -> pd.DataFrame:
    """Accuracy per prediction moment: departures (forecast before departure) versus
    arrivals (forecast made after takeoff, when the plane's own departure delay is known)."""
    train, test = split(df)
    model = fit(train, num, params)
    cats = {c: train[c].astype("category").cat.categories for c in CAT}
    p = predict(model, test, cats, num)
    rule = simple_rule(test)
    rows = []
    for d, g in test.assign(p=p, rule=rule).groupby("direction"):
        rows.append({"forecast": {"departure": "departures (before departure)",
                                  "arrival": "arrivals (after takeoff)"}[d],
                     "n": len(g), "late_rate": g["delayed"].mean(),
                     "acc_always_on_time": 1 - g["delayed"].mean(),
                     "acc_simple_rule": (accuracy_score(g["delayed"], g["rule"])
                                         if rule is not None else np.nan),
                     "acc_model": accuracy_score(g["delayed"], g["p"] > 0.5),
                     "auc": roc_auc_score(g["delayed"], g["p"])})
    y, pp = test["delayed"].to_numpy(), p
    rows.append({"forecast": "ALL flights", "n": len(test), "late_rate": y.mean(),
                 "acc_always_on_time": 1 - y.mean(),
                 "acc_simple_rule": accuracy_score(y, rule) if rule is not None else np.nan,
                 "acc_model": accuracy_score(y, pp > 0.5), "auc": roc_auc_score(y, pp)})
    return pd.DataFrame(rows).round(3)


def summarize(df: pd.DataFrame, stages: dict, split=split_by_day) -> pd.DataFrame:
    rows = []
    for name, cols in stages.items():
        r = evaluate(df, cols, split).iloc[0]
        rows.append({"features": name, "auc": r["auc"], "brier_model": r["brier_model"],
                     "brier_constant": r["brier_constant"], "acc_model": r["acc_model"],
                     "acc_always_on_time": r["acc_always_on_time"]})
    return pd.DataFrame(rows).round(3)


if __name__ == "__main__":
    df = load_features()
    print(f"Previous leg known for {df['prev_arr_delay'].notna().mean():.1%} of flights, "
          f"weather for {df['temp_f'].notna().mean():.1%}\n")
    pd.set_option("display.width", 200)
    base = NUM + WEATHER + CHAIN + HISTORY + RECENT
    stages = {"schedule only": NUM, "+ weather": NUM + WEATHER,
              "+ previous leg": NUM + WEATHER + CHAIN,
              "+ turnaround & aircraft history": NUM + WEATHER + CHAIN + HISTORY,
              "+ recent hub delays": base,
              "+ route & in-flight info (arrivals, after takeoff)": base + ROUTE + INFLIGHT,
              "+ sharper aircraft & hub-direction signals": base + ROUTE + INFLIGHT + EXTRA + DIRRECENT}
    allf = base + ROUTE + INFLIGHT + EXTRA + DIRRECENT
    print("=== Random held-out days ===")
    print(summarize(df, stages).to_string(index=False))
    print("\n=== Accuracy by when the forecast is made (random held-out days) ===")
    print(by_direction(df, allf).to_string(index=False))
    print("\n=== Strict future test: train on everything before the last 61 days ===")
    print(by_direction(df, allf, split_future).to_string(index=False))
    print("\n=== Per airline and direction (all features, random held-out days) ===")
    print(evaluate(df, allf).to_string(index=False))
