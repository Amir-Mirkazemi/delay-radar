"""A printed or saved-as-PDF copy of the page should be readable on white paper: light colors, no
animation, no skip link, and the address of each link written out."""
import re

from delay_radar import site_render as sr


def print_block() -> str:
    m = re.search(r"@media print\{(.*?)\}\}", sr.CSS, re.S)
    assert m, "expected an @media print block"
    return m.group(1)


def test_print_uses_a_white_background_and_black_text():
    block = print_block()
    assert "--bg:#fff" in block and "--text:#000" in block


def test_print_hides_the_skip_link_and_stops_animation():
    block = print_block()
    assert ".skip{display:none}" in block
    assert "animation:none" in block


def test_print_writes_out_link_addresses():
    assert "attr(href)" in print_block()


def test_print_keeps_the_board_on_one_page():
    assert "break-inside:avoid" in print_block()


def test_print_keeps_the_risk_bar_colors():
    assert "print-color-adjust:exact" in print_block()
