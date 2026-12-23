"""The pages are built by string formatting, so check the markup is well formed: every tag that is
opened is closed in order, and nothing is left dangling."""
from html.parser import HTMLParser

from delay_radar import site_data as sd
from delay_radar import site_render as sr
from tests.test_site_data import AIRLINES, LIVE, PIPE, scored

VOID = {"meta", "link", "br", "img", "hr", "input"}


class Checker(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected </{tag}> with open {self.stack[-3:]}")
        else:
            self.stack.pop()


def problems(html: str) -> list[str]:
    c = Checker()
    c.feed(html)
    c.close()
    return c.errors + [f"unclosed <{t}>" for t in c.stack]


def build(scored_df=None, pipe=PIPE, missing=False):
    df = scored() if scored_df is None else scored_df
    if missing:
        df = df[df.hub == "ATL"]
    return sr.render(sd.assemble(df, AIRLINES, LIVE, pipe, "2026-12-09 18:00"))


def test_board_page_is_well_formed():
    assert problems(build()) == []


def test_page_without_sharper_model_section_is_well_formed():
    assert problems(build(pipe=None)) == []


def test_page_with_a_hub_missing_is_well_formed():
    assert problems(build(missing=True)) == []


def test_404_page_is_well_formed():
    assert problems(sr.render_404()) == []


def test_checker_actually_catches_a_broken_page():
    assert problems("<div><p>oops</div>")
    assert problems("<ul><li>a</ul>")
    assert problems("<div>") == ["unclosed <div>"]


def test_page_with_trend_charts_is_well_formed():
    from tests.test_site_data import history_for
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-09 18:00", history_for())
    assert problems(sr.render(d)) == []


def test_page_with_weather_notes_and_a_storm_is_well_formed():
    from tests.test_site_data import scored as base, with_weather
    df = with_weather(base(), thunder=1, ceiling_ft=600, vis_mi=2.0, gust_kt=35)
    assert problems(build(df)) == []


def test_the_not_found_page_with_hubs_is_well_formed():
    assert problems(sr.render_404([{"hub": "ATL", "city": "Atlanta"}, {"hub": "SEA", "city": "Seattle"}])) == []
