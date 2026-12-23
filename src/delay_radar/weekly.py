"""The last seven days at each hub, from the page's own prediction log.

The board shows now and the strip shows a day. This answers "is this hub usually calm?": over the
last 7 days, its average and peak reading, how often it sat in the high band, and which UTC hours it
tended to be calmest and busiest. Like `usual`, it reads only what the page itself has logged and
needs no training data. A hub with under two days or under MIN_RUNS runs gets nothing, because a
"week" made of a few readings is a guess.

A reading here is the hub's worst risk across airlines and directions in one run (the number on the
radar), so a hub with several airlines is judged by whichever was worst."""
import pandas as pd

from delay_radar import site_data
from delay_radar.usual import worst_per_run

DAYS = 7
MIN_RUNS = 48         # a day of half-hourly runs
MIN_DAYS = 2


def _hour_of(series: pd.Series, pick) -> int:
    """The UTC hour whose median reading is the lowest (pick=min) or highest (pick=max). A tie goes to the earlier hour."""
    by_hour = series.groupby(series.index.hour).median().sort_index()
    best = pick(by_hour)
    return int(by_hour[by_hour == best].index[0])


def summarize(log: pd.DataFrame, now: pd.Timestamp | None = None, days: int = DAYS) -> list[dict]:
    """Per hub, in name order: {"hub","days","runs","mean_pct","max_pct","share_high_pct","calmest_hour_utc",
    "busiest_hour_utc"}. `now` is a cut-off (default: the newest logged run); older than `days` is ignored."""
    runs = worst_per_run(log)
    if runs.empty:
        return []
    end = runs["logged_at_utc"].max() if now is None else now
    runs = runs[(runs["logged_at_utc"] <= end) & (runs["logged_at_utc"] > end - pd.Timedelta(days=days))]
    out = []
    for hub, g in runs.groupby("hub", sort=True):
        g = g.sort_values("logged_at_utc")
        distinct_days = g["logged_at_utc"].dt.floor("D").nunique()
        if len(g) < MIN_RUNS or distinct_days < MIN_DAYS:
            continue
        pct = (g["risk"] * 100).round().astype(int)
        by_time = pd.Series(pct.to_numpy(), index=g["logged_at_utc"])
        high = sum(1 for p in pct if site_data.level_of_pct(int(p)) == "High")
        out.append({"hub": hub, "days": int(distinct_days), "runs": int(len(g)),
                    "mean_pct": int(round(pct.mean())), "max_pct": int(pct.max()),
                    "share_high_pct": int(round(100 * high / len(g))),
                    "calmest_hour_utc": _hour_of(by_time, min), "busiest_hour_utc": _hour_of(by_time, max)})
    return out
