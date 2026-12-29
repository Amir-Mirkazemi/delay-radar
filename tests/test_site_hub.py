"""The per-hub pages: what they show, that they stay inside their own hub, and that they are safe markup."""
import random
import re
from datetime import timedelta

import pandas as pd

from delay_radar import site_data as sd
from delay_radar import site_hub as sh
from delay_radar import site_render as sr
from tests.test_golden_page import AIRPORTS, HUBS, LIVE, NOW, PIPE, WEATHER
from tests.test_html_valid import problems


def build_data(city_for=None):
    rnd = random.Random(7)
    rows, readings = [], {}
    for i, (hub, name) in enumerate(HUBS):
        for d in ("departure", "arrival"):
            series = [(NOW - timedelta(minutes=30 * (47 - k)), 8 + 5 * i + rnd.randrange(0, 9)) for k in range(48)]
            readings[(hub, name, d)] = series
            rows.append({"hub": hub, "airline": name, "direction": d, "local_hour": 14,
                         "risk": series[-1][1] / 100, "faa_program": hub == "SEA", **WEATHER[hub]})
    airports = {k: dict(v) for k, v in AIRPORTS.items()}
    if city_for:
        airports[city_for[0]]["city"] = city_for[1]
    airlines = [{"name": n, "hub": h} for h, n in HUBS]
    scen = [{"hub": h, "now_pct": 12, "now_level": "Low",
             "cases": [{"key": "clear", "label": "Clear and calm", "pct": 9, "level": "Low", "change": -3}]}
            for h, _ in HUBS]
    usual = [{"hub": "ATL", "now_pct": 20, "usual_pct": 12, "days": 5, "change": 8, "word": "higher than usual"}]
    data = sd.assemble(pd.DataFrame(rows), airlines, LIVE, PIPE, "2026-12-12 20:07", readings, airports,
                       scen, None, usual)
    docs = sd.hub_docs(data, sd.history_doc(readings, data["generated_at_utc"]))
    return data, docs


def page(hub="ATL", **kw):
    data, docs = build_data(**kw)
    return sh.render(data, docs[f"hubs/{hub}.json"], "abc1234")


def test_a_hub_page_is_well_formed_and_has_one_h1():
    html = page()
    assert problems(html) == []
    assert html.count("<h1>") == 1 and "<h1>Atlanta (ATL)</h1>" in html


def test_the_page_stays_inside_its_own_hub():
    html = page("ATL")
    assert "Delta" in html and "Atlanta" in html
    for other in ("American", "United", "Southwest", "Alaska"):        # other hubs' airlines and readings stay off the page
        assert other not in html
    assert html.count("<h1>") == 1 and "Seattle (SEA)</a><small>" in html      # only a link and a band say another hub exists
    # the nav still lists every hub so a reader can move across
    for hub in ("ATL", "DFW", "IAH", "LAS", "SEA"):
        assert f'href="{hub}.html"' in html
    assert html.count('aria-current="page"') == 1


def test_the_hub_sentence_names_the_highest_reading_and_band():
    data, docs = build_data()
    doc = docs["hubs/SEA.json"]
    text = sh.sentence(doc)
    assert text.startswith("Seattle is in the ") and "the highest reading is" in text and "(Alaska," in text
    bare = {k: v for k, v in doc.items() if k != "summary"}                 # a file that predates the summary key
    assert sh.sentence({**bare, "airlines": []}) == "Seattle has no current reading."
    assert sh.sentence(bare) == text == doc["summary"]
    assert sh.sentence({**doc, "summary": "Written by the build."}) == "Written by the build."


def test_the_description_stays_short_enough_for_a_link_preview():
    data, docs = build_data()
    assert all(len(sh.description(d)) <= 200 for d in docs.values())


def test_the_page_shows_the_usual_chip_the_what_if_row_and_the_strip():
    html = page("ATL")
    assert "higher than usual" in html
    assert "Clear and calm" in html
    assert 'id="day"' in html and 'class="strip"' in html


def test_every_reading_in_the_last_day_is_in_the_table_newest_first():
    html = page("ATL")
    assert "Show every reading (48)" in html
    assert re.findall(r"<tr><td>(\d\d:\d\d)</td>", html)[:3] == ["20:07", "19:37", "19:07"]
    assert "Delta, times in UTC" in html


def test_a_hub_with_no_history_has_no_table_and_no_strip():
    data, docs = build_data()
    doc = {**docs["hubs/ATL.json"], "series": []}
    data = {**data, "day_strip": []}
    html = sh.render(data, doc)
    assert "Show every reading" not in html and 'id="day"' not in html
    assert problems(html) == []


def test_text_from_the_data_is_escaped():
    html = page("ATL", city_for=("ATL", "<script>x</script> & Co"))
    assert "<script>x" not in html and "&lt;script&gt;x&lt;/script&gt; &amp; Co" in html
    assert problems(html) == []


def test_the_page_has_no_scripts_and_only_loads_local_files():
    html = page()
    assert "<script" not in html.lower()
    assert re.findall(r'(?:src|href)="(https?://[^"]+)"', html).count(sr.REPO) >= 1
    outside = [u for u in re.findall(r'(?:src|href)="(https?://[^"]+)"', html) if not u.startswith(sr.SITE) and u != sr.REPO
               and not u.startswith(sr.REPO + "/commit/")]
    assert outside == []


def test_links_go_up_one_folder_to_the_board_and_the_files_beside_it():
    html = page()
    assert 'href="../index.html"' in html and 'href="ATL.json"' in html and 'href="../history.json"' in html
    assert 'rel="canonical" href="https://amir-mirkazemi.github.io/delay-radar/hubs/ATL.html"' in html


def test_the_page_stays_small():
    assert len(page().encode()) < 60_000


WEEK = {"days": 6, "runs": 288, "mean_pct": 11, "max_pct": 40, "share_high_pct": 4,
        "calmest_hour_utc": 3, "busiest_hour_utc": 18}


def test_the_hub_page_says_how_the_week_went_when_there_is_data():
    data, docs = build_data()
    html = sh.render(data, {**docs["hubs/ATL.json"], "week": WEEK})
    assert "Over 6 days of readings, Atlanta averaged <b>11%</b>, peaked at <b>40%</b>" in html
    assert "spent <b>4%</b> of runs in the high band" in html
    assert "calmest around 03:00 UTC (10 p.m. EST) and busiest around 18:00 UTC (1 p.m. EST)" in html
    assert problems(html) == []


def test_the_hub_page_has_no_week_section_without_data_and_says_day_for_one():
    data, docs = build_data()
    assert 'id="week"' not in sh.render(data, {**docs["hubs/ATL.json"], "week": None})
    assert "Over 1 day of" in sh.render(data, {**docs["hubs/ATL.json"], "week": {**WEEK, "days": 1}})


def test_the_other_hubs_are_listed_with_their_band_in_words_and_link_to_their_pages():
    html = page("ATL")
    assert 'id="others"' in html
    assert html.count('<li class="Low"><a href=') + html.count('<li class="Moderate"><a href=') + html.count('<li class="High"><a href=') == 4
    assert '<a href="SEA.html">Seattle (SEA)</a><small>' in html and "Atlanta (ATL)</a><small>" not in html
    assert re.search(r"<small>\d+%, (Low|Moderate|High)</small>", html)


def test_a_lone_hub_has_no_other_hubs_section():
    data, docs = build_data()
    one = {**data, "hubs": [h for h in data["hubs"] if h["hub"] == "ATL"]}
    html = sh.render(one, docs["hubs/ATL.json"])
    assert 'id="others"' not in html and problems(html) == []


def test_the_hub_page_offers_its_csv_in_the_head_and_the_footer():
    html = page("SEA")
    assert '<link rel="alternate" type="text/csv"' in html and 'href="SEA.csv"' in html and ">SEA.csv</a>" in html
    assert "ATL.csv" not in html


def test_the_week_sentence_gives_each_hour_in_utc_and_on_the_hubs_own_clock():
    data, docs = build_data()
    doc = {**docs["hubs/SEA.json"], "week": {"days": 3, "runs": 72, "mean_pct": 20, "max_pct": 30,
                                            "share_high_pct": 5, "calmest_hour_utc": 4, "busiest_hour_utc": 20}}
    note = sh.week_note(doc)
    assert "04:00 UTC (8 p.m. PST)" in note and "20:00 UTC (noon PST)" in note       # December: PST, UTC-8


def test_an_unknown_hub_or_a_bad_date_falls_back_to_utc_only():
    data, docs = build_data()
    doc = docs["hubs/SEA.json"]
    assert sh.hour_words(4, {**doc, "hub": "ZZZ"}) == "04:00 UTC"
    assert sh.hour_words(4, {**doc, "generated_at_utc": "not a date"}) == "04:00 UTC"


def test_the_streak_sentence_says_the_band_how_long_and_since_when():
    doc = {"city": "Seattle", "streak": {"level": "High", "pct": 34, "since_utc": "2026-12-29 13:10", "hours": 5.5}}
    assert sh.streak_note(doc) == ('<p class="note">Seattle has been in the High band for 5.5 hours, '
                                   'since 13:10 UTC.</p>')
    one = {**doc, "streak": {**doc["streak"], "hours": 1.0}}
    assert "for 1 hour," in sh.streak_note(one)


def test_no_streak_or_a_streak_of_one_run_leaves_the_sentence_out_and_the_page_shows_it():
    assert sh.streak_note({"city": "X", "streak": None}) == "" and sh.streak_note({"city": "X"}) == ""
    assert sh.streak_note({"city": "X", "streak": {"level": "Low", "pct": 5, "since_utc": "2026-12-29 13:10",
                                                    "hours": 0.0}}) == ""
    data, docs = build_data()
    doc = {**docs["hubs/SEA.json"], "streak": {"level": "High", "pct": 34, "since_utc": "2026-12-12 17:30",
                                                "hours": 2.0}}
    assert "Seattle has been in the High band for 2 hours, since 17:30 UTC." in sh.render(data, doc)
