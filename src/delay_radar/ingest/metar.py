"""NOAA Aviation Weather Center METAR (no key). https://aviationweather.gov/api/data"""
import json
from delay_radar.ingest.http import get_text
from delay_radar.ingest.raw import save_raw

URL = "https://aviationweather.gov/api/data/metar"
FIELDS = ["icaoId", "obsTime", "temp", "dewp", "wdir", "wspd", "wgst", "visib", "altim", "fltCat", "rawOb"]


def fetch(icao_ids: list[str]) -> str:
    text = get_text(URL, params={"ids": ",".join(icao_ids), "format": "json"})
    save_raw("metar", "_".join(icao_ids), text)
    return text


def parse(text: str) -> list[dict]:
    rows = json.loads(text) if text.strip() else []
    return [{k: row.get(k) for k in FIELDS} for row in rows]
