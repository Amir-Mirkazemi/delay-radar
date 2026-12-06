"""NOAA Aviation Weather Center METAR (no key). https://aviationweather.gov/api/data"""
import json
import requests
from delay_radar.ingest.raw import save_raw

URL = "https://aviationweather.gov/api/data/metar"
FIELDS = ["icaoId", "obsTime", "temp", "dewp", "wdir", "wspd", "wgst", "visib", "altim", "fltCat", "rawOb"]


def fetch(icao_ids: list[str]) -> str:
    r = requests.get(URL, params={"ids": ",".join(icao_ids), "format": "json"}, timeout=30)
    r.raise_for_status()
    save_raw("metar", "_".join(icao_ids), r.text)
    return r.text


def parse(text: str) -> list[dict]:
    rows = json.loads(text) if text.strip() else []
    return [{k: row.get(k) for k in FIELDS} for row in rows]
