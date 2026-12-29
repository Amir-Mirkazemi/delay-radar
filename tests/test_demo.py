import json
from datetime import datetime, timezone

import pytest

from delay_radar import demo, site_verify
from delay_radar import live_model as lm
from delay_radar.config import hubs, load_config

pytestmark = pytest.mark.skipif(not (lm.MODELS / "live.joblib").exists(), reason="the saved model is not in this layout")
NOW = datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    demo.build(out, NOW)
    return out


def test_the_sample_site_says_it_is_a_sample_in_the_page_and_in_a_file(site):
    html = (site / "index.html").read_text()
    assert 'class="demo" role="note"' in html and "Sample data" in html and "not the live page" in html
    assert html.index('class="demo"') < html.index('class="skip"')
    assert "Do not publish it" in (site / "DEMO.txt").read_text()


def test_the_sample_site_passes_the_same_checks_as_the_real_one(site):
    assert site_verify.problems(site) == []


def test_it_has_a_chart_chips_curves_and_a_file_per_hub(site):
    html = (site / "index.html").read_text()
    assert 'class="radar' in html and 'class="reacts"' in html and "What would change the number?" in html
    assert sorted(p.name for p in (site / "hubs").glob("*.json")) == [f"{h}.json" for h in hubs(load_config())]
    assert json.loads((site / "quality.json").read_text())["log"]["runs"] == 72


def test_the_invented_weather_is_one_report_per_hub_in_different_moods():
    reports = demo.fake_reports(["ATL", "DFW", "IAH"], NOW)
    assert [r["icaoId"] for r in reports] == ["KATL", "KDFW", "KIAH"]
    assert len({r["wspd"] for r in reports}) == 3 and reports[2]["rawOb"].endswith("BKN012")


def test_it_never_touches_the_real_output_folder(site):
    from delay_radar import site_build
    assert demo.OUT != site_build.OUT and demo.OUT.parts[-2:] == ("site", "demo")


def test_every_page_with_invented_numbers_wears_the_sample_banner(site):
    pages = [site / "index.html", site / "404.html", *sorted((site / "hubs").glob("*.html"))]
    assert len(pages) == 2 + len(hubs(load_config()))
    for page in pages:
        html = page.read_text()
        assert html.count('class="demo" role="note"') == 1, page.name
        assert html.index('class="demo"') < html.index("<main>"), page.name


def test_the_sample_site_has_a_hub_page_for_each_hub_and_the_week_once_the_log_is_two_days_long(site):
    codes = hubs(load_config())
    assert sorted(p.stem for p in (site / "hubs").glob("*.html")) == sorted(codes)
    assert "Sample data" in (site / "hubs" / f"{codes[0]}.html").read_text()
    assert len(json.loads((site / "data.json").read_text())["week"]) in (0, len(codes))


def test_the_sample_site_has_each_hub_csv_with_readings_and_a_valid_json_feed(site):
    for hub in hubs(load_config()):
        rows = (site / "hubs" / f"{hub}.csv").read_text().splitlines()
        assert rows[0] == "hub,airline,direction,time_utc,risk_pct" and len(rows) > 1
        assert all(r.startswith(f"{hub},") for r in rows[1:])
    feed = json.loads((site / "feed.json").read_text())
    assert feed["version"].startswith("https://jsonfeed.org/version/") and len(feed["items"]) == 1


def test_the_terminal_hub_view_reads_a_sample_site_folder(site, capsys):
    from delay_radar import hub_text
    first = sorted(hubs(load_config()))[0]
    assert hub_text.main([first, str(site)]) == 0
    out = capsys.readouterr().out
    assert f"({first})" in out and "If the weather were different" in out
    assert hub_text.main([], get=lambda s, n: json.loads((site / n).read_text())) == 0
