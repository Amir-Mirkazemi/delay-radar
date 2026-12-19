"""Is this hub's number high for this time of day? Compare it with the log's own history.

Each hub's reading is its worst risk across airlines and directions in one run, as on the radar.
The usual value is the median, over earlier days, of that hub's average reading in the same UTC hour.
Nothing here needs training data: it only reads what the page itself has logged. A hub with fewer
than MIN_DAYS earlier days at this hour gets no comparison, because a median of one or two days is
a guess."""
import pandas as pd

MIN_DAYS = 3
SAME = 5          # within this many points counts as "about usual"


def worst_per_run(log: pd.DataFrame) -> pd.DataFrame:
    """One row per hub and run: the highest risk logged then (a fraction, 0 to 1)."""
    if log.empty:
        return pd.DataFrame(columns=["hub", "logged_at_utc", "risk"])
    return log.groupby(["hub", "logged_at_utc"], as_index=False)["risk"].max()


def compare(log: pd.DataFrame, now: pd.Timestamp | None = None) -> list[dict]:
    """Per hub: {"hub","now_pct","usual_pct","days","change","word"}, hubs in name order.

    `now` is a cut-off (default: the newest logged run); later rows are ignored."""
    runs = worst_per_run(log)
    if runs.empty:
        return []
    if now is not None:
        runs = runs[runs["logged_at_utc"] <= now]
        if runs.empty:
            return []
    runs = runs.assign(day=runs["logged_at_utc"].dt.floor("D"), hour=runs["logged_at_utc"].dt.hour)
    out = []
    for hub, g in runs.groupby("hub", sort=True):
        last = g.sort_values("logged_at_utc").iloc[-1]
        before = g[(g["hour"] == last["hour"]) & (g["day"] < last["day"])]
        per_day = before.groupby("day")["risk"].mean()
        if len(per_day) < MIN_DAYS:
            continue
        now_pct, usual = int(round(last["risk"] * 100)), int(round(per_day.median() * 100))
        change = now_pct - usual
        word = "higher than usual" if change > SAME else "lower than usual" if change < -SAME else "about usual"
        out.append({"hub": hub, "now_pct": now_pct, "usual_pct": usual, "days": int(len(per_day)),
                    "change": change, "word": word})
    return out
