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
    names = {"bg", "panel", "line", "text", "muted", "low", "mid", "high", "link"}
    for name, v in schemes().items():
        assert set(v) == names, name


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_text_colors_meet_wcag_aa_on_the_page_and_the_board(scheme):
    v = schemes()[scheme]
    for fg in ("text", "muted", "link", "mid"):          # mid is also used for the FAA flag text
        for bg in ("bg", "panel"):
            assert ratio(v[fg], v[bg]) >= 4.5, f"{scheme}: {fg} on {bg} = {ratio(v[fg], v[bg]):.2f}"


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_risk_bar_colors_are_distinct_from_the_track_by_3_to_1(scheme):
    v = schemes()[scheme]
    for level in ("low", "mid", "high"):
        assert ratio(v[level], v["line"]) >= 3.0, f"{scheme}: {level} bar vs track"
