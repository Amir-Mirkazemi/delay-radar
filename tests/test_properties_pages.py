"""Invariants for the hub pages, the outlook sentence and the feed, on the same seeded random boards as
test_properties: any mix of missing hubs, edge readings and partial history."""
import re
import xml.etree.ElementTree as ET

import pytest

from delay_radar import site_data as sd
from delay_radar import site_hub as sh
from delay_radar import site_render as sr
from delay_radar import site_verify as v
from tests.test_html_valid import problems
from tests.test_properties import AIRPORTS, LIVE, NOW, PIPE, SEEDS, case  # noqa: F401  (case needs the seed fixture below)


@pytest.fixture(params=SEEDS, ids=lambda s: f"seed{s}")
def built(request):
    scored, airlines, readings = case(request.param)
    data = sd.assemble(scored, airlines, LIVE, PIPE, "2026-12-12 20:07", readings, AIRPORTS)
    docs = sd.hub_docs(data, sd.history_doc(readings, data["generated_at_utc"]))
    return data, docs


def test_there_is_one_hub_page_per_scored_hub_and_each_is_well_formed(built):
    data, docs = built
    assert sorted(docs) == sorted(f'hubs/{h["hub"]}.json' for h in data["hubs"])
    for name, doc in docs.items():
        html = sh.render(data, doc)
        assert problems(html) == [], name
        assert v.check_page(html, None, name) == [], name


def test_a_hub_page_never_names_another_hubs_airline(built):
    data, docs = built
    for doc in docs.values():
        html = sh.render(data, doc)
        mine = {r["airline"] for r in doc["airlines"]}
        for r in data["board"]:
            if r["airline"] not in mine:
                assert r["airline"] not in html, (doc["hub"], r["airline"])


def test_the_hub_sentence_quotes_the_highest_reading_on_the_board_row(built):
    data, docs = built
    for doc in docs.values():
        top = max(r[d]["pct"] for r in doc["airlines"] for d in ("departure", "arrival"))
        assert f"is {top}%" in sh.sentence(doc) or f"reading is {top}%" in sh.sentence(doc)
        assert doc["level"].lower() in sh.sentence(doc)


def test_the_outlook_names_exactly_the_hubs_in_the_worst_band(built):
    data, _ = built
    text, hubs = data["outlook"], data["hubs"]
    if not hubs:
        assert text is None
        return
    worst = next((b for b in ("High", "Moderate") if any(h["level"] == b for h in hubs)), "Low")
    named = {h["city"] for h in hubs if h["level"] == worst}
    if worst == "Low":
        assert text.startswith("A calm hour")
    elif len(named) == len(hubs) and len(hubs) > 1:
        assert text == f"All {len(hubs)} hubs are in the {worst.lower()} band right now."
    else:
        assert all(city in text for city in named) and f"in the {worst.lower()} band" in text
        assert not any(h["city"] in text for h in hubs if h["level"] != worst)


def test_the_feed_always_parses_and_its_entry_id_depends_only_on_the_bands(built):
    data, _ = built
    feed = ET.fromstring(sr.render_feed(data))
    entry_id = feed.find("{http://www.w3.org/2005/Atom}entry/{http://www.w3.org/2005/Atom}id").text
    later = ET.fromstring(sr.render_feed({**data, "generated_at_utc": "2026-12-12 20:37"}))
    assert later.find("{http://www.w3.org/2005/Atom}entry/{http://www.w3.org/2005/Atom}id").text == entry_id
    assert re.fullmatch(r"tag:amir-mirkazemi\.github\.io,2026-12-12:[0-9a-f]{8}", entry_id)
