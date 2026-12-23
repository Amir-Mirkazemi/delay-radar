"""The page promises to be one small, self-contained file. These tests keep that promise honest."""
import json
import re
from datetime import timedelta

import pandas as pd

from delay_radar import history as hist
from delay_radar import site_data as sd
from delay_radar import site_render as sr
from delay_radar.config import load_config
from delay_radar.scenarios import CASES
from tests.test_properties import HUBS, NOW
from tests.test_site_data import LIVE, PIPE, scored

PAGE_BUDGET = 72_000       # bytes: the full page with a day of history, weather notes, the map, the radar, the what-if table, the reaction charts and the usual chips and the seven-day table
HISTORY_BUDGET = 30_000    # bytes: history.json for five hubs, both directions, 48 readings each


def full_day():
    rows, readings = [], {}
    for i, (h, n) in enumerate(HUBS):
        for d in ("departure", "arrival"):
            rows.append({"hub": h, "airline": n, "direction": d, "local_hour": 14,
                         "risk": 0.1 + 0.05 * i, "faa_program": i == 4})
            readings[(h, n, d)] = [(NOW - timedelta(minutes=30 * (47 - k)), 8 + (k * 7 + i) % 30) for k in range(48)]
    df = pd.DataFrame(rows)
    for col, val in {"temp_f": 28.0, "vis_mi": 1.5, "wind_kt": 22.0, "gust_kt": 34.0, "ceiling_ft": 600.0, "thunder": 1}.items():
        df[col] = val                                  # the wordiest weather: every note and watch line shown
    return df, [{"name": n, "hub": h} for h, n in HUBS], readings


def full_what_if():
    """The widest what-if table: every hub, every case, three-digit changes shown."""
    return [{"hub": h, "now_pct": 12, "now_level": "Low",
             "cases": [{"key": key, "label": label, "pct": 99, "level": "High", "change": 87}
                       for key, label, _ in CASES]} for h, _ in HUBS]


def full_sensitivity():
    """The widest set of reaction charts: all five inputs, eight points each, long numbers."""
    from delay_radar.sensitivity import INPUTS
    return [{"key": k, "label": label, "unit": unit,
             "points": [{"x": x, "pct": 88.8 - i} for i, x in enumerate(grid)]} for k, label, unit, grid in INPUTS]


def full_usual():
    return [{"hub": h, "now_pct": 88, "usual_pct": 11, "days": 14, "change": 77, "word": "higher than usual"}
            for h, _ in HUBS]


def full_week():
    return [{"hub": h, "days": 7, "runs": 336, "mean_pct": 88, "max_pct": 99, "share_high_pct": 100,
             "calmest_hour_utc": 23, "busiest_hour_utc": 23} for h, _ in HUBS]


def build_all():
    df, airlines, readings = full_day()
    df["obs_utc"] = "2026-12-12T19:53:00Z"
    data = sd.assemble(df, airlines, LIVE, PIPE, "2026-12-12 20:07", readings, load_config()["airports"],
                       full_what_if(), full_sensitivity(), full_usual(), full_week())
    return data, sr.render(data), sd.history_doc(readings, data["generated_at_utc"])


def test_full_page_with_a_day_of_history_stays_under_the_size_budget():
    _, html, _ = build_all()
    size = len(html.encode())
    assert size < PAGE_BUDGET, f"page is {size:,} bytes; budget is {PAGE_BUDGET:,}"


def test_history_file_stays_under_the_size_budget():
    _, _, doc = build_all()
    size = len(json.dumps(doc, separators=(",", ":")).encode())
    assert size < HISTORY_BUDGET, f"history.json is {size:,} bytes; budget is {HISTORY_BUDGET:,}"


def test_page_makes_no_requests_beyond_its_own_links():
    _, html, _ = build_all()
    assert "<script" not in html.lower() and "@import" not in html
    assert not re.search(r"url\(\s*['\"]?https?:", html)                  # no remote fonts or images
    assert not re.search(r"<(img|iframe|video|audio|object|embed|link\b[^>]*stylesheet)", html, re.I)
    assert not re.search(r"\son[a-z]+\s*=", html, re.I)                    # no inline event handlers


def test_every_external_link_goes_to_the_project_or_a_data_source():
    _, html, _ = build_all()
    hosts = set(re.findall(r'href="https?://([^/"]+)', html))
    assert hosts <= {"github.com"}, hosts


def test_empty_page_is_much_smaller_than_the_full_one():
    _, full, _ = build_all()
    plain = sr.render(sd.assemble(scored(), [{"name": "Delta", "hub": "ATL"}], LIVE, PIPE, "t"))
    assert len(plain) < len(full)


def test_history_loading_cost_is_bounded_by_the_window():
    """A runaway log must not grow the page: only the last day is read, and trends are capped."""
    t = hist.utc(2026, 12, 12, 0)
    many = {("ATL", "Delta", "departure"): [(t + timedelta(minutes=i), 10) for i in range(2000)]}
    assert len(sd.trend(many, "ATL", "Delta", "departure")) == sd.TREND_MAX_POINTS


def test_published_history_file_is_compact_json(tmp_path):
    from datetime import datetime, timezone
    from delay_radar import site_build as sb
    df, airlines, readings = full_day()
    sb.build(df, {"airlines": airlines}, LIVE, PIPE, tmp_path, datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc), readings)
    raw = (tmp_path / "history.json").read_text()
    assert "\n" not in raw and len(raw.encode()) < HISTORY_BUDGET


def test_page_is_small_on_the_wire_too():
    import gzip
    _, html, _ = build_all()
    assert len(gzip.compress(html.encode())) < 20_000       # GitHub Pages serves it gzipped


def test_the_new_visual_parts_account_for_the_growth_and_none_is_huge():
    from delay_radar import site_visuals as sv
    from delay_radar import us_map
    assert len(sv.radar([{"hub": "ATL", "pct": 50, "level": "High"}], {"average_pct": 50, "level": "High"})) < 6_000 and len(us_map.outline_path()) < 3_000 and len(sv.CSS) < 14_000
