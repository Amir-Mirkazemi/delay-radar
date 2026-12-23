"""Windows high-contrast mode drops background colors, which would blank the risk bars and the 24-hour
cells, and some people ask their system for more contrast. The CSS answers both."""
import re

from delay_radar import site_render as sr


def block(media: str) -> str:
    m = re.search(re.escape(media) + r"\{(.*?)\}\}", sr.CSS, re.S)
    assert m, f"expected a {media} block"
    return m.group(1)


def test_forced_colors_keeps_the_risk_colors_and_outlines_the_shapes():
    css = block("@media (forced-colors:active)")
    for selector in (".bar i", ".cells i", ".acc .track i", ".legend li:before"):
        assert selector in css.split("{")[0] or selector in css
    assert "forced-color-adjust:none" in css
    assert "border:1px solid CanvasText" in css


def test_more_contrast_uses_the_full_text_color_for_secondary_text_and_borders():
    css = block("@media (prefers-contrast:more)")
    assert ".sub" in css and ".note" in css and "color:var(--text)" in css
    assert "border-color:var(--text)" in css


def test_the_new_blocks_do_not_disturb_the_color_scheme_split_the_contrast_tests_rely_on():
    assert sr.CSS.count("@media (prefers-color-scheme:light)") == 1
    assert "--bg:#fff" in re.search(r"@media print\{(.*?)\}\}", sr.CSS, re.S).group(1)       # the first print block is still the page's


def test_a_section_you_jump_to_flashes_briefly_and_not_for_people_who_ask_for_less_motion():
    assert "h2:target{animation:flash" in sr.CSS
    assert "@media (prefers-reduced-motion:reduce){h2:target{animation:none}}" in sr.CSS
