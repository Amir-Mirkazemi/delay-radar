"""One build with everything switched on (history, week, usual, what-if, reaction charts, every hub), then the
checker run over the folder it wrote: the pages, the feed, the manifest and every link between them."""
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from delay_radar import site_build as sb
from delay_radar import site_verify as v
from delay_radar.config import load_config
from tests.test_page_weight import LIVE, PIPE, full_day, full_sensitivity, full_usual, full_week, full_what_if

NOW = datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc)


def rich_build(tmp_path):
    df, airlines, readings = full_day()
    df["obs_utc"] = "2026-12-12T19:53:00Z"
    cfg = {**load_config(), "airlines": airlines}
    sb.build(df, cfg, LIVE, PIPE, tmp_path, NOW, readings, full_what_if(), None, "abc1234",
             full_sensitivity(), full_usual(), week=full_week())
    return tmp_path


def test_a_fully_loaded_build_passes_the_site_checker(tmp_path):
    assert v.problems(rich_build(tmp_path)) == []


def test_every_hub_has_a_page_a_file_a_sitemap_entry_and_a_link_from_the_board(tmp_path):
    folder = rich_build(tmp_path)
    codes = ["ATL", "DFW", "IAH", "LAS", "SEA"]
    sitemap = (folder / "sitemap.xml").read_text()
    index = (folder / "index.html").read_text()
    for hub in codes:
        assert (folder / "hubs" / f"{hub}.html").is_file() and (folder / "hubs" / f"{hub}.json").is_file()
        assert f"hubs/{hub}.html</loc>" in sitemap
        assert f'<a href="hubs/{hub}.html"' in index
    assert len(list((folder / "hubs").glob("*.html"))) == 5


def test_the_pages_the_feed_and_the_manifest_agree_with_each_other(tmp_path):
    folder = rich_build(tmp_path)
    feed = ET.fromstring((folder / "feed.xml").read_text())
    assert feed.find("{http://www.w3.org/2005/Atom}entry") is not None
    manifest = json.loads((folder / "manifest.webmanifest").read_text())
    assert (folder / manifest["icons"][0]["src"]).is_file()
    assert (folder / "security.txt").read_text().startswith("Contact: ")
    page = (folder / "hubs" / "SEA.html").read_text()
    assert "Over 7 days of readings, Seattle averaged" in page and "Show every reading (48)" in page


def test_a_hub_file_and_its_page_tell_the_same_story(tmp_path):
    folder = rich_build(tmp_path)
    doc = json.loads((folder / "hubs" / "ATL.json").read_text())
    page = (folder / "hubs" / "ATL.html").read_text()
    assert f'{doc["airlines"][0]["departure"]["pct"]}%' in page and doc["week"]["mean_pct"] == 88
    assert doc["city"] in page
