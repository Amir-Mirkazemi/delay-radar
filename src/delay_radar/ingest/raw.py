"""Every ingest writes the untouched API response to data/raw first (raw layer),
so parsing bugs can be fixed and replayed without calling the API again."""
import json
from datetime import datetime, timezone
from pathlib import Path

from delay_radar.config import ROOT


def save_raw(source: str, key: str, payload: str | bytes) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    d = ROOT / "data" / "raw" / source
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{ts}_{key}.txt"
    p.write_bytes(payload if isinstance(payload, bytes) else payload.encode())
    return p
