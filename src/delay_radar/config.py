"""Where the project lives and how config.yaml is read: the repository root, the data folders and the loader."""
import os
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(ValueError):
    """config.yaml is not usable. The message lists every problem, so one run fixes them all."""


AIRLINE_FIELDS = ("name", "bts_code", "callsign_prefix", "hub")


def problems(cfg) -> list[str]:
    """Everything wrong with a loaded config, in plain words (empty when it is fine).

    Checked here, at load time, because a typo in config.yaml otherwise shows up hours later as a
    missing hub on the page or a KeyError inside a scheduled run."""
    if not isinstance(cfg, dict):
        return ["config.yaml must be a mapping with an `airlines` list"]
    rows = cfg.get("airlines")
    if not isinstance(rows, list) or not rows:
        return ["`airlines` must be a non-empty list"]
    out, seen = [], {k: {} for k in ("name", "bts_code", "callsign_prefix")}
    for i, a in enumerate(rows, 1):
        if not isinstance(a, dict):
            out.append(f"airlines item {i} must be a mapping")
            continue
        label = a.get("name") or f"item {i}"
        out += [f"airline {label}: missing `{f}`" for f in AIRLINE_FIELDS if not a.get(f)]
        for key, want in (("bts_code", 2), ("callsign_prefix", 3), ("hub", 3)):
            v = a.get(key)
            if v and not (isinstance(v, str) and len(v) == want and v.isupper() and v.isalpha()):
                out.append(f"airline {label}: `{key}` should be {want} capital letters, not {v!r}")
        for key, found in seen.items():
            v = a.get(key)
            if v and v in found:
                out.append(f"airline {label}: `{key}` {v!r} is already used by {found[v]}")
            elif v:
                found[v] = label
    threshold = cfg.get("delay_threshold_minutes")
    if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold <= 0:
        out.append("`delay_threshold_minutes` must be a whole number above 0")
    airports = cfg.get("airports")
    if not isinstance(airports, dict):
        out.append("`airports` must list each hub with city, lat and lon")
        return out
    for hub in sorted({a["hub"] for a in rows if isinstance(a, dict) and a.get("hub")}):
        info = airports.get(hub)
        if not isinstance(info, dict) or not info.get("city"):
            out.append(f"airport {hub}: needs a `city`")
            continue
        lat, lon = info.get("lat"), info.get("lon")
        if not isinstance(lat, (int, float)) or not -90 <= lat <= 90:
            out.append(f"airport {hub}: `lat` must be a number from -90 to 90")
        if not isinstance(lon, (int, float)) or not -180 <= lon <= 180:
            out.append(f"airport {hub}: `lon` must be a number from -180 to 180")
    return out


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    with open(path) as f:
        cfg = yaml.safe_load(f)
    found = problems(cfg)
    if found:
        raise ConfigError(f"{Path(path).name} has {len(found)} problem(s): " + "; ".join(found))
    return cfg


def hubs(cfg: dict) -> list[str]:
    return sorted({a["hub"] for a in cfg["airlines"]})


def icao(iata: str) -> str:
    """US airports: ICAO = 'K' + IATA (true for all five hubs)."""
    return "K" + iata


def log_path() -> Path:
    """Where live predictions are logged. DELAY_RADAR_LOG overrides it (the scheduled
    workflow points it at a file it keeps between runs)."""
    return Path(os.environ.get("DELAY_RADAR_LOG", ROOT / "data" / "predictions" / "log.csv"))
