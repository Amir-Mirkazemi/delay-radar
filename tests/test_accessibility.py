"""Basic accessibility checks on the built page: the board is a proper ARIA table, the skip link
points at something real, and the document declares its language and title."""
from html.parser import HTMLParser

from tests.test_html_valid import build


class Roles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.hrefs, self.roles, self.attrs = set(), [], [], {}
        self.stack: list[tuple[str, str | None]] = []
        self.bad_parent: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.attrs["lang"] = a.get("lang")
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and a.get("href", "").startswith("#"):
            self.hrefs.append(a["href"][1:])
        role = a.get("role")
        if role:
            self.roles.append(role)
            parent = next((r for _, r in reversed(self.stack) if r in {"table", "row"}), None)
            need = {"row": "table", "columnheader": "row", "cell": "row"}.get(role)
            if need and parent != need:
                self.bad_parent.append(f'{role} inside {parent!r}, expected {need!r}')
        if tag not in {"meta", "link", "br", "img", "hr", "input"}:
            self.stack.append((tag, role))

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()


def parsed():
    p = Roles()
    p.feed(build())
    return p


def test_board_is_a_well_formed_aria_table():
    p = parsed()
    assert "table" in p.roles and "row" in p.roles and "columnheader" in p.roles and "cell" in p.roles
    assert p.bad_parent == []


def test_header_has_one_columnheader_per_cell_in_a_row():
    p = parsed()
    assert p.roles.count("columnheader") == 5
    assert p.roles.count("cell") == 5 * (p.roles.count("row") - 1)  # the header row has headers, not cells


def test_skip_link_points_at_an_element_that_exists():
    p = parsed()
    assert p.hrefs, "expected a skip link"
    for target in p.hrefs:
        assert target in p.ids, f"#{target} does not exist"


def test_page_declares_language_and_title():
    p = parsed()
    assert p.attrs["lang"] == "en"
    assert "<title>" in build()


def full_page():
    """A page with every optional section present, so the checks cover all of it."""
    from delay_radar import site_data as sd
    from delay_radar import site_render as sr
    from tests.test_site_data import AIRLINES, LIVE, PIPE, scored
    cases = [{"key": k, "label": k, "pct": 30, "level": "High", "change": 5} for k in ("clear", "fog")]
    curves = [{"key": "wind_kt", "label": "Wind", "unit": "kt",
               "points": [{"x": 0, "pct": 10.0}, {"x": 30, "pct": 20.0}]}]
    usual = [{"hub": "ATL", "now_pct": 20, "usual_pct": 12, "days": 4, "change": 8, "word": "higher than usual"}]
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-18 12:00", airports=airports,
                       scenarios=[{"hub": "ATL", "now_pct": 20, "now_level": "Moderate", "cases": cases}],
                       sensitivity=curves, usual=usual)
    return sr.render(data)


def test_every_picture_says_what_it_shows():
    import re
    html = full_page()
    pictures = re.findall(r"<(\w+)[^>]*\brole=\"img\"[^>]*>", html)
    labelled = re.findall(r"<\w+[^>]*\brole=\"img\"[^>]*\baria-label=\"[^\"]{12,}\"", html)
    assert pictures and len(pictures) == len(labelled)


def test_every_section_link_in_the_bar_lands_on_a_heading():
    p = parsed_from(full_page())
    assert {"board", "what-if", "reacts", "trust"} <= p.ids
    nav = [h for h in p.hrefs if h in {"board", "day", "what-if", "reacts", "trust"}]
    assert nav and all(h in p.ids for h in p.hrefs)


def test_the_sideways_scrolling_table_can_be_reached_with_the_keyboard():
    html = full_page()
    assert 'class="scroll" role="region"' in html and 'tabindex="0"' in html


def test_keyboard_focus_is_visible_on_links_and_summaries():
    from delay_radar import site_render as sr
    assert "a:focus-visible" in sr.CSS and "outline:2px solid var(--accent)" in sr.CSS


def parsed_from(html):
    p = Roles()
    p.feed(html)
    return p
