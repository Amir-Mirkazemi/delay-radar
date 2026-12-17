"""Check the prediction log for damage: bad rows, duplicates, gaps between runs, hubs that stopped.

The log (history/log.csv) is the only record of what the page said and when, so every later check
(drift, accuracy against real delays) depends on it being sound. This reads it without changing it
and reports what it finds in plain words.

    python -m delay_radar.log_check [path] [--max-gap-minutes 90]
"""
import argparse
import sys
from pathlib import Path

import pandas as pd

from delay_radar import history
from delay_radar.config import hubs as config_hubs, load_config, log_path

MAX_GAP_MINUTES = 90          # runs are every 30 minutes; allow for a missed one or two


def inspect(path: Path, max_gap_minutes: float = MAX_GAP_MINUTES, hubs: list[str] | None = None) -> dict:
    """Facts about the log. A missing, empty or unreadable file gives rows=0, never an error."""
    out = {"rows": 0, "valid_rows": 0, "bad_rows": 0, "duplicate_rows": 0, "runs": 0,
           "first": None, "last": None, "gaps": [], "hubs": {}, "silent_hubs": []}
    if not Path(path).exists():
        return out
    try:
        raw = pd.read_csv(path)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
        return out
    out["rows"] = len(raw)
    good = history.load(path)                    # already drops bad times, risks and directions
    out["valid_rows"] = len(good)
    if {"logged_at_utc", "hub", "airline", "direction"} <= set(raw.columns):
        stamped = pd.to_datetime(raw["logged_at_utc"], errors="coerce", utc=True)
        key = pd.concat([stamped, raw[["hub", "airline", "direction"]]], axis=1)
        out["duplicate_rows"] = int(key.dropna().duplicated().sum())
    out["bad_rows"] = max(0, out["rows"] - out["valid_rows"] - out["duplicate_rows"])
    if good.empty:
        return out
    times = good["logged_at_utc"].drop_duplicates().sort_values()
    out["runs"] = len(times)
    out["first"], out["last"] = times.iloc[0].isoformat(), times.iloc[-1].isoformat()
    for a, b in zip(times, times.iloc[1:]):
        minutes = (b - a).total_seconds() / 60
        if minutes > max_gap_minutes:
            out["gaps"].append({"from": a.isoformat(), "to": b.isoformat(), "minutes": round(minutes)})
    for hub, g in good.groupby("hub"):
        out["hubs"][hub] = {"readings": len(g), "last": g["logged_at_utc"].max().isoformat()}
    newest = times.iloc[-1]
    expected = hubs if hubs is not None else list(out["hubs"])
    out["silent_hubs"] = sorted(h for h in expected
                                if h not in out["hubs"] or pd.Timestamp(out["hubs"][h]["last"]) < newest)
    return out


def report(facts: dict) -> str:
    """The facts as short lines, with PROBLEM on anything worth acting on."""
    if not facts["rows"]:
        return "The log is missing or empty: nothing to check yet."
    lines = [f"{facts['rows']} rows, {facts['valid_rows']} usable, over {facts['runs']} runs "
             f"({(facts['first'] or '?')[:16]} to {(facts['last'] or '?')[:16]} UTC)."]
    if facts["bad_rows"]:
        lines.append(f"PROBLEM: {facts['bad_rows']} rows have a bad time, hub, direction or risk and are ignored.")
    if facts["duplicate_rows"]:
        lines.append(f"PROBLEM: {facts['duplicate_rows']} rows repeat an earlier reading and are ignored.")
    for gap in facts["gaps"]:
        lines.append(f"PROBLEM: no run for {gap['minutes']} minutes ({gap['from'][:16]} to {gap['to'][:16]} UTC).")
    if facts["silent_hubs"]:
        lines.append("PROBLEM: not in the newest run: " + ", ".join(facts["silent_hubs"]) + ".")
    if len(lines) == 1:
        lines.append("No problems found.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?", default=None, help="the log file (default: from config.yaml)")
    ap.add_argument("--max-gap-minutes", type=float, default=MAX_GAP_MINUTES)
    args = ap.parse_args(argv)
    cfg = load_config()
    facts = inspect(Path(args.path) if args.path else log_path(), args.max_gap_minutes, config_hubs(cfg))
    text = report(facts)
    print(text)
    sys.exit(1 if "PROBLEM" in text else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
