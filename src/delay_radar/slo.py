"""How often did the page actually get a fresh reading? A service-level objective measured from the log.

The live job is scheduled every 30 minutes. For the last 7 days this counts how many of those half-hour
slots have at least one run in the prediction log, and how long the longest gap between runs was.

The objective: at least 95% of the slots covered, and no gap longer than 3 hours. Those are the numbers the
freshness check already uses for "stale" (three hours), written down so they can be measured, not argued.

    python -m delay_radar.slo [log.csv]
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from delay_radar import history as hist
from delay_radar.config import log_path

SLOT_MINUTES = 30
WINDOW_DAYS = 7
TARGET_COVERAGE_PCT = 95.0
MAX_GAP_HOURS = 3.0


def measure(log: pd.DataFrame, now: datetime | None = None, days: int = WINDOW_DAYS) -> dict:
    """Coverage of the half-hour slots in the window, the longest gap and whether the objective was met.

    The slot that is still in progress is not counted, so a run that has simply not happened yet is no miss.
    A log that starts inside the window is judged from its first run, so a new project is not penalised for
    days before it existed."""
    now = pd.Timestamp(now or datetime.now(timezone.utc))
    slot = f"{SLOT_MINUTES}min"
    end = now.floor(slot)                                   # start of the slot in progress
    start = max(now - pd.Timedelta(days=days), log["logged_at_utc"].min() if len(log) else now).ceil(slot)
    runs = (log["logged_at_utc"].drop_duplicates().sort_values() if len(log) else pd.Series([], dtype="datetime64[ns, UTC]"))
    runs = runs[(runs >= start) & (runs < now)]
    expected = max(int((end - start) / pd.Timedelta(minutes=SLOT_MINUTES)), 0)
    covered = runs.dt.floor(slot)[runs.dt.floor(slot) < end].nunique() if len(runs) else 0
    gaps = runs.diff().dropna().dt.total_seconds() / 3600
    edge = [(runs.iloc[0] - start).total_seconds() / 3600, (now - runs.iloc[-1]).total_seconds() / 3600] if len(runs) else [(now - start).total_seconds() / 3600]
    longest = round(max([*gaps.tolist(), *edge], default=0.0), 1)
    coverage = round(100.0 * min(covered, expected) / expected, 1) if expected else None
    return {"window_days": days, "expected_slots": expected, "covered_slots": min(covered, expected),
            "coverage_pct": coverage, "longest_gap_hours": longest,
            "met": coverage is not None and coverage >= TARGET_COVERAGE_PCT and longest <= MAX_GAP_HOURS}


def format_report(m: dict) -> str:
    if m["coverage_pct"] is None:
        return "Not enough log yet to measure."
    verdict = "met" if m["met"] else "NOT met"
    return (f"Last {m['window_days']} days: {m['covered_slots']} of {m['expected_slots']} half-hour slots had a run "
            f"({m['coverage_pct']}%, target {TARGET_COVERAGE_PCT:g}%), longest gap {m['longest_gap_hours']} h "
            f"(limit {MAX_GAP_HOURS:g} h). Objective {verdict}.")


def main(argv: list[str], now: datetime | None = None) -> int:
    path = Path(argv[0]) if argv else log_path()
    m = measure(hist.load(path), now)
    print(format_report(m))
    return 0 if m["met"] or m["coverage_pct"] is None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
