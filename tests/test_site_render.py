import re

from delay_radar import site_render as sr
from tests.test_site_data import AIRLINES, LIVE, PIPE, scored
from delay_radar import site_data as sd


def page(**kw):
    d = sd.assemble(scored(), AIRLINES, LIVE, kw.get("pipe", PIPE), "2026-12-08T18:00:00Z")
    return sr.render(d)


def test_page_shows_every_hub_airline_and_percentage():
    h = page()
    for token in ("ATL", "Delta", "SEA", "Alaska", ">12%<", ">34%<", ">24%<"):
        assert token in h


def test_page_states_timestamp_and_what_the_number_means():
    h = page()
    assert "2026-12-08T18:00:00Z" in h and "not for a specific flight number" in h


def test_faa_flag_only_appears_for_the_hub_with_a_program():
    h = page()
    assert h.count("FAA program active") == 1


def test_calibration_table_and_honest_limits_are_present():
    h = page()
    assert "Model said" in h and ">10%<" in h and ">9%<" in h
    assert "modestly better than guessing" in h and "74.7%" in h


def test_sharper_model_section_uses_one_decimal_and_can_be_omitted():
    assert "94.7% correct" in page() and "84.6% correct" in page()
    assert "isn&rsquo;t live" not in page(pipe=None)


def test_values_are_html_escaped():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "<script>alert(1)</script>")
    h = sr.render(d)
    assert "<script>" not in h and "&lt;script&gt;" in h


def test_page_is_self_contained():
    h = page()
    assert "<script" not in h.lower()
    urls = re.findall(r'(?:src|href)="(https?://[^"]+)"', h)
    assert urls == [sr.REPO]               # only the link back to the repo, nothing loaded
    assert "@import" not in h
    assert re.findall(r'<link[^>]*href="([^"]+)"', h) == [sr.FAVICON]   # only the inline icon


def test_page_has_a_favicon_and_link_preview_tags():
    h = page()
    assert 'rel="icon" href="data:image/svg+xml' in h
    for tag in ('property="og:title"', 'property="og:description"', 'property="og:url"',
                'name="twitter:card"'):
        assert tag in h
    assert sr.SITE in h


def test_bar_width_never_exceeds_100():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    d["board"][0]["departure"]["pct"] = 140
    assert "width:100%" in sr.render(d)


def test_page_names_hubs_with_no_current_weather_and_escapes_them():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    d["missing"] = ["Alaska (SEA)", "<b>x</b>"]
    h = sr.render(d)
    assert "No current weather report for: Alaska (SEA), &lt;b&gt;x&lt;/b&gt;" in h
    assert "No current weather report" not in page()


def test_callout_names_the_riskiest_flight_group():
    h = page()
    assert 'class="callout High"' in h and "Alaska at SEA, departures" in h and "<b>34%</b>" in h


def test_callout_says_calm_when_everything_is_low():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    d["highest"] = {"hub": "ATL", "airline": "Delta", "direction": "arrival", "pct": 9, "level": "Low"}
    h = sr.render(d)
    assert "Calm everywhere" in h and "Highest risk right now" not in h


def test_page_renders_without_a_callout_if_data_has_none():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    d["highest"] = None
    assert 'class="callout' not in sr.render(d)


def test_legend_explains_the_three_bands_from_the_data():
    h = page()
    assert "Low: under 15%" in h and "Moderate: 15% to 29%" in h and "High: 30% or more" in h


def test_legend_is_left_out_without_bands():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    del d["bands"]
    assert "legend" not in sr.render(d).split("</style>")[1]


def test_animation_is_css_only_and_switched_off_for_reduced_motion():
    h = page()
    assert "@keyframes rise" in h and "@keyframes fill" in h
    assert "prefers-reduced-motion:reduce" in h and "animation:none" in h
    assert "<script" not in h.lower()


def test_open_tab_reloads_itself_without_a_script():
    h = page()
    assert f'<meta http-equiv="refresh" content="{sr.REFRESH_SECONDS}">' in h
    assert sr.REFRESH_SECONDS == 900


def test_page_follows_the_visitors_light_or_dark_setting():
    h = page()
    assert "@media (prefers-color-scheme:light)" in h
    assert '<meta name="color-scheme" content="dark light">' in h
    assert "#8ab4ff" not in h.split("</style>")[0].replace("--link:#8ab4ff", "")   # no stray hardcoded link color


def test_404_page_matches_the_site_and_links_home():
    h = sr.render_404()
    assert "Page not found" in h and f'href="{sr.SITE}"' in h
    assert 'name="robots" content="noindex"' in h and "<script" not in h.lower()
    assert "prefers-color-scheme:light" in h        # same stylesheet as the board


def test_robots_txt_allows_everything():
    lines = sr.ROBOTS.splitlines()
    assert lines[:2] == ["User-agent: *", "Allow: /"]
    assert not any(line.startswith("Disallow") for line in lines)


def test_sitemap_is_valid_xml_with_the_site_address_and_date():
    import re
    from xml.etree import ElementTree as ET
    xml = sr.render_sitemap("2026-12-11")
    root = ET.fromstring(xml)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    assert root.find("s:url/s:loc", ns).text == sr.SITE
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", root.find("s:url/s:lastmod", ns).text)


def test_robots_points_at_the_sitemap():
    assert f"Sitemap: {sr.SITE}sitemap.xml" in sr.ROBOTS
    assert sr.ROBOTS.startswith("User-agent: *")
