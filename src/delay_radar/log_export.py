"""Turn the prediction log into analysis-friendly files: Parquet for the readings, CSV for a daily rollup.

The log is a plain CSV that grows forever. For anything beyond a glance (notebooks, DuckDB, pandas)
a typed, compressed Parquet file is smaller and faster, and a one-row-per-day-and-hub summary answers
the usual question ("how did each hub do this week?") without a query.

    python -m delay_radar.log_export [log.csv] [--out exports]

Only usable rows are exported (the same ones the page uses). The log itself is never changed."""
import argparse
import sys
from pathlib import Path

import pandas as pd

from delay_radar import history
from delay_radar.config import ROOT, log_path

OUT = ROOT / "exports"


def empty_readings() -> pd.DataFrame:
    """No rows, but the same columns and types as a full day, so every Parquet partition has one schema."""
    text = pd.Categorical([], categories=pd.Index([], dtype="string"))
    return pd.DataFrame({"logged_at_utc": pd.Series(dtype="datetime64[ns, UTC]"), "hub": text, "airline": text,
                         "direction": text, "risk": pd.Series(dtype="float32"), "date_utc": pd.Series(dtype="object")})


def readings(log: pd.DataFrame) -> pd.DataFrame:
    """The usable readings with proper types, plus the UTC date, newest last."""
    df = log.copy()
    if df.empty:
        return empty_readings()
    for c in ("hub", "airline", "direction"):
        df[c] = df[c].astype("category")
    df["risk"] = df["risk"].astype("float32")
    df["date_utc"] = df["logged_at_utc"].dt.strftime("%Y-%m-%d")
    return df.reset_index(drop=True)


def daily(log: pd.DataFrame) -> pd.DataFrame:
    """One row per UTC day and hub: runs, readings, mean and highest risk, and the share of readings
    at or above the page's High line (30%). Risks are percents with one decimal."""
    if log.empty:
        return pd.DataFrame(columns=["date_utc", "hub", "runs", "readings", "mean_pct", "max_pct", "share_high_pct"])
    df = log.assign(date_utc=log["logged_at_utc"].dt.strftime("%Y-%m-%d"))
    g = df.groupby(["date_utc", "hub"], sort=True)
    out = g.agg(runs=("logged_at_utc", "nunique"), readings=("risk", "size"),
                mean_pct=("risk", lambda s: round(float(s.mean()) * 100, 1)),
                max_pct=("risk", lambda s: round(float(s.max()) * 100, 1)),
                share_high_pct=("risk", lambda s: round(float((s >= 0.30).mean()) * 100, 1))).reset_index()
    return out


def export(path: Path, out_dir: Path = OUT) -> dict:
    """Write readings.parquet and daily.csv into out_dir. Returns {"readings": rows, "days": rows}."""
    log = history.load(path)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = readings(log)
    rows.to_parquet(out_dir / "readings.parquet", index=False, compression="zstd")
    roll = daily(log)
    roll.to_csv(out_dir / "daily.csv", index=False)
    return {"readings": len(rows), "days": len(roll)}


def export_day(path: Path, day: str, out_dir: Path = OUT) -> dict:
    """Write one UTC day's readings as out_dir/dt=<day>/readings.parquet (Hive-style partition).

    Safe to run again for the same day: the partition is replaced, never appended to. Running it for each
    day of a range (a backfill) gives the same files as running it once per day as they happen."""
    log = history.load(path)
    rows = readings(log)
    rows = rows[rows["date_utc"] == day].drop(columns="date_utc")
    folder = out_dir / f"dt={day}"
    folder.mkdir(parents=True, exist_ok=True)
    target, tmp = folder / "readings.parquet", folder / "readings.parquet.tmp"
    rows.reset_index(drop=True).to_parquet(tmp, index=False, compression="zstd")
    tmp.replace(target)
    return {"day": day, "readings": len(rows), "path": str(target)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?", default=None, help="the log file (default: from config.yaml)")
    ap.add_argument("--out", default=str(OUT), help="folder to write into (default: exports/)")
    args = ap.parse_args(argv)
    counts = export(Path(args.path) if args.path else log_path(), Path(args.out))
    print(f"Wrote {counts['readings']} readings and {counts['days']} day-hub rows to {args.out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
