import re

from delay_radar import site_render as sr
from delay_radar import site_visuals as sv
from delay_radar import us_map

HUBS = [
    {"hub": "ATL", "city": "Atlanta", "lat": 33.64, "lon": -84.43, "airlines": ["Delta"], "pct": 13,
     "level": "Low", "faa_program": False},
    {"hub": "SEA", "city": "Seattle", "lat": 47.45, "lon": -122.31, "airlines": ["Alaska"], "pct": 34,
     "level": "High", "faa_program": True},
]


def pins(svg):
    return re.findall(r'<g class="pin (\w+)">.*?class="dot" cx="([\d.]+)" cy="([\d.]+)".*?</g>', svg)


def test_the_map_draws_the_outline_and_one_pin_per_hub_in_its_band_color_class():
    svg = sv.hub_map(HUBS)
    assert svg.count('class="land"') == 1 and svg.count('class="pin ') == 2
    assert [p[0] for p in pins(svg)] == ["Low", "High"]


def test_pins_sit_where_the_projection_puts_them_and_inside_the_viewbox():
    svg = sv.hub_map(HUBS)
    for (lvl, x, y), h in zip(pins(svg), HUBS):
        assert (float(x), float(y)) == us_map.project(h["lat"], h["lon"])
        assert 0 < float(x) < us_map.WIDTH and 0 < float(y) < us_map.HEIGHT


def test_the_map_is_described_in_words_for_screen_readers_and_each_pin_has_a_tooltip():
    svg = sv.hub_map(HUBS)
    assert 'role="img"' in svg and "Atlanta 13% Low; Seattle 34% High" in svg
    assert "<title>Seattle (SEA): worst reading 34%, High</title>" in svg


def test_labels_show_the_hub_code_and_the_percent_as_real_text():
    svg = sv.hub_map(HUBS)
    assert ">ATL</tspan>" in svg and ">34%</tspan>" in svg
    assert svg.count('<text class="lbl"') == 2


def test_the_map_is_empty_without_hubs_and_escapes_names():
    assert sv.hub_map(None) == "" and sv.hub_map([]) == ""
    bad = [{**HUBS[0], "city": "<script>x</script>", "hub": "A&B"}]
    svg = sv.hub_map(bad)
    assert "<script>" not in svg and "A&amp;B" in svg


def test_map_css_is_part_of_the_page_and_uses_theme_variables_only():
    assert sv.CSS in sr.CSS
    for rule in re.findall(r"\{([^}]*)\}", sv.CSS):
        assert "#" not in rule, rule


def test_the_page_shows_the_map_after_the_summary_and_before_the_board():
    from tests.test_site_data import AIRLINES, AIRPORTS, LIVE, PIPE, scored
    from delay_radar import site_data as sd
    html = sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, AIRPORTS))
    assert html.index('class="summary"') < html.index('class="map"') < html.index('id="board"')
    assert 'class="map"' not in sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t"))


def test_busy_pins_pulse_faster_and_calm_pins_do_not_pulse():
    assert ".map .pin.High .ring{animation:ping 1.8s" in sv.CSS
    assert ".map .pin.Moderate .ring{animation:ping 3.4s" in sv.CSS
    assert "pin.Low .ring{animation" not in sv.CSS


def test_the_pulse_is_switched_off_for_reduced_motion_and_for_print():
    at = sv.CSS.index("prefers-reduced-motion")
    assert "animation:none" in sv.CSS[at:at + 80]
    assert "@media print{.map .pin.High .ring,.map .pin.Moderate .ring{animation:none}}" in sv.CSS


def test_the_pulse_ring_is_decorative_and_invisible_until_animated():
    assert ".map .pin .ring{fill:none;stroke-width:2;opacity:0}" in sv.CSS
    assert 'class="ring"' in sv.hub_map(HUBS)


def test_hero_is_decorative_so_screen_readers_skip_it():
    h = sv.hero()
    assert h.startswith('<figure class="hero" aria-hidden="true">') and "<title>" not in h
    assert 'role="img"' not in h and "aria-label" not in h and 'focusable="false"' in h


def test_hero_has_one_plane_a_runway_a_glide_path_and_lights_and_no_scripts_or_images():
    h = sv.hero()
    assert h.count('class="plane"') == 1 and h.count('class="runway"') == 1 and h.count('class="glide"') == 1
    assert h.count("<circle") >= 9 + 8 and "<script" not in h and "<image" not in h and "href=" not in h


def test_the_landing_animation_touches_down_on_the_runway_and_stays_in_the_picture():
    steps = {int(p): (int(x), int(y)) for p, x, y in re.findall(r"(\d+)%\{transform:translate\((-?\d+)px,(-?\d+)px\)", sv.CSS)}
    runway_top = 125
    assert steps[66][1] == 115 and steps[90][1] == 115                       # wheels (+12) reach 127 > runway top
    assert 115 + 12 >= runway_top and steps[62][1] < steps[66][1]            # still descending just before touchdown
    xs = [x for x, _ in steps.values()]
    assert xs == sorted(xs) and xs[0] < 0 < xs[-1]                           # always moving forward, enters from the left


def test_the_plane_only_fades_in_and_out_at_the_edges_of_the_picture():
    assert "0%{transform:translate(-50px,48px) rotate(6deg);opacity:0}" in sv.CSS
    assert "100%{transform:translate(540px,115px) rotate(0deg);opacity:0}" in sv.CSS


def test_reduced_motion_parks_the_plane_on_the_runway_and_stops_the_lights():
    at = sv.CSS.index("prefers-reduced-motion:reduce){\n.hero")
    block = sv.CSS[at:at + 160]
    assert "animation:none;transform:translate(300px,115px)" in block and ".hero .lights circle{animation:none}" in block


def test_print_hides_the_hero_and_it_uses_theme_variables_only():
    assert "@media print{.hero{display:none}}" in sv.CSS
    hero_rules = [r for r in re.findall(r"\.hero[^{]*\{([^}]*)\}", sv.CSS)]
    assert hero_rules and all("#" not in r for r in hero_rules)


def test_the_page_shows_the_headline_then_the_callout_and_the_radar_beside_them():
    from tests.test_site_data import AIRLINES, AIRPORTS, LIVE, PIPE, scored
    from delay_radar import site_data as sd
    html = sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, AIRPORTS))
    assert html.index("<h1>") < html.index('class="callout') < html.index('<figure class="radar')
    assert html.index('<figure class="radar') < html.index('class="summary"')


def test_the_sky_matches_the_mood_and_is_empty_when_unknown():
    assert 'class="sun"' in sv.sky("Low") and "cloud" not in sv.sky("Low")
    mod = sv.sky("Moderate")
    assert "cloud-a" in mod and "cloud-b" in mod and "rain" not in mod and "sun" not in mod
    high = sv.sky("High")
    assert 'class="rain"' in high and 'class="bolt"' in high and high.count("<line") >= 8
    assert sv.sky(None) == "" and sv.sky("Weird") == ""


def test_the_hero_is_tagged_with_the_level_and_the_sky_goes_behind_the_plane():
    h = sv.hero("High")
    assert h.startswith('<figure class="hero High" aria-hidden="true">')
    assert h.index('class="rain"') < h.index('class="plane"')
    assert sv.hero("nonsense").startswith('<figure class="hero" aria-hidden')


def test_weather_effects_stop_for_reduced_motion():
    at = sv.CSS.index("prefers-reduced-motion:reduce){\n.hero")
    block = sv.CSS[at:at + 400]
    for name in (".cloud-a", ".cloud-b", ".rain line", ".bolt", ".rays"):
        assert name in block
    assert "animation:none" in block


def test_every_sky_animation_is_defined():
    for name in set(re.findall(r"animation:(\w+)", sv.CSS)) - {"none"}:
        assert f"@keyframes {name}" in sv.CSS, name


def test_the_radar_is_tagged_with_the_network_level_and_left_out_when_there_is_no_data():
    from tests.test_site_data import AIRLINES, AIRPORTS, LIVE, PIPE, scored
    from delay_radar import site_data as sd
    html = sr.render(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, AIRPORTS))
    assert '<figure class="radar Moderate"' in html and ">15%<" in html
    empty = sr.render(sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "t", None, AIRPORTS))
    assert 'class="radar' not in empty and "<h1>Delay Radar</h1>" in empty


def _blocks(css: str, header: str):
    """(start, end) of each `@media ...{ ... }` block that begins with `header`, by counting braces."""
    for m in re.finditer(re.escape(header) + r"\s*\{", css):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        yield m.start(), i


def _rules(css: str):
    for sel, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", css):
        for one in sel.split(","):
            yield one.strip(), body


def test_every_animation_is_stopped_for_reduced_motion_by_an_identical_selector_that_comes_later():
    """CSS applies the more specific rule, and for equal specificity the LATER one. A switch-off written
    with a looser selector (or placed earlier) silently does nothing, and string checks cannot see that,
    so each animated selector needs the very same selector inside a reduced-motion block after it."""
    css = sv.CSS
    blocks = list(_blocks(css, "@media (prefers-reduced-motion:reduce)"))
    assert blocks
    stoppers = {}
    for a, b in blocks:
        for sel, body in _rules(css[a:b][css[a:b].index("{") + 1:-1]):
            if "animation:none" in body:
                stoppers.setdefault(sel, a)
    starters = []
    for sel, body in _rules(css):
        if re.search(r"animation:(?!none)", body):
            starters.append((sel, css.index(sel)))
    assert len(starters) >= 8
    for sel, at in starters:
        assert sel in stoppers and stoppers[sel] > at, f"reduced motion does not reliably stop {sel}"


def test_print_stops_the_map_rings_with_the_same_selectors_that_start_them():
    css = sv.CSS
    started = {sel for sel, body in _rules(css) if re.search(r"animation:ping", body)}
    a = css.index("@media print{.map")
    b = css.index("}}", a) + 2
    stopped = {sel for sel, body in _rules(css[a + len("@media print{"):b - 1]) if "animation:none" in body}
    assert started == {".map .pin.High .ring", ".map .pin.Moderate .ring"} == stopped


def test_each_label_is_one_line_so_close_hubs_cannot_overlap_vertically():
    svg = sv.hub_map(HUBS)
    labels = re.findall(r'<text class="lbl" x="([\d.]+)" y="([\d.]+)"><tspan class="code">(\w+)</tspan><tspan class="pct" dx="6">(\d+)%</tspan></text>', svg)
    assert [(c, p) for _, _, c, p in labels] == [("ATL", "13"), ("SEA", "34")]


def test_labels_grow_on_phones_so_they_stay_readable_when_the_map_shrinks():
    assert "@media (max-width:560px){.map .code{font-size:23px}.map .pct{font-size:21px}}" in sv.CSS


def test_pin_shapes_tell_the_level_without_color():
    assert sv.pin_mark("Low", 10, 20) == ""
    assert sv.pin_mark("Moderate", 10, 20).count("<rect") == 1 and "<circle" not in sv.pin_mark("Moderate", 10, 20)
    high = sv.pin_mark("High", 10, 20)
    assert high.count("<rect") == 1 and high.count("<circle") == 1
    assert sv.pin_mark("nonsense", 10, 20) == ""


def test_the_map_draws_a_mark_only_inside_the_pins_that_need_one():
    svg = sv.hub_map(HUBS)                      # one Low pin, one High pin
    low, high = svg.split('<g class="pin ')[1:]
    assert 'class="mark"' not in low and 'class="mark"' in high
    assert "exclamation mark means High" in svg


def test_radar_radius_grows_with_risk_and_stops_at_the_rim():
    assert sv.radar_radius(0) == sv.RADAR_R0 and sv.radar_radius(60) == sv.radar_radius(99) == sv.RADAR_R0 + sv.RADAR_SPAN
    assert sv.radar_radius(15) < sv.radar_radius(30) < sv.radar_radius(45) and sv.radar_radius(-5) == sv.RADAR_R0


def test_radar_has_a_dot_per_hub_rings_at_the_band_edges_and_the_average_in_the_middle():
    hubs = [{"hub": "ATL", "pct": 19, "level": "Moderate"}, {"hub": "SEA", "pct": 55, "level": "High"},
            {"hub": "DFW", "pct": 8, "level": "Low"}]
    svg = sv.radar(hubs, {"average_pct": 27, "level": "Moderate"})
    assert svg.count('class="blip ') == 3 and svg.count('class="ring"') == 3
    assert ">15%<" in svg and ">30%<" in svg and ">60%+<" in svg
    assert '<figure class="radar Moderate" role="img"' in svg and "<b>27%</b>" in svg
    assert "ATL 19% Moderate" in svg and "<script" not in svg and "<img" not in svg and "http" not in svg.replace("http://www.w3.org", "")


def test_radar_leaves_out_what_it_cannot_draw():
    assert sv.radar(None, None) == "" and sv.radar([], {"average_pct": 5}) == ""
    one = sv.radar([{"hub": "ATL", "pct": 5, "level": "Low"}], None)
    assert 'class="core"' not in one and one.startswith('<figure class="radar"')


def test_radar_sweep_stops_for_reduced_motion_and_print_and_uses_only_theme_colors():
    assert ".radar .sweep{animation:none;display:none}" in sv.CSS and "@media print{.radar .sweep{display:none}}" in sv.CSS
    rules = re.findall(r"\.radar[^{]*\{([^}]*)\}", sv.CSS)
    assert rules and all("#" not in r for r in rules)


def test_radar_escapes_hub_names():
    assert "<b>" not in sv.radar([{"hub": "<b>", "pct": 5, "level": "Low"}], None)
