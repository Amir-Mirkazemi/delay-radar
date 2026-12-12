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
