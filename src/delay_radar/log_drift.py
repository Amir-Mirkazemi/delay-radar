"""Has the model's output changed shape? Compare recent logged risks with earlier ones.

This looks only at what the model *said*, not at what happened, so it cannot say the model is
wrong. It can say the outputs moved (a population-stability index above 0.25 is the usual
"look at this" line) or froze (a hub that gives the same number run after run usually means a
stuck feed, not calm weather).

    python -m delay_radar.log_drift [path] [--recent-hours 24]
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from delay_radar import history
from delay_radar.config import log_path

BINS = [0, 0.10, 0.15, 0.20, 0.30, 0.45, 1.0001]      # around the page's 15% and 30% band edges
WATCH, ACT = 0.10, 0.25                                # the usual PSI reading lines
MIN_READINGS = 30                                       # fewer than this per side says nothing
STUCK_RUNS = 12                                         # six hours of identical values


def psi(earlier, recent, bins=BINS) -> float | None:
    """Population stability index of two samples of risks, or None when either is too small."""
    a, b = np.asarray(earlier, float), np.asarray(recent, float)
    if len(a) < MIN_READINGS or len(b) < MIN_READINGS:
        return None
    fa = np.histogram(a, bins)[0] / len(a)
    fb = np.histogram(b, bins)[0] / len(b)
    fa, fb = np.clip(fa, 1e-4, None), np.clip(fb, 1e-4, None)      # an empty bin must not blow up the log
    return float(sum((y - x) * math.log(y / x) for x, y in zip(fa, fb)))


def stuck(log: pd.DataFrame, runs: int = STUCK_RUNS) -> list[tuple]:
    """(hub, airline, direction) whose last `runs` logged risks are all identical."""
    out = []
    for key, g in log.groupby(history.KEY):
        tail = g.sort_values("logged_at_utc")["risk"].tail(runs)
        if len(tail) == runs and tail.nunique() == 1:
            out.append(key)
    return sorted(out)


def inspect(log: pd.DataFrame, recent_hours: float = 24) -> dict:
    out = {"psi": None, "verdict": "not enough data", "earlier": 0, "recent": 0, "stuck": []}
    if log.empty:
        return out
    cut = log["logged_at_utc"].max() - pd.Timedelta(hours=recent_hours)
    recent, earlier = log[log["logged_at_utc"] > cut], log[log["logged_at_utc"] <= cut]
    out.update(earlier=len(earlier), recent=len(recent), stuck=stuck(log))
    value = psi(earlier["risk"], recent["risk"])
    if value is not None:
        out["psi"] = round(value, 3)
        out["verdict"] = "stable" if value < WATCH else "shifting" if value < ACT else "moved"
    return out


def report(facts: dict) -> str:
    lines = []
    if facts["psi"] is None:
        lines.append(f"Not enough readings to compare ({facts['earlier']} earlier, {facts['recent']} recent; "
                     f"need {MIN_READINGS} each).")
    else:
        lines.append(f"Risk shift, recent vs earlier: PSI {facts['psi']} ({facts['verdict']}).")
        if facts["verdict"] == "moved":
            lines.append("PROBLEM: the model's outputs have changed shape. Check the weather feed before the model.")
    for hub, airline, direction in facts["stuck"]:
        lines.append(f"PROBLEM: {hub} {airline} {direction} gave the same number for the last {STUCK_RUNS} runs.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?", default=None)
    ap.add_argument("--recent-hours", type=float, default=24)
    args = ap.parse_args(argv)
    facts = inspect(history.load(Path(args.path) if args.path else log_path()), args.recent_hours)
    text = report(facts)
    print(text)
    sys.exit(1 if "PROBLEM" in text else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
