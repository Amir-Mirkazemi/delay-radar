"""More seeded invariants, for the pieces added with the reaction charts, the usual-for-this-hour
chips, the per-hub files and the log export. A failure names the seed, so it can be replayed."""
import random
import re

import pandas as pd
import pytest

from delay_radar import contracts, log_export, usual
from delay_radar import site_data as sd
from delay_radar import site_visuals as sv

SEEDS = range(40)


def random_log(rnd):
    rows = []
    start = pd.Timestamp("2026-12-01", tz="UTC")
    for hub in ("ATL", "DFW", "SEA")[: rnd.randint(1, 3)]:
        for i in range(rnd.randint(0, 400)):
            t = start + pd.Timedelta(minutes=30 * i)
            for d in ("departure", "arrival"):
                rows.append({"logged_at_utc": t, "hub": hub, "airline": "X", "direction": d,
                             "risk": round(rnd.random(), 3)})
    return pd.DataFrame(rows, columns=["logged_at_utc", "hub", "airline", "direction", "risk"])


@pytest.mark.parametrize("seed", SEEDS)
def test_usual_comparisons_are_always_internally_consistent(seed):
    rows = usual.compare(random_log(random.Random(seed)))
    assert [r["hub"] for r in rows] == sorted(r["hub"] for r in rows)
    for r in rows:
        assert 0 <= r["now_pct"] <= 100 and 0 <= r["usual_pct"] <= 100, seed
        assert r["days"] >= usual.MIN_DAYS and r["change"] == r["now_pct"] - r["usual_pct"], seed
        assert r["word"] == ("higher than usual" if r["change"] > usual.SAME else
                             "lower than usual" if r["change"] < -usual.SAME else "about usual"), seed


def random_curves(rnd):
    out = []
    for k in range(rnd.randint(0, 5)):
        n = rnd.randint(2, 9)
        xs = sorted(rnd.sample(range(0, 60000), n))
        out.append({"key": f"k{k}", "label": f"Input {k}", "unit": "u",
                    "points": [{"x": x, "pct": round(rnd.uniform(0, 100), 1)} for x in xs]})
    return out


@pytest.mark.parametrize("seed", SEEDS)
def test_reaction_charts_stay_inside_their_frame_and_share_one_scale(seed):
    curves = random_curves(random.Random(seed))
    html = sv.reacts(curves)
    assert html.count("<figure") == len(curves), seed
    for pts in re.findall(r'<polyline class="line" points="([^"]+)"', html):
        for pair in pts.split():
            x, y = map(float, pair.split(","))
            assert 0 <= x <= sv.REACT_W and 0 <= y <= sv.REACT_H, (seed, pair)
    drawn = [[float(p.split(",")[1]) for p in pts.split()]
             for pts in re.findall(r'<polyline class="line" points="([^"]+)"', html)]
    for (a, ya), (b, yb) in zip(zip(curves, drawn), list(zip(curves, drawn))[1:]):
        hi_a, hi_b = max(p["pct"] for p in a["points"]), max(p["pct"] for p in b["points"])
        # one shared scale: the curve that peaks higher is drawn at least as high up
        assert (hi_a >= hi_b) == (min(ya) <= min(yb)) or hi_a == hi_b or abs(min(ya) - min(yb)) < 0.06, seed


@pytest.mark.parametrize("seed", SEEDS)
def test_daily_rollup_adds_up_to_the_readings(seed):
    log = random_log(random.Random(seed))
    if log.empty:
        return
    roll = log_export.daily(log)
    assert roll["readings"].sum() == len(log), seed
    assert roll["mean_pct"].between(0, 100).all() and (roll["max_pct"] >= roll["mean_pct"]).all(), seed
    assert roll["share_high_pct"].between(0, 100).all(), seed


@pytest.mark.parametrize("seed", SEEDS)
def test_hub_files_always_meet_their_contract(seed):
    rnd = random.Random(seed)
    airlines = [{"name": "Delta", "hub": "ATL"}, {"name": "American", "hub": "DFW"}]
    board = []
    for a in airlines:
        pct = lambda: rnd.randint(0, 100)  # noqa: E731
        d, r = pct(), pct()
        board.append({"hub": a["hub"], "airline": a["name"], "local_hour": rnd.randint(0, 23), "faa_program": rnd.random() < .2,
                      "departure": {"pct": d, "level": sd.level_of_pct(d)}, "arrival": {"pct": r, "level": sd.level_of_pct(r)},
                      "trend": {"departure": [d], "arrival": [r]}, "change_3h": {"departure": None, "arrival": None}})
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "DFW": {"city": "Dallas", "lat": 32.9, "lon": -97.0}}
    data = {"generated_at_utc": "2026-12-18 12:00", "board": board, "scenarios": [], "usual": [],
            "hubs": sd.hub_summary(board, airports)}
    docs = sd.hub_docs(data, {"series": []})
    assert sorted(docs) == ["hubs/ATL.json", "hubs/DFW.json"], seed
    for name, doc in docs.items():
        assert contracts.check_hub(doc) == [], (seed, name)
