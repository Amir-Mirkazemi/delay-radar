"""Data quality checks that run before any model is trained.

A bad month of data (truncated download, schema change, wrong filter) should stop the
pipeline loudly, not quietly produce a worse model. Each check returns a list of plain-English
problems; `assert_ok` raises if there are any."""
import pandas as pd

REQUIRED = ["flight_date", "airline", "hub", "direction", "other_airport", "month",
            "day_of_week", "sched_hour", "delay_min", "delayed"]
MAX_NULL_RATE = {"airline": 0.0, "hub": 0.0, "direction": 0.0, "sched_hour": 0.0,
                 "delayed": 0.0, "delay_min": 0.0}
LATE_RATE_RANGE = (0.05, 0.50)   # share of flights 15+ min late, per month
MIN_MONTH_FRACTION = 0.5         # a month with under half the median rows is suspicious


class DataQualityError(Exception):
    pass


def check_training(df: pd.DataFrame, cfg: dict, today: pd.Timestamp | None = None) -> list[str]:
    problems = []
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return [f"missing columns: {missing}"]
    if df.empty:
        return ["table is empty"]

    for col, limit in MAX_NULL_RATE.items():
        rate = df[col].isna().mean()
        if rate > limit:
            problems.append(f"{col}: {rate:.1%} null (limit {limit:.0%})")

    if not df["delayed"].isin([0, 1]).all():
        problems.append("delayed has values other than 0 and 1")
    thr = cfg["delay_threshold_minutes"]
    if ((df["delay_min"] >= thr).astype(int) != df["delayed"]).any():
        problems.append(f"delayed does not match delay_min >= {thr}")

    hub_of = {a["name"]: a["hub"] for a in cfg["airlines"]}
    unknown = set(df["airline"].dropna()) - set(hub_of)
    if unknown:
        problems.append(f"unexpected airlines: {sorted(unknown)}")
    wrong_hub = df[df["airline"].map(hub_of) != df["hub"]]
    if len(wrong_hub):
        problems.append(f"{len(wrong_hub)} rows have a hub that is not the airline's own hub")
    if not df["direction"].isin(["arrival", "departure"]).all():
        problems.append("direction has values other than arrival/departure")
    if not df["sched_hour"].between(0, 23).all():
        problems.append("sched_hour outside 0-23")

    today = today if today is not None else pd.Timestamp.today()
    if df["flight_date"].max() > today:
        problems.append(f"flights dated in the future: {df['flight_date'].max().date()}")
    if df.duplicated().sum() > 0.001 * len(df):
        problems.append(f"{df.duplicated().sum()} duplicate rows")

    by_month = df.groupby(df["flight_date"].dt.to_period("M"))
    counts, late = by_month.size(), by_month["delayed"].mean()
    # the newest month is allowed to be partial
    full = counts.iloc[:-1] if len(counts) > 1 else counts
    median = full.median()
    for month, n in full.items():
        if n < MIN_MONTH_FRACTION * median:
            problems.append(f"{month}: only {n} rows (median month has {int(median)})")
    for month, rate in late.items():
        if not LATE_RATE_RANGE[0] <= rate <= LATE_RATE_RANGE[1]:
            problems.append(f"{month}: late rate {rate:.1%} outside "
                            f"{LATE_RATE_RANGE[0]:.0%}-{LATE_RATE_RANGE[1]:.0%}")
    return problems


def assert_ok(problems: list[str]) -> None:
    if problems:
        raise DataQualityError("Data quality check failed:\n- " + "\n- ".join(problems))


if __name__ == "__main__":
    from delay_radar.config import ROOT, load_config
    frame = pd.read_parquet(ROOT / "data" / "processed" / "training.parquet")
    found = check_training(frame, load_config())
    assert_ok(found)
    print(f"Data quality OK: {len(frame):,} rows, "
          f"{frame.flight_date.min().date()} to {frame.flight_date.max().date()}")
