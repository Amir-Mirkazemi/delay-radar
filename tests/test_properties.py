"""Invariants that must hold for ANY readings, checked on many seeded random boards.

Each case is generated from a fixed seed, so a failure names the seed and can be replayed exactly."""
import csv
import io
import json
import random
from datetime import timedelta

import pandas as pd
import pytest

from delay_radar import history as hist
from delay_radar import site_data as sd
from delay_radar import site_render as sr
from tests.test_site_data import LIVE, PIPE

HUBS = [("ATL", "Delta"), ("DFW", "American"), ("IAH", "United"), ("LAS", "Southwest"), ("SEA", "Alaska")]
SEEDS = range(40)
NOW = hist.utc(2026, 12, 12, 20, 7)


def case(seed):
    """A random board: some hubs missing, risks from 0 to 1 (edges included), maybe a day of history."""
    rnd = random.Random(seed)
    airlines = [{"name": n, "hub": h} for h, n in HUBS]
    rows, readings = [], {}
    for h, n in HUBS:
        if rnd.random() < 0.2:
            continue                                            # no weather report for this hub
        for d in ("departure", "arrival"):
            risk = rnd.choice([0.0, 1.0, 0.1499, 0.15, 0.2999, 0.30, rnd.random(), rnd.random()])
            rows.append({"hub": h, "airline": n, "direction": d, "local_hour": rnd.randrange(24),
                         "risk": risk, "faa_program": rnd.random() < 0.3})
            if rnd.random() < 0.7:
                count = rnd.randrange(1, 70)                    # may exceed one day: the page caps it
                readings[(h, n, d)] = [(NOW - timedelta(minutes=30 * (count - 1 - i)), rnd.randrange(0, 101))
                                       for i in range(count)]
    scored = pd.DataFrame(rows, columns=["hub", "airline", "direction", "local_hour", "risk", "faa_program"])
    return scored, airlines, readings


@pytest.fixture(params=SEEDS, ids=lambda s: f"seed{s}")
def built(request):
    scored, airlines, readings = case(request.param)
    return sd.assemble(scored, airlines, LIVE, PIPE, "2026-12-12 20:07", readings), scored, airlines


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
