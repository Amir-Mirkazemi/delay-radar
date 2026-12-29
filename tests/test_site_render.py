import re
import xml.etree.ElementTree as ET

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
    # the inline icon, plus three alternates that are files on this same site
    assert re.findall(r'<link[^>]*href="([^"]+)"', h) == [sr.FAVICON, "manifest.webmanifest", "feed.xml", "feed.json",
                                                           "data.json"]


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


def _points(svg: str) -> list[tuple[float, float]]:
    raw = re.search(r'<polyline points="([^"]+)"/>', svg).group(1)
    return [tuple(map(float, p.split(","))) for p in raw.split()]


def test_sparkline_needs_two_readings():
    assert sr.sparkline([], "Low") == "" and sr.sparkline([12], "Low") == ""


def test_sparkline_has_one_point_per_reading_inside_the_box_oldest_first():
    pts = _points(sr.sparkline([10, 20, 15, 30], "Moderate"))
    assert len(pts) == 4
    xs = [x for x, _ in pts]
    assert xs == sorted(xs) and 0 <= xs[0] and xs[-1] <= sr.SPARK_W
    assert all(0 <= y <= sr.SPARK_H for _, y in pts)


def test_higher_risk_is_drawn_higher_up():
    (_, y_low), (_, y_high) = _points(sr.sparkline([5, 25], "Low"))
    assert y_high < y_low        # SVG y grows downward, so a higher reading has a smaller y


def test_a_calm_day_is_not_stretched_to_look_dramatic():
    calm = _points(sr.sparkline([4, 6], "Low"))
    assert all(y > sr.SPARK_H * 0.7 for _, y in calm)     # stays near the bottom of the 0-30% scale


def test_a_very_high_reading_rescales_so_it_still_fits():
    pts = _points(sr.sparkline([10, 80], "High"))
    assert min(y for _, y in pts) >= 0


def test_a_flat_series_draws_a_flat_line():
    ys = {y for _, y in _points(sr.sparkline([12, 12, 12], "Low"))}
    assert len(ys) == 1


def test_sparkline_says_in_words_what_it_shows():
    svg = sr.sparkline([10, 25, 15], "Moderate")
    assert 'aria-label="Last 24 hours: from 10% to 15%, lowest 10%, highest 25%"' in svg
    assert "<title>Last 24 hours:" in svg and 'class="spark Moderate"' in svg


def test_page_draws_a_sparkline_only_for_rows_with_history():
    from tests.test_site_data import history_for
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", history_for())
    h = sr.render(d)
    assert h.count('<svg class="spark') == 2        # ATL departures (3 points) + the network summary line
    assert h.count('<svg class="spark', h.index('id="board"')) == 1       # inside the board: departures only
    assert '<svg class="spark' not in page()


def test_sparkline_marks_the_latest_reading_with_a_dot_at_the_end_of_the_line():
    svg = sr.sparkline([10, 20, 15], "Low")
    line = _points(svg)
    dot = re.search(r'class="dot" points="([\d.]+),([\d.]+) ([\d.]+),([\d.]+)"', svg)
    assert (float(dot.group(1)), float(dot.group(2))) == line[-1]
    assert (dot.group(1), dot.group(2)) == (dot.group(3), dot.group(4))     # zero length: drawn as a round dot


def test_change_note_says_up_down_or_flat_in_words_with_a_hidden_arrow():
    up = sr.change_note(4)
    assert "Up 4 points in 3 hours" in up and 'aria-hidden="true"' in up and "chg up" in up
    assert "Down 1 point in 3 hours" in sr.change_note(-1) and "chg down" in sr.change_note(-1)
    assert "No change in 3 hours" in sr.change_note(0)


def test_change_note_is_empty_when_unknown():
    assert sr.change_note(None) == ""


def test_board_cells_show_the_change_next_to_the_number():
    from tests.test_site_data import AIRLINES, scored
    from delay_radar import site_data as sd
    rows = sd.board(scored(), AIRLINES)
    rows[0]["change_3h"] = {"departure": 6, "arrival": -2}
    html = sr._board(rows)
    assert "Up 6 points in 3 hours" in html and "Down 2 points in 3 hours" in html


def _strip(hub="ATL", values=(10, 20, 35)):
    hours = [{"start_utc": f"2026-12-12T{h:02d}:00Z", "pct": None, "level": None} for h in range(24)]
    for i, v in enumerate(values):
        hours[-len(values) + i] = {**hours[-len(values) + i], "pct": v,
                                   "level": "Low" if v < 15 else "Moderate" if v < 30 else "High"}
    return {"hub": hub, "airline": "Delta", "hours": hours}


def test_day_strips_draw_24_cells_per_hub_colored_by_level():
    html = sr.day_strips([_strip()])
    assert html.count("<i ") == 24
    assert html.count('class="Low"') == 1 and html.count('class="Moderate"') == 1 and html.count('class="High"') == 1
    assert html.count('class="none"') == 21


def test_day_strips_have_a_text_summary_for_screen_readers_and_hover_text_per_hour():
    html = sr.day_strips([_strip()])
    assert 'role="img"' in html and "Delta at ATL: highest reading in the last 24 hours 35%" in html
    assert "21:00 UTC: 10%" in html and "00:00 UTC: no reading" in html


def test_day_strips_are_left_out_without_history():
    assert sr.day_strips(None) == "" and sr.day_strips([]) == ""
    assert "The last 24 hours" not in page()


def test_the_page_shows_the_day_strip_section_when_there_is_history():
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")
    data["day_strip"] = [_strip()]
    html = sr.render(data)
    assert "<h2 id=\"day\">The last 24 hours</h2>" in html and html.index("The last 24 hours") < html.index("Can you trust")


RELI = [{"predicted": 10, "observed": 12, "n": 37000}, {"predicted": 20, "observed": 19, "n": 20000},
        {"predicted": 40, "observed": 46, "n": 2000}]


def _dots(svg):
    return [(float(a), float(b), float(c)) for a, b, c in
            re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"', svg)]


def test_reliability_chart_draws_one_dot_per_bucket_inside_the_plot_area():
    svg = sr.reliability_chart(RELI)
    dots = _dots(svg)
    assert len(dots) == 3
    for cx, cy, _ in dots:
        assert sr.RELI_PAD <= cx <= sr.RELI_SIZE - sr.RELI_PAD and sr.RELI_PAD <= cy <= sr.RELI_SIZE - sr.RELI_PAD


def test_reliability_dots_sit_on_the_diagonal_when_the_model_is_perfect():
    perfect = [{"predicted": v, "observed": v, "n": 100} for v in (10, 20, 30)]
    for cx, cy, _ in _dots(sr.reliability_chart(perfect)):
        assert abs((cx - sr.RELI_PAD) - (sr.RELI_SIZE - sr.RELI_PAD - cy)) < 0.2       # x distance == y height


def test_reliability_dot_area_grows_with_the_number_of_flights():
    radii = [r for _, _, r in _dots(sr.reliability_chart(RELI))]
    assert radii[0] > radii[1] > radii[2]


def test_reliability_chart_describes_itself_in_words_and_each_dot_has_a_tooltip():
    svg = sr.reliability_chart(RELI)
    assert 'role="img"' in svg and "largest gap is 6 points, at a predicted 40%" in svg
    assert "Model said 10%, actually late 12% (37,000 flights)" in svg


def test_reliability_chart_is_empty_without_data_and_survives_a_zero_count():
    assert sr.reliability_chart([]) == ""
    assert _dots(sr.reliability_chart([{"predicted": 5, "observed": 5, "n": 0}]))


def test_page_keeps_the_calibration_table_inside_a_details_block_after_the_chart():
    h = page()
    assert h.index('<svg class="reli"') < h.index("<details") < h.index("<table")
    assert "Show the numbers" in h and "Flights checked" in h


ARR = {"accuracy": 94.7, "always_on_time": 77.4, "simple_rule": 90.9}
DEP_NO_RULE = {"accuracy": 84.6, "always_on_time": 67.9, "simple_rule": None}


def _widths(html):
    return [float(w) for w in re.findall(r'<i style="width:([\d.]+)%"', html)]


def test_accuracy_bars_use_one_scale_so_widths_equal_the_percentages():
    html = sr.accuracy_bars("Arrivals", ARR)
    assert _widths(html) == [77.4, 90.9, 94.7]
    assert "94.7%" in html and "77.4%" in html and "90.9%" in html


def test_accuracy_bars_skip_the_simple_rule_when_there_is_none():
    html = sr.accuracy_bars("Departures", DEP_NO_RULE)
    assert _widths(html) == [67.9, 84.6] and "Simple rule" not in html


def test_accuracy_bars_hide_the_drawn_bar_from_screen_readers_but_keep_the_number_as_text():
    html = sr.accuracy_bars("Arrivals", ARR)
    assert html.count('aria-hidden="true"') == 3
    assert "<b>94.7%</b>" in html and html.count("<li ") == 3


def test_accuracy_bars_clamp_out_of_range_values_and_escape_the_title():
    html = sr.accuracy_bars("<b>x</b>", {"accuracy": 130, "always_on_time": -5, "simple_rule": None})
    assert _widths(html) == [0.0, 100.0] and "&lt;b&gt;" in html


def test_the_model_bar_is_the_one_marked_as_the_model():
    html = sr.accuracy_bars("Arrivals", ARR)
    assert html.count('class="model"') == 1 and html.index("The model") > html.index("Simple rule")


def test_page_draws_bars_for_both_directions_only_when_the_sharper_model_is_present():
    assert page().count('<figure class="acc">') == 2
    assert '<figure class="acc">' not in page(pipe=None)


NET = {"average_pct": 21, "level": "Moderate", "counts": {"Low": 2, "Moderate": 1, "High": 1}, "readings": 4,
       "calmest": {"hub": "ATL", "airline": "Delta", "direction": "departure", "pct": 12, "level": "Low"},
       "trend": [15, 18, 20, 22, 21]}


def test_network_summary_shows_the_average_the_band_counts_and_the_calmest_reading():
    html = sr.network_summary(NET)
    assert "<b>21%</b>" in html and "average across 4 readings (Moderate)" in html
    assert '<li class="Low"><b>2</b> low</li>' in html and '<li class="High"><b>1</b> high</li>' in html
    assert "Calmest: Delta at ATL, departures, 12%." in html


def test_network_summary_draws_the_trend_in_the_average_s_color_and_skips_it_without_history():
    assert 'class="spark Moderate"' in sr.network_summary(NET)
    assert "spark" not in sr.network_summary({**NET, "trend": []})


def test_network_summary_is_left_out_without_a_network():
    assert sr.network_summary(None) == "" and sr.network_summary({}) == ""


def test_network_summary_escapes_names():
    n = {**NET, "calmest": {**NET["calmest"], "airline": "<script>x</script>"}}
    assert "<script>" not in sr.network_summary(n)


def test_the_page_puts_the_summary_between_the_callout_and_the_board():
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")
    html = sr.render(data)
    assert html.index('class="callout') < html.index('class="summary"') < html.index('id="board"')


WX = {"category": "IFR", "category_words": "Instrument conditions", "summary": "Wind 12 kt, visibility 2 mi",
      "watch": ["Thunderstorms in the area", "Low visibility (2 mi)"]}


def test_weather_note_shows_the_category_with_a_colored_dot_and_the_summary_in_text():
    html = sr.weather_note(WX)
    assert '<span class="cat High">IFR</span>' in html and "Wind 12 kt, visibility 2 mi" in html


def test_weather_note_lists_what_to_watch_only_when_there_is_something():
    assert "Watch: Thunderstorms in the area; Low visibility (2 mi)" in sr.weather_note(WX)
    assert "watch" not in sr.weather_note({**WX, "watch": []})


def test_weather_note_maps_each_category_to_a_band_and_is_empty_without_data():
    assert 'cat Low">VFR' in sr.weather_note({**WX, "category": "VFR", "watch": []})
    assert 'cat Moderate">MVFR' in sr.weather_note({**WX, "category": "MVFR", "watch": []})
    assert 'cat High">LIFR' in sr.weather_note({**WX, "category": "LIFR", "watch": []})
    assert sr.weather_note(None) == "" and sr.weather_note({}) == "" and sr.weather_note({"category": None}) == ""


def test_weather_note_escapes_text():
    assert "<i>" not in sr.weather_note({**WX, "summary": "<i>x</i>", "watch": ["<b>y</b>"]})


def test_board_rows_show_the_weather_for_their_hub_only():
    rows = sd.board(scored(), AIRLINES)
    html = sr._board(rows, {"SEA": WX})
    assert html.count('class="wx"') == 1 and html.index("Wind 12 kt") > html.index("Alaska")
    assert sr._board(rows).count('class="wx"') == 0


def test_description_quotes_todays_numbers_when_there_are_some():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    text = sr.description(d)
    assert text == ("Right now: average delay risk 21% (Moderate) across five airline hubs. "
                    "Highest: Alaska at SEA, departures, 34%.")
    assert len(text) <= 200


def test_description_falls_back_to_the_standing_text_without_data():
    d = sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "t")
    assert sr.description(d) == sr.DESCRIPTION


def test_description_never_runs_long():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    d["highest"] = {**d["highest"], "airline": "A very long airline name " * 8}
    assert sr.description(d) == sr.DESCRIPTION


def test_page_uses_the_live_description_in_both_meta_tags_and_escapes_it():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    html = sr.render(d)
    assert html.count(sr.description(d)) == 2
    d["highest"] = {**d["highest"], "airline": 'Air "<b>"'}
    assert "<b>" not in sr.render(d).split("</head>")[0]


WHAT_IF = [{"hub": "ATL", "now_pct": 12, "now_level": "Low",
            "cases": [{"key": "clear", "label": "Clear and calm", "pct": 9, "level": "Low", "change": -3},
                      {"key": "storm", "label": "Thunderstorm", "pct": 41, "level": "High", "change": 29},
                      {"key": "fog", "label": "Dense fog", "pct": 12, "level": "Low", "change": 0}]},
           {"hub": "SEA", "now_pct": 34, "now_level": "High", "cases": []}]


def test_what_if_table_names_the_cases_the_bands_and_the_change_in_words():
    h = sr.what_if(WHAT_IF[:1])
    for token in ("What would change the number?", "Clear and calm", "Thunderstorm", ">41%<",
                  "High, +29", "Low, &minus;3", "Low, same", "Low, right now", 'scope="row">ATL'):
        assert token in h
    assert "not forecasts" in h


def test_what_if_is_left_out_when_there_is_nothing_to_show():
    assert sr.what_if([]) == "" and sr.what_if(None) == ""
    assert "What would change" not in page()


def test_what_if_appears_on_the_page_and_values_are_escaped():
    d = sd.assemble(scored(), AIRLINES_FOR_PAGE, LIVE, PIPE, "t", None, None,
                    [{**WHAT_IF[0], "hub": "<b>"}])
    h = sr.render(d)
    assert "What would change the number?" in h and "<b>" not in h.split("What would change")[1][:400]


AIRLINES_FOR_PAGE = [{"name": "Delta", "hub": "ATL"}, {"name": "Alaska", "hub": "SEA"}]


def test_weather_note_says_when_the_report_was_made_and_stays_quiet_without_it():
    base = {"category": "VFR", "summary": "Wind 8 kt", "watch": []}
    assert "Report from 19:53 UTC." in sr.weather_note({**base, "observed_utc": "2026-12-16T19:53:00Z"})
    for none in (None, "", "soon"):
        assert "Report from" not in sr.weather_note({**base, "observed_utc": none})
    assert "Report from" not in sr.weather_note(base)


def test_footer_links_the_build_commit_only_when_it_is_a_real_hex_id():
    assert sr.build_note(None) == "" and sr.build_note("") == ""
    assert sr.build_note('"><script>') == "" and sr.build_note("ABC1234") == ""
    note = sr.build_note("0983a09")
    assert note.startswith(" Build <a href=") and "/commit/0983a09" in note and ">0983a09</a>" in note


def test_gap_words_only_speak_when_the_gap_is_a_real_number():
    assert sr.gap_words(0.5) == ", within 0.5 points on average" and sr.gap_words(1) == ", within 1 point on average"
    for odd in (None, "x", True, float("nan"), -1):
        assert sr.gap_words(odd) == ""


def test_day_peak_names_the_busiest_hour_and_stays_quiet_with_no_readings():
    hours = [{"start_utc": "2026-12-16T10:00Z", "pct": 12, "level": "Low"},
             {"start_utc": "2026-12-16T11:00Z", "pct": None, "level": None},
             {"start_utc": "2026-12-16T12:00Z", "pct": 34, "level": "High"},
             {"start_utc": "2026-12-16T13:00Z", "pct": 34, "level": "High"}]
    assert sr.day_peak(hours) == "peak 34% at 13:00"
    assert sr.day_peak([{"start_utc": "2026-12-16T10:00Z", "pct": None, "level": None}]) == ""
    assert sr.day_peak([]) == ""


def test_each_day_strip_shows_its_peak_in_words():
    strip = {"hub": "ATL", "airline": "Delta", "hours": [
        {"start_utc": "2026-12-16T10:00Z", "pct": 12, "level": "Low"},
        {"start_utc": "2026-12-16T11:00Z", "pct": 27, "level": "Moderate"}]}
    html = sr.day_strips([strip])
    assert '<span class="peak">peak 27% at 11:00</span>' in html


def test_nav_links_only_to_sections_that_exist_and_every_target_id_is_on_the_page():
    from tests.test_site_data import AIRLINES, AIRPORTS, LIVE, PIPE, scored
    from delay_radar import site_data as sd
    html = sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, AIRPORTS))
    targets = re.findall(r'<a href="#([\w-]+)">', html.split('<nav class="nav"')[1].split("</nav>")[0])
    assert "board" in targets and "trust" in targets
    for t in targets:
        assert html.count(f'id="{t}"') == 1, t
    empty = sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "t")
    bare = sr.nav(empty)
    assert 'href="#day"' not in bare and 'href="#what-if"' not in bare and 'href="#trust"' in bare


def test_the_nav_is_sticky_hidden_in_print_and_smooth_scroll_respects_reduced_motion():
    assert ".nav{position:sticky;top:0" in sr.CSS and ".skip{display:none}\n.nav{display:none}" in sr.CSS
    assert "html{scroll-behavior:smooth" in sr.CSS and "html{scroll-behavior:auto}" in sr.CSS


def test_browser_chrome_and_favicon_match_the_page_palette():
    from tests.test_contrast import schemes
    from tests.test_site_data import AIRLINES, LIVE, PIPE, scored
    from delay_radar import site_data as sd
    html = sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t"))
    for scheme, v in schemes().items():
        assert f'<meta name="theme-color" content="{v["bg"]}" media="(prefers-color-scheme:{scheme})">' in html
    assert sr.FAVICON.count("%23") >= 4 and "%2314171c" not in sr.FAVICON   # no leftovers of the old palette


def test_usual_line_names_each_hub_and_marks_only_the_high_ones():
    rows = [{"hub": "ATL", "now_pct": 30, "usual_pct": 12, "days": 4, "change": 18, "word": "higher than usual"},
            {"hub": "SEA", "now_pct": 20, "usual_pct": 21, "days": 5, "change": -1, "word": "about usual"}]
    html = sr.usual_line(rows)
    assert "<b>ATL</b> higher than usual" in html and "usually 12% at this hour, over 4 days" in html
    assert html.count('class="up"') == 1


def test_usual_line_is_left_out_while_the_log_is_young():
    assert sr.usual_line([]) == "" and sr.usual_line(None) == ""


def test_footer_links_each_published_file_and_each_hub_file_on_this_site():
    html = sr.footer({"hubs": [{"hub": "ATL"}, {"hub": "SEA"}]}, None)
    for name in ("data.json", "data.csv", "history.json", "status.json", "quality.json", "hubs/ATL.json", "hubs/SEA.json"):
        assert f'href="{name}"' in html
    assert "github.com/Amir-Mirkazemi/delay-radar" in html


def test_footer_without_hubs_has_no_per_hub_list():
    assert "One page and one file per hub" not in sr.footer({"hubs": []}, "abc1234")


def test_the_footer_reports_feed_reliability_and_the_freshness_objective_when_known():
    from delay_radar import site_render as sr
    quality = {"sources": [{"source": "weather", "checks": 336, "uptime_pct": 99.4},
                           {"source": "faa", "checks": 336, "uptime_pct": 100.0}],
               "slo": {"coverage_pct": 98.2, "longest_gap_hours": 1.5, "met": True}}
    note = sr.reliability_note(quality)
    assert note == ("<p>Last 7 days, calls that worked: weather feed 99.4%, FAA feed 100%. "
                    "Fresh reading in 98.2% of half-hour slots, longest gap 1.5 h.</p>")
    assert sr.reliability_note(None) == "" and sr.reliability_note({}) == ""
    assert sr.reliability_note({"sources": [], "slo": {"coverage_pct": None, "longest_gap_hours": 0, "met": False}}) == ""
    assert "&lt;b&gt;" in sr.reliability_note({"sources": [{"source": "<b>", "checks": 1, "uptime_pct": 50.0}]})


def test_a_page_built_without_quality_is_unchanged_and_one_with_it_gains_the_sentence():
    from delay_radar import site_data as sd
    from delay_radar import site_render as sr
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:05")
    plain = sr.render(data)
    assert "calls that worked" not in plain and plain == sr.render(data, None, None)
    with_it = sr.render(data, None, {"sources": [{"source": "faa", "checks": 3, "uptime_pct": 100.0}]})
    assert "Last 7 days, calls that worked: FAA feed 100%." in with_it and "<script" not in with_it


def _page_data():
    return sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")


def test_the_outlook_sentence_is_shown_escaped_and_left_out_when_absent():
    h = sr.render({**_page_data(), "outlook": "A <b>calm</b> hour."})
    assert '<p class="outlook">A &lt;b&gt;calm&lt;/b&gt; hour.</p>' in h
    assert 'class="outlook"' not in sr.render({**_page_data(), "outlook": None})


def _feed(**kw):
    import xml.etree.ElementTree as ET
    return ET.fromstring(sr.render_feed({**_page_data(), **kw}))


ATOM = "{http://www.w3.org/2005/Atom}"


def _hubs(*levels):
    names = ["ATL", "DFW", "IAH", "LAS", "SEA"]
    return [{"hub": names[i], "city": names[i].title(), "pct": 10 + i, "level": lv} for i, lv in enumerate(levels)]


def test_the_feed_is_valid_xml_with_one_entry_that_carries_the_outlook():
    feed = _feed(outlook="Seattle is in the high band right now.", hubs=_hubs("Low", "High"))
    entries = feed.findall(ATOM + "entry")
    assert len(entries) == 1
    assert entries[0].find(ATOM + "title").text == "Seattle is in the high band right now."
    assert feed.find(ATOM + "updated").text == "2026-12-08T18:00:00Z"


def test_the_feed_item_id_changes_only_when_a_hub_changes_band():
    def entry_id(feed):
        return feed.find(ATOM + "entry").find(ATOM + "id").text
    low = _feed(hubs=_hubs("Low", "Low"))
    later = _feed(hubs=_hubs("Low", "Low"), generated_at_utc="2026-12-08 18:30")
    high = _feed(hubs=_hubs("Low", "High"))
    assert entry_id(low) == entry_id(later)
    assert entry_id(low) != entry_id(high)
    assert entry_id(low).startswith("tag:amir-mirkazemi.github.io,2026-12-08:")


def test_the_feed_escapes_text_and_names_a_fallback_title():
    feed = _feed(outlook="<b>x</b> & y", hubs=_hubs("Low"))
    assert feed.find(ATOM + "entry").find(ATOM + "title").text == "<b>x</b> & y"
    content = feed.find(ATOM + "entry").find(ATOM + "content").text
    assert "<b>x</b>" not in content and "&lt;b&gt;x&lt;/b&gt; &amp; y" in content
    assert _feed(outlook=None).find(ATOM + "entry").find(ATOM + "title").text == "Delay Radar update"


def test_the_manifest_names_the_app_and_points_at_a_real_icon_file():
    import json as _json
    m = _json.loads(sr.render_manifest())
    assert m["name"] == "Delay Radar" and m["display"] == "standalone" and m["start_url"] == "."
    assert m["icons"][0]["src"] == "icon.svg" and m["icons"][0]["type"] == "image/svg+xml"
    assert m["theme_color"] == sr.THEME_DARK


def test_the_icon_file_is_the_same_radar_as_the_inline_favicon():
    import xml.etree.ElementTree as ET
    root = ET.fromstring(sr.ICON_SVG)
    assert root.tag.endswith("svg") and root.get("viewBox") == "0 0 32 32"
    assert len(list(root)) == 4                      # the rounded square, the ring, the sweep and the centre


def test_security_txt_says_how_to_report_and_expires_after_the_build():
    from datetime import datetime, timezone
    text = sr.render_security(datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc))
    fields = dict(line.split(": ", 1) for line in text.splitlines())
    assert fields["Contact"] == f"{sr.REPO}/security/advisories/new"
    assert fields["Expires"] == "2027-03-22T12:00:00Z"
    assert fields["Policy"].endswith("/SECURITY.md") and fields["Canonical"] == sr.SITE + "security.txt"


def test_the_sitemap_lists_the_board_and_then_each_hub_page_with_the_same_date():
    import xml.etree.ElementTree as ET
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(sr.render_sitemap("2026-12-11", ["ATL", "SEA"]))
    assert [u.find("s:loc", ns).text for u in root.findall("s:url", ns)] == \
        [sr.SITE, sr.SITE + "hubs/ATL.html", sr.SITE + "hubs/SEA.html"]
    assert {u.find("s:lastmod", ns).text for u in root.findall("s:url", ns)} == {"2026-12-11"}


def _board_html(pages):
    d = _page_data()
    return sr._board(d["board"], None, pages)


def test_a_hub_code_links_to_its_page_only_when_the_page_exists():
    linked = _board_html({"ATL": "Atlanta"})
    assert '<a href="hubs/ATL.html" aria-label="Atlanta (ATL) hub page">ATL</a>' in linked
    assert 'href="hubs/SEA.html"' not in linked and ">SEA</div>" in linked
    assert "<a href" not in _board_html(None)


def test_the_hub_link_names_the_city_for_screen_readers_and_escapes_it():
    out = sr.hub_link("ATL", {"ATL": 'A"<b>'})
    assert 'aria-label="A&quot;&lt;b&gt; (ATL) hub page"' in out


def test_the_footer_links_each_hub_page_and_its_json_file():
    d = {"hubs": [{"hub": "ATL", "city": "Atlanta"}, {"hub": "SEA", "city": "Seattle"}]}
    out = sr.footer(d, None)
    assert '<a href="hubs/ATL.html">ATL</a> (<a href="hubs/ATL.json">json</a>)' in out
    assert '<a href="hubs/SEA.html">SEA</a>' in out and "One page and one file per hub" in out


WEEK_ROWS = [{"hub": "ATL", "days": 6, "runs": 288, "mean_pct": 11, "max_pct": 40, "share_high_pct": 4,
              "calmest_hour_utc": 3, "busiest_hour_utc": 18},
             {"hub": "SEA", "days": 7, "runs": 330, "mean_pct": 24, "max_pct": 61, "share_high_pct": 30,
              "calmest_hour_utc": 9, "busiest_hour_utc": 0}]


def test_the_week_table_has_one_row_per_hub_with_hours_in_words():
    out = sr.week_section(WEEK_ROWS, {"ATL": "Atlanta"})
    assert out.count("<tr>") == 3                                 # header and two hubs
    assert '<a href="hubs/ATL.html"' in out and ">SEA</th>" in out
    for token in (">11%<", ">40%<", ">4%<", "03:00 UTC", "18:00 UTC", ">30%<", "00:00 UTC", "over 7 days"):
        assert token in out
    assert 'id="week"' in out and "<th scope=\"col\">Busiest hour</th>" in out


def test_the_week_table_is_left_out_without_rows_and_says_day_for_one():
    assert sr.week_section([]) == "" and sr.week_section(None) == ""
    assert "over 1 day of" in sr.week_section([{**WEEK_ROWS[0], "days": 1}])


def test_the_page_shows_the_week_and_the_nav_links_to_it_only_then():
    from tests.test_site_data import AIRPORTS
    base = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, AIRPORTS)
    with_week = sr.render({**base, "week": WEEK_ROWS})
    assert 'id="week"' in with_week and 'href="#week"' in sr.nav({**base, "week": WEEK_ROWS})
    assert 'id="week"' not in sr.render(base) and 'href="#week"' not in sr.nav(base)


def test_every_file_the_footer_links_is_one_the_build_writes():
    from pathlib import Path

    from delay_radar import site_build
    source = Path(site_build.__file__).read_text()
    assert "feed.xml" in sr.FILES_LINKED
    for name in sr.FILES_LINKED:
        assert f'"{name}"' in source, name


def test_the_not_found_page_offers_each_hub_when_there_are_hubs():
    hubs = [{"hub": "ATL", "city": "Atlanta"}, {"hub": "SEA", "city": "<b>Seattle</b>"}]
    out = sr.render_404(hubs)
    assert f'<a href="{sr.SITE}hubs/ATL.html">Atlanta (ATL)</a>' in out
    assert "&lt;b&gt;Seattle&lt;/b&gt; (SEA)" in out and "<b>Seattle" not in out
    assert "straight to a hub" not in sr.render_404() and "straight to a hub" not in sr.render_404([])


def test_the_questions_section_uses_the_bands_from_the_data_and_needs_no_script():
    out = sr.faq({"low_below": 15, "high_from": 30})
    assert out.count("<details>") == 6 and 'id="faq"' in out
    assert "Low is under 15%, Moderate is 15% to 29% and High is 30% or more" in out
    assert "<script" not in out
    moved = sr.faq({"low_below": 10, "high_from": 25})
    assert "Low is under 10%, Moderate is 10% to 24% and High is 25% or more" in moved
    assert "under 15%" in sr.faq(None)                       # the default edges when the data has none


def test_the_questions_are_on_the_page_and_in_the_nav_even_with_no_other_sections():
    base = _page_data()
    assert 'id="faq"' in sr.render(base) and 'href="#faq"' in sr.nav(base)
    empty = sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "t")
    assert 'href="#faq"' in sr.nav(empty)


def _strips():
    hours = [{"start_utc": f"2026-12-08T{h:02d}:00Z", "pct": 10 + h, "level": "Low"} for h in range(24)]
    return [{"hub": "ATL", "airline": "Delta", "hours": hours}]


def test_a_strip_label_links_to_the_hub_page_and_the_image_role_stays_on_the_cells_only():
    out = sr.day_strips(_strips(), {"ATL": "Atlanta"})
    assert '<span class="hub2"><a href="hubs/ATL.html"' in out
    assert out.count('role="img"') == 1 and '<span class="cells" role="img" aria-label="Delta at ATL:' in out
    link_end = out.index("</a>")
    assert link_end < out.index('role="img"')                    # the link is not inside the image
    assert '<span class="hub2">ATL</span>' in sr.day_strips(_strips())


def test_a_usual_chip_links_to_its_hub_page_only_when_asked():
    rows = [{"hub": "ATL", "usual_pct": 12, "days": 5, "change": 8, "word": "higher than usual"}]
    linked = sr.usual_line(rows, {"ATL": "Atlanta"})
    assert '<b><a href="hubs/ATL.html" aria-label="Atlanta (ATL) hub page">ATL</a></b> higher than usual' in linked
    assert "<a " not in sr.usual_line(rows) and "<b>ATL</b> higher than usual" in sr.usual_line(rows)


def test_the_feed_entry_has_a_plain_text_summary_with_each_hub():
    feed = _feed(outlook="Seattle is in the high band right now.", hubs=_hubs("Low", "High"))
    entry = feed.find(ATOM + "entry")
    assert entry.find(ATOM + "summary").text == "Seattle is in the high band right now. Atl 10%. Dfw 11%."
    assert "<" not in entry.find(ATOM + "summary").text


def test_the_json_feed_has_one_item_with_the_same_id_as_the_atom_entry():
    import json as _json
    data = {**_page_data(), "outlook": "Seattle is in the high band right now.", "hubs": _hubs("Low", "High")}
    doc = _json.loads(sr.render_json_feed(data))
    atom_id = ET.fromstring(sr.render_feed(data)).find(ATOM + "entry").find(ATOM + "id").text
    assert doc["version"] == "https://jsonfeed.org/version/1.1" and doc["feed_url"] == sr.SITE + "feed.json"
    assert len(doc["items"]) == 1 and doc["items"][0]["id"] == atom_id
    assert doc["items"][0]["title"] == "Seattle is in the high band right now."
    assert doc["items"][0]["date_modified"] == "2026-12-08T18:00:00Z"
    assert "<script" not in doc["items"][0]["content_html"]


def test_the_json_feed_escapes_city_names_and_survives_a_board_with_no_hubs():
    import json as _json
    hubs = _hubs("Low")
    hubs[0]["city"] = "A<b>&"
    html = _json.loads(sr.render_json_feed({**_page_data(), "hubs": hubs}))["items"][0]["content_html"]
    assert "A&lt;b&gt;&amp;" in html and "<b>" not in html
    assert _json.loads(sr.render_json_feed({**_page_data(), "hubs": []}))["items"][0]["title"]


def test_the_sitemap_lists_the_board_then_each_hub_in_the_order_given_with_one_date():
    import re
    xml = sr.render_sitemap("2026-12-29", ["SEA", "ATL"])
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    assert locs[0] == sr.SITE and locs[1:] == [f"{sr.SITE}hubs/SEA.html", f"{sr.SITE}hubs/ATL.html"]
    assert set(re.findall(r"<lastmod>(.*?)</lastmod>", xml)) == {"2026-12-29"}


def test_the_sitemap_with_no_hubs_is_just_the_board_and_robots_points_at_it():
    assert sr.render_sitemap("2026-12-29").count("<url>") == 1
    assert f"Sitemap: {sr.SITE}sitemap.xml" in sr.ROBOTS
