"""How long has each hub been in its current band? From the page's own prediction log.

    python -m delay_radar.streaks [path/to/log.csv] [--hub ATL]

A hub that is High now might have just crossed the line or might have been there since breakfast, and the board
cannot say which. For each hub this finds the newest run, its band, and walks back through earlier runs while
they were in the same band. A gap of more than 90 minutes between runs ends the streak, because a run that
failed or was skipped means we do not know what happened in between. Reads only the log; needs no model."""
import sys

import pandas as pd

from delay_radar import history as hist
from delay_radar import site_data
from delay_radar.usual import worst_per_run

MAX_GAP = pd.Timedelta(minutes=90)


def streaks(log: pd.DataFrame) -> list[dict]:
    """Per hub, in name order: {"hub","level","pct","since_utc","hours"}. `since_utc` is the first run of the streak
    and `hours` is the time from it to the newest run (0.0 for a streak of one run)."""
    runs = worst_per_run(log)
    out = []
    for hub, g in runs.groupby("hub", sort=True):
        g = g.sort_values("logged_at_utc").reset_index(drop=True)
        pcts = (g["risk"] * 100).round().astype(int)
        levels = [site_data.level_of_pct(int(p)) for p in pcts]
        times = list(g["logged_at_utc"])
        i = len(g) - 1
        while i > 0 and levels[i - 1] == levels[i] and times[i] - times[i - 1] <= MAX_GAP:
            i -= 1
        out.append({"hub": hub, "level": levels[-1], "pct": int(pcts.iloc[-1]),
                    "since_utc": times[i].strftime("%Y-%m-%d %H:%M"),
                    "hours": round((times[-1] - times[i]).total_seconds() / 3600, 1)})
    return out


def render(rows: list[dict]) -> str:
    if not rows:
        return "No runs logged yet."
    width = max(len(r["hub"]) for r in rows)
    lines = []
    for r in rows:
        how_long = "just now" if r["hours"] == 0 else f'for {r["hours"]:g} h'
        lines.append(f'{r["hub"].ljust(width)}  {r["level"]} ({r["pct"]}%) {how_long}, since {r["since_utc"]} UTC')
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    from delay_radar.week_report import split_args
    try:
        path, hub = split_args(argv)
    except ValueError as e:
        print(f"{e}. Usage: python -m delay_radar.streaks [log.csv] [--hub ATL]", file=sys.stderr)
        return 2
    try:
        log = hist.load(path)
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as e:
        print(f"Could not read the log {path}: {type(e).__name__}", file=sys.stderr)
        return 1
    rows = [r for r in (streaks(log) if len(log) else []) if hub is None or r["hub"] == hub]
    print(render(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
