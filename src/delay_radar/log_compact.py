"""Tidy a prediction log: drop damaged and repeated rows, sort by time, optionally keep only recent days.

The log only ever grows, and a hiccup (a retried job from before repeat-safe logging, a hand edit) can
leave a few bad rows in it. This writes a cleaned COPY and never touches the original, so you can
compare the two and swap them yourself.

    python -m delay_radar.log_compact [log.csv] [--keep-days 90] [--out cleaned.csv]

Every column is kept as it was, so a cleaned log can replace the original as it stands."""
import argparse
import sys
from pathlib import Path

import pandas as pd

from delay_radar.config import log_path

KEY = ["logged_at_utc", "hub", "airline", "direction"]


def compact(raw: pd.DataFrame, keep_days: float | None = None) -> tuple[pd.DataFrame, dict]:
    """(cleaned rows, counts). Rows with a bad time, hub, direction or risk are dropped, repeats keep the
    last copy, and with keep_days only rows within that many days of the newest are kept."""
    counts = {"read": len(raw), "bad": 0, "repeated": 0, "too_old": 0, "kept": 0}
    need = set(KEY) | {"risk"}
    if raw.empty or not need <= set(raw.columns):
        counts["bad"] = len(raw)
        return raw.iloc[0:0], counts
    df = raw.copy()
    stamp = pd.to_datetime(df["logged_at_utc"], errors="coerce", utc=True)
    risk = pd.to_numeric(df["risk"], errors="coerce")
    ok = (stamp.notna() & risk.between(0, 1) & df["direction"].isin(["departure", "arrival"])
          & df["hub"].notna() & df["airline"].notna())
    counts["bad"] = int((~ok).sum())
    df, stamp = df[ok], stamp[ok]
    df = df.assign(_t=stamp)
    before = len(df)
    df = df.drop_duplicates(["_t", "hub", "airline", "direction"], keep="last")
    counts["repeated"] = before - len(df)
    if keep_days is not None and not df.empty:
        cut = df["_t"].max() - pd.Timedelta(days=keep_days)
        before = len(df)
        df = df[df["_t"] >= cut]
        counts["too_old"] = before - len(df)
    df = df.sort_values("_t", kind="stable").drop(columns="_t")
    counts["kept"] = len(df)
    return df, counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?", default=None, help="the log file (default: from config.yaml)")
    ap.add_argument("--keep-days", type=float, default=None, help="keep only this many days before the newest row")
    ap.add_argument("--out", default=None, help="where to write the cleaned copy (default: <log>.cleaned.csv)")
    args = ap.parse_args(argv)
    src = Path(args.path) if args.path else log_path()
    if not src.exists():
        print(f"No log at {src}.")
        return 1
    out = Path(args.out) if args.out else src.with_suffix(".cleaned.csv")
    if out.resolve() == src.resolve():
        print("Refusing to overwrite the original: choose a different --out.")
        return 1
    cleaned, n = compact(pd.read_csv(src), args.keep_days)
    cleaned.to_csv(out, index=False)
    print(f"Read {n['read']} rows: dropped {n['bad']} bad, {n['repeated']} repeated, {n['too_old']} too old; "
          f"kept {n['kept']}. Wrote {out}. The original is unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
