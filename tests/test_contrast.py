"""WCAG contrast checks for both color schemes of the live page, read straight from its CSS."""
import re

import pytest

from delay_radar.site_render import CSS


def _vars(block: str) -> dict[str, str]:
    return dict(re.findall(r"--([a-z]+):(#[0-9a-fA-F]{6})", block))


def schemes() -> dict[str, dict[str, str]]:
    dark_block, light_block = CSS.split("@media (prefers-color-scheme:light)")
    return {"dark": _vars(dark_block.split("}")[0]), "light": _vars(light_block.split("}}")[0])}


def luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_ratio_matches_known_values():
    assert round(ratio("#000000", "#ffffff"), 1) == 21.0
    assert ratio("#777777", "#777777") == 1.0


def test_both_schemes_define_every_color():
    names = {"bg", "panel", "raised", "line", "text", "muted", "low", "mid", "high", "link", "accent"}
    for name, v in schemes().items():
        assert set(v) == names, name


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_text_colors_meet_wcag_aa_on_the_page_and_the_board(scheme):
    v = schemes()[scheme]
    for fg in ("text", "muted", "link", "mid"):          # mid is also used for the FAA flag text
        for bg in ("bg", "panel", "raised"):
            assert ratio(v[fg], v[bg]) >= 4.5, f"{scheme}: {fg} on {bg} = {ratio(v[fg], v[bg]):.2f}"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_risk_bar_colors_are_distinct_from_the_track_by_3_to_1(scheme):
    v = schemes()[scheme]
    for level in ("low", "mid", "high"):
        assert ratio(v[level], v["line"]) >= 3.0, f"{scheme}: {level} bar vs track"


# Non-text contrast (WCAG 1.4.11): the parts of a chart that carry meaning need 3:1 against what they sit on.

@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_sparkline_and_heat_strip_colors_are_visible_on_the_page_and_the_board(scheme):
    v = schemes()[scheme]
    for level in ("low", "mid", "high", "accent"):
        for bg in ("bg", "panel", "raised"):
            assert ratio(v[level], v[bg]) >= 3.0, f"{scheme}: {level} on {bg}"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_accuracy_bars_and_reliability_dots_stand_out_from_what_they_sit_on(scheme):
    v = schemes()[scheme]
    assert ratio(v["muted"], v["line"]) >= 3.0, f"{scheme}: baseline bar on its track"
    assert ratio(v["link"], v["line"]) >= 3.0, f"{scheme}: model bar on its track"
    assert ratio(v["link"], v["bg"]) >= 3.0, f"{scheme}: reliability dots on the page"
    assert ratio(v["muted"], v["bg"]) >= 4.5, f"{scheme}: chart axis labels"


def _rule(selector: str) -> str:
    m = re.search(re.escape(selector) + r"\{([^}]*)\}", CSS)
    assert m, f"no CSS rule for {selector}"
    return m.group(1)


def test_chart_css_uses_the_theme_variables_rather_than_fixed_colors():
    """A hard-coded hex in a chart rule would skip the contrast checks above and the light/dark switch."""
    for selector in (".spark.Low", ".spark.Moderate", ".spark.High", ".cells i.Low", ".cells i.Moderate",
                     ".cells i.High", ".reli circle", ".reli .tick", ".acc .track i", ".acc .model .track i"):
        assert "#" not in _rule(selector).replace("&#", ""), selector


def test_chart_levels_use_the_same_variable_as_the_risk_bars():
    assert "var(--low)" in _rule(".spark.Low") and "var(--mid)" in _rule(".spark.Moderate")
    assert "var(--high)" in _rule(".spark.High") and "var(--high)" in _rule(".cells i.High")


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_muted_text_is_readable_on_the_panels_the_new_parts_sit_on(scheme):
    """Weather notes, the summary captions and the board are all muted text on the panel color."""
    v = schemes()[scheme]
    assert ratio(v["muted"], v["panel"]) >= 4.5, f"{scheme}: muted text on panel"
    assert ratio(v["text"], v["panel"]) >= 7.0, f"{scheme}: body text on panel"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_map_pins_the_sun_and_the_lightning_stand_out_from_their_backgrounds(scheme):
    v = schemes()[scheme]
    for name in ("low", "mid", "high"):
        assert ratio(v[name], v["bg"]) >= 3.0, f"{scheme}: {name} pin on the page"
    assert ratio(v["mid"], v["panel"]) >= 3.0, f"{scheme}: sun and lightning on the banner"
    assert ratio(v["muted"], v["panel"]) >= 3.0, f"{scheme}: runway markings and storm clouds"
