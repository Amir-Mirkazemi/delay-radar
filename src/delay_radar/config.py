import os
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def hubs(cfg: dict) -> list[str]:
    return sorted({a["hub"] for a in cfg["airlines"]})


def icao(iata: str) -> str:
    """US airports: ICAO = 'K' + IATA (true for all five hubs)."""
    return "K" + iata


def log_path() -> Path:
    """Where live predictions are logged. DELAY_RADAR_LOG overrides it (the scheduled
    workflow points it at a file it keeps between runs)."""
    return Path(os.environ.get("DELAY_RADAR_LOG", ROOT / "data" / "predictions" / "log.csv"))
