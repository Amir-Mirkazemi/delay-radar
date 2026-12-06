"""OpenSky arrivals/departures per airport. Window must be <= 2 days.
Auth is optional; registered accounts get 4,000 credits/day vs 400 anonymous.
Keep OPENSKY_TOKEN out of git (.env)."""
import os
import time
import requests
from delay_radar.ingest.raw import save_raw

BASE = "https://opensky-network.org/api/flights"


def fetch(kind: str, icao: str, begin: int, end: int) -> list[dict]:
    assert kind in ("arrival", "departure")
    headers = {}
    if tok := os.environ.get("OPENSKY_TOKEN"):
        headers["Authorization"] = f"Bearer {tok}"
    r = requests.get(f"{BASE}/{kind}", params={"airport": icao, "begin": begin, "end": end},
                     headers=headers, timeout=60)
    if r.status_code == 404:  # OpenSky answers 404 when no flights in window
        return []
    r.raise_for_status()
    save_raw("opensky", f"{kind}_{icao}", r.text)
    return r.json()


def to_rows(flights: list[dict], prefixes: dict[str, str]) -> list[dict]:
    """Keep only flights whose callsign starts with one of our airline prefixes."""
    out = []
    for f in flights:
        cs = (f.get("callsign") or "").strip()
        airline = next((a for p, a in prefixes.items() if cs.startswith(p)), None)
        if airline:
            out.append({"airline": airline, "callsign": cs, "icao24": f.get("icao24"),
                        "first_seen": f.get("firstSeen"), "last_seen": f.get("lastSeen"),
                        "dep": f.get("estDepartureAirport"), "arr": f.get("estArrivalAirport")})
    return out
