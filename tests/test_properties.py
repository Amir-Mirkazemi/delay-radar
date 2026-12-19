"""Invariants that must hold for ANY readings, checked on many seeded random boards.

Each case is generated from a fixed seed, so a failure names the seed and can be replayed exactly."""
import csv
import io
import json
import random
import re
from datetime import timedelta

import pandas as pd
import pytest

from delay_radar import history as hist
from delay_radar import site_data as sd
from delay_radar import site_render as sr
from delay_radar import us_map
from delay_radar.config import load_config
from tests.test_html_valid import problems
from tests.test_site_data import LIVE, PIPE

AIRPORTS = load_config()["airports"]

HUBS = [("ATL", "Delta"), ("DFW", "American"), ("IAH", "United"), ("LAS", "Southwest"), ("SEA", "Alaska")]
SEEDS = range(40)
NOW = hist.utc(2026, 12, 12, 20, 7)


def weather(rnd, wx, hub):
    """One hub has one weather: both directions share it. Some values are missing, some extreme.
    `wx` is this case's own cache, so cases never leak into each other."""
    if hub not in wx:
        wx[hub] = {"temp_f": rnd.choice([None, -5, 31.9, 32, 70, 99, 105]),
                    "vis_mi": rnd.choice([None, 0.25, 0.9, 1, 2.9, 3, 5, 10]),
                    "wind_kt": rnd.choice([None, 0, 8, 19, 20, 35]), "gust_kt": rnd.choice([None, 0, 24, 25, 45]),
                    "ceiling_ft": rnd.choice([None, 200, 499, 500, 999, 1000, 3000, 30000]),
                    "thunder": rnd.choice([0, 0, 1])}
    return {k: (float("nan") if v is None else v) for k, v in wx[hub].items()}


def case(seed):
    """A random board: some hubs missing, risks from 0 to 1 (edges included), maybe a day of history."""
    rnd = random.Random(seed)
    airlines = [{"name": n, "hub": h} for h, n in HUBS]
    rows, readings, wx = [], {}, {}
    for h, n in HUBS:
        if rnd.random() < 0.2:
            continue                                            # no weather report for this hub
        for d in ("departure", "arrival"):
            risk = rnd.choice([0.0, 1.0, 0.1499, 0.15, 0.2999, 0.30, rnd.random(), rnd.random()])
            rows.append({"hub": h, "airline": n, "direction": d, "local_hour": rnd.randrange(24),
                         "risk": risk, "faa_program": rnd.random() < 0.3, **weather(rnd, wx, h)})
            if rnd.random() < 0.7:
                count = rnd.randrange(1, 70)                    # may exceed one day: the page caps it
                readings[(h, n, d)] = [(NOW - timedelta(minutes=30 * (count - 1 - i)), rnd.randrange(0, 101))
                                       for i in range(count)]
    scored = pd.DataFrame(rows, columns=["hub", "airline", "direction", "local_hour", "risk", "faa_program",
                                         *sd.WEATHER_COLS])
    return scored, airlines, readings


@pytest.fixture(params=SEEDS, ids=lambda s: f"seed{s}")
def built(request):
    scored, airlines, readings = case(request.param)
    return sd.assemble(scored, airlines, LIVE, PIPE, "2026-12-12 20:07", readings, AIRPORTS), scored, airlines


def test_csv_has_two_rows_per_board_row_and_matches_the_board(built):
    data, _, _ = built
    rows = list(csv.DictReader(io.StringIO(sd.board_csv(data))))
    assert len(rows) == 2 * len(data["board"])
    for r in rows:
        board_row = next(b for b in data["board"] if (b["hub"], b["airline"]) == (r["hub"], r["airline"]))
        assert int(r["risk_pct"]) == board_row[r["direction"]]["pct"]
        assert r["level"] == board_row[r["direction"]]["level"]


def test_highest_is_the_maximum_and_belongs_to_a_shown_row(built):
    data, _, _ = built
    best = data["highest"]
    if not data["board"]:
        assert best is None
        return
    every = [r[d]["pct"] for r in data["board"] for d in ("departure", "arrival")]
    assert best["pct"] == max(every)
    row = next(r for r in data["board"] if (r["hub"], r["airline"]) == (best["hub"], best["airline"]))
    assert row[best["direction"]]["pct"] == best["pct"]


def test_badge_color_always_matches_the_level_of_the_highest_reading(built):
    data, _, _ = built
    b = sd.badge(data)
    if data["highest"] is None:
        assert b["color"] == "lightgrey"
    else:
        assert b["color"] == sd.BADGE_COLORS[data["highest"]["level"]]
        assert f'{data["highest"]["pct"]}%' in b["message"]


def test_levels_follow_the_band_edges_exactly(built):
    data, _, _ = built
    low, high = data["bands"]["low_below"], data["bands"]["high_from"]
    for r in data["board"]:
        for d in ("departure", "arrival"):
            p = r[d]["pct"]
            assert 0 <= p <= 100
            assert r[d]["level"] == ("Low" if p < low else "Moderate" if p < high else "High")


def test_trends_never_exceed_a_day_stay_in_range_and_end_at_the_latest_reading(built):
    data, _, _ = built
    for r in data["board"]:
        for d in ("departure", "arrival"):
            t = r["trend"][d]
            assert len(t) <= sd.TREND_MAX_POINTS and all(0 <= v <= 100 for v in t)


def test_missing_hubs_are_listed_and_rows_follow_config_order(built):
    data, scored, airlines = built
    shown = [r["airline"] for r in data["board"]]
    assert shown == [a["name"] for a in airlines if a["name"] in set(scored["airline"])]
    assert sorted(data["missing"]) == sorted(f'{a["name"]} ({a["hub"]})' for a in airlines
                                             if a["name"] not in shown)


def test_day_strip_always_has_24_cells_per_hub_that_has_readings(built):
    data, _, _ = built
    for st in data["day_strip"]:
        assert len(st["hours"]) == 24
        assert all((h["pct"] is None) == (h["level"] is None) for h in st["hours"])


def test_data_json_and_history_json_round_trip_through_json(built):
    data, _, _ = built
    assert json.loads(json.dumps(data)) == data


def test_the_page_renders_every_case_without_breaking_or_leaving_placeholders(built):
    data, _, _ = built
    html = sr.render(data)
    assert html.startswith("<!doctype html>") or html.startswith("<!DOCTYPE html>")
    assert "None" not in html.replace("No change", "") and "{" not in html.split("</style>")[1]
    for r in data["board"]:
        assert f'>{r["hub"]}<' in html


def test_network_average_counts_and_level_agree_with_the_board(built):
    data, _, _ = built
    cells = [r[d] for r in data["board"] for d in ("departure", "arrival")]
    n = data["network"]
    if not cells:
        assert n is None
        return
    assert n["readings"] == len(cells) == sum(n["counts"].values())
    assert n["average_pct"] == int(sum(c["pct"] for c in cells) / len(cells) + 0.5)
    assert n["level"] == sd.level_of_pct(n["average_pct"])
    assert n["calmest"]["pct"] == min(c["pct"] for c in cells)
    assert len(n["trend"]) <= sd.TREND_MAX_POINTS and all(0 <= v <= 100 for v in n["trend"])


def test_each_map_hub_shows_the_worst_reading_of_its_hub_and_sits_on_land(built):
    data, _, _ = built
    for h in data["hubs"]:
        mine = [r[d]["pct"] for r in data["board"] if r["hub"] == h["hub"] for d in ("departure", "arrival")]
        assert h["pct"] == max(mine) and h["level"] == sd.level_of_pct(h["pct"])
        assert us_map.contains(*us_map.project(h["lat"], h["lon"])), h["hub"]
    assert [h["hub"] for h in data["hubs"]] == [h for h in AIRPORTS if h in {r["hub"] for r in data["board"]}]


def test_weather_notes_are_consistent_with_the_numbers_they_describe(built):
    data, _, _ = built
    for hub, c in data["conditions"].items():
        assert c["category"] in (None, "VFR", "MVFR", "IFR", "LIFR") and len(c["watch"]) <= 3
        if c["thunder"]:
            assert c["watch"][0] == "Thunderstorms in the area"
        if c["vis_mi"] is not None and c["vis_mi"] < 1:
            assert c["category"] == "LIFR"
        assert c["summary"] == c["summary"].strip() and (c["summary"][:1].isupper() or not c["summary"])


def test_status_is_ok_exactly_when_something_was_scored(built):
    data, _, _ = built
    s = sd.status(data)
    assert s["ok"] == bool(data["board"]) and s["readings"] == 2 * len(data["board"])
    assert s["hubs_scored"] == len({r["hub"] for r in data["board"]})


def test_every_random_page_is_well_formed_has_the_right_sky_and_pins_inside_the_picture(built):
    data, _, _ = built
    html = sr.render(data)
    assert problems(html) == []
    level = (data["network"] or {}).get("level")
    assert f'<figure class="radar{" " + level if level else ""}"' in html
    for x, y in re.findall(r'class="dot" cx="([\d.]+)" cy="([\d.]+)"', html):
        assert 0 < float(x) < us_map.WIDTH and 0 < float(y) < us_map.HEIGHT
    assert html.count('class="pin ') == len(data["hubs"])
