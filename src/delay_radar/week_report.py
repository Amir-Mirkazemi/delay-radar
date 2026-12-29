"""The last seven days as a short Markdown note, from the prediction log.

    python -m delay_radar.week_report [path/to/log.csv] [--hub ATL]

One table (a row per hub: average, peak, time in the high band, calmest and busiest hour on that hub's own
clock) and one sentence naming the calmest and the busiest hub. It reads only the page's own log through
`delay_radar.weekly`, so it needs no model and no network, and says plainly when the log is too young."""
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from delay_radar import history as hist
from delay_radar import localtime, streaks, weekly
from delay_radar.config import log_path


def _clock(utc_hour: int, hub: str, on: date) -> str:
    local = localtime.local_label(utc_hour, hub, on)
    return f"{utc_hour:02d}:00 UTC" + (f" ({local})" if local else "")


def render(rows: list[dict], on: date, now: list[dict] | None = None) -> str:
    """The Markdown note for `rows` (from weekly.summarize), with hours worked out for date `on`."""
    if not rows:
        return ("# Delay Radar, last 7 days\n\nNot enough history yet: a hub needs two days and "
                f"{weekly.MIN_RUNS} runs before a week means anything.\n")
    lines = [f"# Delay Radar, last 7 days (to {on.isoformat()})", "",
             "| Hub | Days | Average | Peak | Time high | Calmest | Busiest |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f'| {r["hub"]} | {r["days"]} | {r["mean_pct"]}% | {r["max_pct"]}% | {r["share_high_pct"]}% | '
                     f'{_clock(r["calmest_hour_utc"], r["hub"], on)} | {_clock(r["busiest_hour_utc"], r["hub"], on)} |')
    by_name = sorted(rows, key=lambda r: r["hub"])
    calm = min(by_name, key=lambda r: r["mean_pct"])       # min and max keep the first of a tie: the earlier hub name
    busy = max(by_name, key=lambda r: r["mean_pct"])
    lines += ["", f'{calm["hub"]} was the calmest hub on average ({calm["mean_pct"]}%) and {busy["hub"]} the busiest '
              f'({busy["mean_pct"]}%). A reading is a hub\'s worst airline and direction in one run, '
              "from a weather-only model; it is a gauge, not a verdict for one flight."]
    if now:
        lines += ["", "Right now:", "", *(f"- {ln}" for ln in streaks.render(now).splitlines())]
    return "\n".join(lines) + "\n"


def split_args(argv: list[str]) -> tuple[Path, str | None]:
    """(log path, hub code or None) from `[log.csv] [--hub ATL]`. A bad option raises ValueError."""
    args, hub = list(argv), None
    if "--hub" in args:
        i = args.index("--hub")
        if i + 1 >= len(args) or len(args[i + 1]) != 3 or not args[i + 1].isalpha():
            raise ValueError("--hub needs a 3-letter airport code, such as ATL")
        hub = args[i + 1].upper()
        del args[i:i + 2]
    if len(args) > 1:
        raise ValueError("at most one log path")
    return (Path(args[0]) if args else log_path()), hub


def main(argv: list[str]) -> int:
    try:
        path, hub = split_args(argv)
    except ValueError as e:
        print(f"{e}. Usage: python -m delay_radar.week_report [log.csv] [--hub ATL]", file=sys.stderr)
        return 2
    try:
        log = hist.load(path)
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as e:
        print(f"Could not read the log {path}: {type(e).__name__}", file=sys.stderr)
        return 1
    rows = [r for r in weekly.summarize(log) if hub is None or r["hub"] == hub]
    on = log["logged_at_utc"].max().date() if len(log) else date.today()
    now = [r for r in (streaks.streaks(log) if len(log) else []) if hub is None or r["hub"] == hub]
    print(render(rows, on, now), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
