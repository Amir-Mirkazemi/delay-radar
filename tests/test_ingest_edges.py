"""The small ingest helpers that other tests only touch indirectly: the raw-response saver, OpenSky, the BTS
zip loaders and the weather download script. No network: requests and the IEM fetch are replaced."""
import io
import json
import runpy
import zipfile

import pandas as pd
import pytest

from delay_radar.ingest import bts, opensky, raw


def test_save_raw_keeps_the_untouched_response_under_the_source_name(tmp_path, monkeypatch):
    monkeypatch.setattr(raw, "ROOT", tmp_path)
    a = raw.save_raw("metar", "KATL_KSEA", '[{"x": 1}]')
    b = raw.save_raw("bts", "zip", b"\x00\x01binary")
    assert a.parent == tmp_path / "data" / "raw" / "metar" and a.name.endswith("_KATL_KSEA.txt")
    assert a.read_text() == '[{"x": 1}]' and b.read_bytes() == b"\x00\x01binary"
    assert a.name[:8].isdigit() and a.name[8] == "T"            # a UTC timestamp prefix


class Reply:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body if body is not None else []
        self.text = json.dumps(self._body)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._body


def test_opensky_returns_flights_saves_the_raw_answer_and_sends_a_token_only_when_set(monkeypatch, tmp_path):
    monkeypatch.setattr(raw, "ROOT", tmp_path)
    seen = {}

    def get(url, params=None, headers=None, timeout=None):
        seen.update(url=url, params=params, headers=headers, timeout=timeout)
        return Reply(200, [{"callsign": "DAL1 "}])
    monkeypatch.setattr(opensky.requests, "get", get)
    monkeypatch.delenv("OPENSKY_TOKEN", raising=False)
    assert opensky.fetch("arrival", "KATL", 1, 2) == [{"callsign": "DAL1 "}]
    assert seen["url"].endswith("/arrival") and seen["params"] == {"airport": "KATL", "begin": 1, "end": 2}
    assert seen["headers"] == {} and list((tmp_path / "data" / "raw" / "opensky").glob("*_arrival_KATL.txt"))
    monkeypatch.setenv("OPENSKY_TOKEN", "t0k")
    opensky.fetch("departure", "KSEA", 1, 2)
    assert seen["headers"] == {"Authorization": "Bearer t0k"}


def test_opensky_treats_404_as_no_flights_and_other_errors_as_errors(monkeypatch, tmp_path):
    monkeypatch.setattr(raw, "ROOT", tmp_path)
    monkeypatch.setattr(opensky.requests, "get", lambda *a, **k: Reply(404))
    assert opensky.fetch("arrival", "KATL", 1, 2) == []
    monkeypatch.setattr(opensky.requests, "get", lambda *a, **k: Reply(500))
    with pytest.raises(RuntimeError):
        opensky.fetch("arrival", "KATL", 1, 2)
    with pytest.raises(AssertionError):
        opensky.fetch("sideways", "KATL", 1, 2)


def test_opensky_rows_keep_only_our_airlines_and_tolerate_blank_callsigns():
    flights = [{"callsign": "DAL123 ", "icao24": "a1", "firstSeen": 1, "lastSeen": 2, "estDepartureAirport": "KATL",
                "estArrivalAirport": "KSEA"},
               {"callsign": "N12345", "icao24": "b2"}, {"callsign": None}, {}]
    rows = opensky.to_rows(flights, {"DAL": "Delta", "SWA": "Southwest"})
    assert rows == [{"airline": "Delta", "callsign": "DAL123", "icao24": "a1", "first_seen": 1, "last_seen": 2,
                     "dep": "KATL", "arr": "KSEA"}]


def bts_zip(path, rows):
    cols = ["FlightDate", "Reporting_Airline", "Tail_Number", "Origin", "Dest", "CRSDepTime", "CRSArrTime", "DepDelay",
            "ArrDelay", "ArrDel15", "Cancelled", "Diverted", "TaxiOut", "CRSElapsedTime", "Distance"]
    frame = pd.DataFrame(rows, columns=cols)
    buf = io.StringIO()
    frame.to_csv(buf, index=False)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("readme.txt", "ignore me")
        z.writestr("On_Time_2026_1.CSV", buf.getvalue())
    return path


ROWS = [
    ["2026-01-02", "DL", "N1", "ATL", "JFK", 800, 1000, 5, 20, 1, 0, 0, 12, 120, 760],     # hub flight, late
    ["2026-01-02", "DL", "N1", "JFK", "BOS", 1100, 1200, 0, 3, 0, 0, 0, 10, 60, 190],      # not a hub flight
    ["2026-01-02", "DL", "N2", "SEA", "ATL", 900, 1500, 0, 4, 0, 1, 0, 10, 300, 2180],     # cancelled
    ["2026-01-02", "AA", "N3", "DFW", "ORD", 700, 900, 0, 0, 0, 0, 0, 10, 120, 800],       # another airline
    ["2026-01-03", "DL", "N4", "ATL", "SEA", 700, 1000, 0, 10, 0, 0, 1, 10, 300, 2180],    # diverted
]


def test_bts_loaders_filter_airlines_hubs_and_flag_late_arrivals(tmp_path):
    z = bts_zip(tmp_path / "bts.zip", ROWS)
    flights = bts.load_zip(z, ["DL"], ["ATL", "SEA"])
    assert list(flights["Origin"]) == ["ATL"] and list(flights["delayed"]) == [1]
    assert len(bts.load_zip(z, ["DL"], ["ATL"], threshold=25)) == 1 and bts.load_zip(z, ["DL"], ["ATL"], threshold=25)["delayed"].iloc[0] == 0
    chain = bts.load_chain(z, ["DL"])
    assert set(chain["Reporting_Airline"]) == {"DL"} and len(chain) == 4          # every DL flight, hub or not
    traffic = bts.load_hub_traffic(z, ["ATL"])
    assert set(traffic["Origin"]) | set(traffic["Dest"]) >= {"ATL"} and len(traffic) == 3 and "Tail_Number" not in traffic


def test_the_weather_download_script_asks_iem_once_per_hub_and_waits_between(monkeypatch, tmp_path, capsys):
    from delay_radar.config import hubs, load_config
    from delay_radar.ingest import iem
    calls, sleeps = [], []

    def fake_fetch(hub, start, end):
        calls.append((hub, start, end))
        p = tmp_path / f"{hub}.csv"
        p.write_text("x" * 10)
        return p
    monkeypatch.setattr(iem, "fetch", fake_fetch)
    monkeypatch.setattr("time.sleep", sleeps.append)
    runpy.run_module("delay_radar.fetch_weather", run_name="__main__")
    assert [c[0] for c in calls] == hubs(load_config()) and sleeps == [5] * len(calls)
    assert all(c[1:] == ("2023-08-31", "2026-09-02") for c in calls)
    assert "ATL ->" in capsys.readouterr().out
