"""Snapshot test: the page rendered from fixed inputs must match tests/fixtures/golden_page.html.

Any change to the markup or CSS shows up as a diff in review, so a visual change is never an accident.
After an intended change, regenerate with:  UPDATE_GOLDEN=1 python -m pytest tests/test_golden_page.py"""
import difflib
import os
import random
from datetime import timedelta
from pathlib import Path

import pandas as pd

from delay_radar import history as hist
from delay_radar import site_data as sd
from delay_radar import site_render as sr

GOLDEN = Path(__file__).parent / "fixtures" / "golden_page.html"
NOW = hist.utc(2026, 12, 12, 20, 7)
HUBS = [("ATL", "Delta"), ("DFW", "American"), ("IAH", "United"), ("LAS", "Southwest"), ("SEA", "Alaska")]
LIVE = {"auc": 0.7254, "accuracy": 0.747, "accuracy_always_on_time": 0.727, "n_test": 219927,
        "reliability": [{"predicted": 0.1, "observed": 0.12, "n": 37000}, {"predicted": 0.3, "observed": 0.29, "n": 9000},
                        {"predicted": 0.5, "observed": 0.52, "n": 1200}]}
PIPE = {"data_to": "2026-10-31", "rows": 219927, "metrics": {
    "arrivals_after_takeoff": {"accuracy": 0.947, "baseline_always_on_time": 0.774, "baseline_simple_rule": 0.909},
    "departures_before_departure": {"accuracy": 0.846, "baseline_always_on_time": 0.679, "baseline_simple_rule": None}}}


AIRPORTS = {"ATL": {"city": "Atlanta", "lat": 33.6407, "lon": -84.4277},
            "DFW": {"city": "Dallas", "lat": 32.8998, "lon": -97.0403},
            "IAH": {"city": "Houston", "lat": 29.9902, "lon": -95.3368},
            "LAS": {"city": "Las Vegas", "lat": 36.0840, "lon": -115.1537},
            "SEA": {"city": "Seattle", "lat": 47.4502, "lon": -122.3088}}
WEATHER = {   # fixed on purpose: one of each flight category, with something to watch at Seattle
    "ATL": {"temp_f": 61.0, "vis_mi": 10.0, "wind_kt": 7.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": 0},
    "DFW": {"temp_f": 66.0, "vis_mi": 6.0, "wind_kt": 12.0, "gust_kt": 19.0, "ceiling_ft": 2500.0, "thunder": 0},
    "IAH": {"temp_f": 72.0, "vis_mi": 4.0, "wind_kt": 9.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": 0},
    "LAS": {"temp_f": 58.0, "vis_mi": 10.0, "wind_kt": 5.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": 0},
    "SEA": {"temp_f": 41.0, "vis_mi": 2.0, "wind_kt": 14.0, "gust_kt": 26.0, "ceiling_ft": 800.0, "thunder": 0}}


def fixed_page() -> str:
    """Everything is seeded or fixed: no clock, no network, no files outside the repo."""
    rnd = random.Random(2026)
    rows, readings = [], {}
    for i, (hub, name) in enumerate(HUBS):
        for d in ("departure", "arrival"):
            series = [(NOW - timedelta(minutes=30 * (47 - k)), int(8 + 4 * i + rnd.randrange(0, 9))) for k in range(48)]
            readings[(hub, name, d)] = series
            rows.append({"hub": hub, "airline": name, "direction": d, "local_hour": 14,
                         "risk": series[-1][1] / 100, "faa_program": hub == "SEA", **WEATHER[hub]})
    airlines = [{"name": n, "hub": h} for h, n in HUBS]
    data = sd.assemble(pd.DataFrame(rows), airlines, LIVE, PIPE, "2026-12-12 20:07", readings, AIRPORTS)
    return sr.render(data)


def test_page_matches_the_golden_file():
    html = fixed_page()
    if os.environ.get("UPDATE_GOLDEN"):
        GOLDEN.write_text(html)
    expected = GOLDEN.read_text()
    if html != expected:
        diff = "".join(list(difflib.unified_diff(expected.splitlines(True), html.splitlines(True),
                                                 "golden", "now", n=1))[:40])
        raise AssertionError("The page changed. If that is intended, run with UPDATE_GOLDEN=1.\n" + diff)


def test_rendering_twice_gives_identical_bytes():
    assert fixed_page() == fixed_page()


def test_golden_file_is_a_complete_page_with_the_new_sections():
    text = GOLDEN.read_text()
    for needle in ("Delay Radar", 'class="spark', "The last 24 hours", 'class="reli"', 'class="acc"', "chg ",
                   'class="radar', 'class="map"', 'class="summary"', "IFR", "Watch: Low clouds (800 ft)"):
        assert needle in text, needle
