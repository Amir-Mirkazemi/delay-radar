from pathlib import Path
from delay_radar.ingest import faa, metar, opensky

FX = Path(__file__).parent / "fixtures"


def test_metar_parse():
    rows = metar.parse((FX / "metar.json").read_text())
    assert rows[0]["icaoId"] == "KLAS" and rows[0]["fltCat"] == "VFR"


def test_faa_parse_finds_event_and_ignores_empty_types():
    ev = faa.parse((FX / "faa.xml").read_text())
    by_airport = {e["airport"]: e for e in ev}
    assert by_airport["SEA"]["delay_type"] == "Ground Delay Programs"
    assert by_airport["SEA"]["affects_airlines"] is True


def test_faa_ga_only_closure_does_not_count_as_airline_delay():
    ev = faa.parse((FX / "faa.xml").read_text())
    las = next(e for e in ev if e["airport"] == "LAS")
    assert las["affects_airlines"] is False


def test_opensky_filters_by_airline():
    flights = [{"callsign": "DAL123 ", "icao24": "a", "firstSeen": 1, "lastSeen": 2},
               {"callsign": "N123AB", "icao24": "b", "firstSeen": 1, "lastSeen": 2}]
    rows = opensky.to_rows(flights, {"DAL": "Delta"})
    assert len(rows) == 1 and rows[0]["airline"] == "Delta"
