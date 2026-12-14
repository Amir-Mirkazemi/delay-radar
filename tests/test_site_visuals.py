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
    assert ">ATL</text>" in svg and ">34%</text>" in svg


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
    assert "@media print{.map .pin .ring{animation:none}}" in sv.CSS


def test_the_pulse_ring_is_decorative_and_invisible_until_animated():
    assert ".map .pin .ring{fill:none;stroke-width:2;opacity:0}" in sv.CSS
    assert 'class="ring"' in sv.hub_map(HUBS)
