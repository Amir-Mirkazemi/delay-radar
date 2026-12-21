"""Score current risk at each hub from live METAR + FAA status, and log every prediction.

The log is what makes live accuracy checkable later (see monitor.py): each row stores the
hub's LOCAL date and hour, so it can be matched against what BTS eventually reports.

FAA programs are shown next to the score but are NOT a model input: the history we trained
on has no FAA program data, so using it would be a guess."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from delay_radar import live_checks, sources
from delay_radar import live_model as lm
from delay_radar.config import hubs, icao, load_config, log_path
from delay_radar.ingest import faa, iem, metar

LOG_COLS = ["logged_at_utc", "hub", "airline", "direction", "local_date", "local_hour",
            "risk", "faa_program"]


def parse_visibility(v) -> float | None:
    """METAR visibility in statute miles: '10+', '3', '1/2', '1 1/2' -> float."""
    if v is None:
        return None
    s = str(v).strip().replace("+", "")
    try:
        total = 0.0
        for part in s.split():
            total += (float(part.split("/")[0]) / float(part.split("/")[1])) if "/" in part else float(part)
        return total
    except (ValueError, ZeroDivisionError, IndexError):
        return None


def parse_ceiling(raw: str) -> float:
    """Lowest broken/overcast/vertical-visibility layer in feet; no ceiling = clear (matches training)."""
    body = raw.split(" RMK")[0]
    layers = [int(h) * 100 for h in re.findall(r"\b(?:BKN|OVC|VV)(\d{3})", body)]
    return float(min(layers)) if layers else 30000.0


def has_thunder(raw: str) -> int:
    tokens = raw.split(" RMK")[0].split()[1:]    # skip the station id
    return int(any("TS" in t for t in tokens))


def observed_at(row: dict) -> str | None:
    """When the report was made, as ISO 8601 UTC. The feed gives epoch seconds; text is accepted too."""
    t = row.get("obsTime")
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    parsed = live_checks.parse_time(t)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if parsed else None


def weather_features(row: dict) -> dict:
    """One parsed METAR row (metar.parse) -> the model's weather columns, plus when it was observed."""
    raw = row.get("rawOb") or ""
    temp_c = row.get("temp")
    return {"temp_f": None if temp_c is None else temp_c * 9 / 5 + 32,
            "vis_mi": parse_visibility(row.get("visib")),
            "wind_kt": row.get("wspd") or 0,
            "gust_kt": row.get("wgst") or 0,
            "ceiling_ft": parse_ceiling(raw), "thunder": has_thunder(raw),
            "obs_utc": observed_at(row)}


def faa_programs(events: list[dict], hub_list: list[str]) -> dict:
    return {h: any(e["airport"] == h and e.get("affects_airlines", True) for e in events)
            for h in hub_list}


def score(bundle: dict, weather: dict, programs: dict, cfg: dict, now_utc: datetime) -> pd.DataFrame:
    """One row per airline x direction at its own hub, for the hub's current local hour."""
    rows = []
    for a in cfg["airlines"]:
        hub = a["hub"]
        if hub not in weather:
            continue
        local = pd.Timestamp(now_utc).tz_convert(iem.HUB_TZ[hub])
        for direction in ("departure", "arrival"):
            rows.append({"hub": hub, "airline": a["name"], "direction": direction,
                         "local_date": local.date().isoformat(), "local_hour": int(local.hour),
                         "month": local.month, "day_of_week": local.dayofweek,
                         "sched_hour": int(local.hour), **weather[hub]})
    if not rows:      # no hub had current weather: return an empty table, never a crash
        return pd.DataFrame(columns=LOG_COLS)
    df = pd.DataFrame(rows)
    df["risk"] = bundle["model"].predict_proba(lm.to_X(df, bundle["categories"]))[:, 1].round(3)
    df["faa_program"] = df["hub"].map(programs)
    df.insert(0, "logged_at_utc", pd.Timestamp(now_utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    return df


RECENT_ROWS = 500       # how far back to look for a repeat: far more than one run adds


def _already_logged(scored: pd.DataFrame, path: Path) -> pd.Series:
    """True for each scored row whose time, hub, airline and direction are already in the log's
    last rows, so running the same step twice (a retried job) cannot double-count a reading."""
    key = ["logged_at_utc", "hub", "airline", "direction"]
    try:
        recent = pd.read_csv(path, usecols=key, dtype=str).tail(RECENT_ROWS)
    except (OSError, ValueError, pd.errors.EmptyDataError, pd.errors.ParserError):
        return pd.Series(False, index=scored.index)
    seen = set(map(tuple, recent.itertuples(index=False, name=None)))
    mine = scored[key].astype(str)
    return pd.Series([tuple(r) in seen for r in mine.itertuples(index=False, name=None)], index=scored.index)


def append_log(scored: pd.DataFrame, path: Path | None = None) -> int:
    """Add the scored rows to the log and return how many were added. A row already there is skipped."""
    path = path or log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = scored[~_already_logged(scored, path)] if path.exists() else scored
    if fresh.empty:
        return 0
    fresh[LOG_COLS].to_csv(path, mode="a", header=not path.exists() or path.stat().st_size == 0, index=False)
    return len(fresh)


def snapshot(scored: pd.DataFrame, path: Path) -> Path:
    """Write the current scores as JSON so the live page can be built without scoring again."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["hub", "airline", "direction", "local_date", "local_hour", "risk", "faa_program"]
    rows = scored[cols].astype({"faa_program": bool}).to_dict(orient="records")
    path.write_text(json.dumps({"logged_at_utc": str(scored["logged_at_utc"].iloc[0]), "rows": rows},
                               indent=2))
    return path


def run(model_path: Path = lm.MODELS / "live.joblib", log: Path | None = None) -> pd.DataFrame:
    cfg = load_config()
    hub_list = hubs(cfg)
    seen = log.with_name("sources.csv") if log else sources.sources_path()
    rows = metar.parse(sources.timed(seen, "weather", metar.fetch, [icao(h) for h in hub_list]))
    weather = {r["icaoId"][1:]: weather_features(r) for r in rows if r.get("icaoId")}
    now = datetime.now(timezone.utc)
    weather, skipped = live_checks.split(weather, now)      # a garbled or stale report is not scored
    for hub, why in sorted(skipped.items()):
        print(f"Not scoring {hub}: {'; '.join(why)}", file=sys.stderr)
    programs = faa_programs(faa.parse(sources.timed(seen, "faa", faa.fetch)), hub_list)
    scored = score(lm.load_bundle(model_path), weather, programs, cfg, now)
    append_log(scored, log)
    scored.attrs["skipped"] = skipped
    return scored


if __name__ == "__main__":
    out = run()
    pd.set_option("display.width", 160)
    print(out[["hub", "airline", "direction", "local_hour", "risk", "faa_program"]].to_string(index=False))
