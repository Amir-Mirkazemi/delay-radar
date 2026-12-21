"""NOAA Aviation Weather Center METAR (no key). https://aviationweather.gov/api/data"""
import json
from delay_radar.ingest.http import get_text
from delay_radar.ingest.raw import save_raw

URL = "https://aviationweather.gov/api/data/metar"
FIELDS = ["icaoId", "obsTime", "temp", "dewp", "wdir", "wspd", "wgst", "visib", "altim", "fltCat", "rawOb"]


# The weather server sometimes answers 504 for several minutes. Five tries waiting 5, 10, 20 and 40
# seconds ride out a short outage; a longer one fails the run, which alerts and tries again in 30 minutes.
TRIES, WAIT = 5, 5.0


def fetch(icao_ids: list[str]) -> str:
    text = get_text(URL, params={"ids": ",".join(icao_ids), "format": "json"}, tries=TRIES, wait=WAIT)
    save_raw("metar", "_".join(icao_ids), text)
    return text


def parse(text: str) -> list[dict]:
    rows = json.loads(text) if text.strip() else []
    return [{k: row.get(k) for k in FIELDS} for row in rows]
