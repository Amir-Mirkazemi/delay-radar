"""What would change the number? Re-score each hub's current reading under made-up weather.

The live model is weather-only, so the honest way to show what it has learned is to hold everything
else fixed (airline, direction, hour, weekday) and change only the weather. Each case here is the
model's own answer to a made-up situation. It is not a forecast, and it needs no training data:
only the saved model."""
import pandas as pd

from delay_radar import live_model as lm
from delay_radar.site_data import level_of_pct

# (key, label, the weather values to put in place of the real ones)
CASES = [
    ("clear", "Clear and calm", {"vis_mi": 10.0, "ceiling_ft": 30000.0, "wind_kt": 5.0,
                                 "gust_kt": 0.0, "thunder": 0}),
    ("fog", "Dense fog", {"vis_mi": 0.5, "ceiling_ft": 300.0, "thunder": 0}),
    ("gusts", "Strong gusts", {"wind_kt": 22.0, "gust_kt": 38.0}),
    ("storm", "Thunderstorm", {"thunder": 1, "vis_mi": 2.0, "ceiling_ft": 1500.0,
                               "wind_kt": 18.0, "gust_kt": 30.0}),
]


def rescore(bundle: dict, rows: pd.DataFrame, overrides: dict) -> pd.Series:
    """The model's risk for these rows with some weather columns replaced. The input is not changed."""
    changed = rows.copy()
    for column, value in overrides.items():
        changed[column] = value
    p = bundle["model"].predict_proba(lm.to_X(changed, bundle["categories"]))[:, 1]
    return pd.Series(p, index=rows.index)


def for_scored(bundle: dict, scored: pd.DataFrame, cases: list = CASES) -> list[dict]:
    """One entry per hub: its worst reading now and the worst reading under each made-up case.

    Empty when the table lacks the model's columns (older snapshots, tests), so callers can pass
    any scored table and the page simply shows nothing."""
    if scored.empty or not set(lm.FEATURES) | {"hub", "risk"} <= set(scored.columns):
        return []
    out = []
    for hub, rows in scored.groupby("hub", sort=False):
        now = int(round(float(rows["risk"].max()) * 100))
        row = {"hub": hub, "now_pct": now, "now_level": level_of_pct(now), "cases": []}
        for key, label, overrides in cases:
            pct = int(round(float(rescore(bundle, rows, overrides).max()) * 100))
            row["cases"].append({"key": key, "label": label, "pct": pct,
                                 "level": level_of_pct(pct), "change": pct - now})
        out.append(row)
    return out


# A typical calm day, used when there is no live reading to start from (the command line below).
BASE_WEATHER = {"temp_f": 60.0, "vis_mi": 10.0, "wind_kt": 5.0, "gust_kt": 0.0,
                "ceiling_ft": 30000.0, "thunder": 0}


def hub_frame(bundle: dict, cfg: dict, hub: str, hour: int, when: pd.Timestamp) -> pd.DataFrame:
    """A scored-style table for one hub on a calm day at the given local hour and date."""
    rows = [{"hub": hub, "airline": a["name"], "direction": d, "month": when.month,
             "day_of_week": when.dayofweek, "sched_hour": hour, **BASE_WEATHER}
            for a in cfg["airlines"] if a["hub"] == hub for d in ("departure", "arrival")]
    frame = pd.DataFrame(rows)
    if not frame.empty:
        frame["risk"] = rescore(bundle, frame, {}).round(3)
    return frame


def as_text(entries: list[dict]) -> str:
    """The what-if table as plain text for a terminal."""
    if not entries:
        return "No scores to show."
    labels = [c["label"] for c in entries[0]["cases"]]
    lines = [f'{"Hub":<5}{"Calm day":>10}' + "".join(f"{x:>16}" for x in labels)]
    for e in entries:
        lines.append(f'{e["hub"]:<5}{e["now_pct"]:>9}%' + "".join(f'{c["pct"]:>15}%' for c in e["cases"]))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> str:
    import argparse
    from datetime import datetime, timezone

    from delay_radar.config import hubs, load_config
    from delay_radar.ingest import iem
    ap = argparse.ArgumentParser(description="What the live model says for a hub under made-up weather.")
    ap.add_argument("hub", nargs="*", help="hub codes, such as ATL SEA (default: all five)")
    ap.add_argument("--hour", type=int, default=None, help="local hour 0-23 (default: the hub's hour now)")
    args = ap.parse_args(argv)
    cfg = load_config()
    if args.hour is not None and not 0 <= args.hour <= 23:
        raise SystemExit("--hour must be between 0 and 23")
    wanted = [h.upper() for h in args.hub] or hubs(cfg)
    unknown = [h for h in wanted if h not in hubs(cfg)]
    if unknown:
        raise SystemExit(f"Unknown hub: {', '.join(unknown)}. Known hubs: {', '.join(hubs(cfg))}")
    bundle = lm.load_bundle()                     # only after the arguments are known to be good
    frames = []
    for hub in wanted:
        local = pd.Timestamp(datetime.now(timezone.utc)).tz_convert(iem.HUB_TZ[hub])
        hour = local.hour if args.hour is None else args.hour
        frames.append(hub_frame(bundle, cfg, hub, hour, local))
    return as_text(for_scored(bundle, pd.concat(frames, ignore_index=True)))


if __name__ == "__main__":
    print(main())
