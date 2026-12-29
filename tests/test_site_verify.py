
import json

import pytest

from delay_radar import site_verify as v

GOOD = ('<html lang="en"><head><title>t</title></head><body><nav><a href="#a">A</a></nav>'
        '<h1>x</h1><h2 id="a">a</h2><h3>b</h3><a href="https://example.com">out</a></body></html>')


def site(tmp_path, html=GOOD):
    for n in v.REQUIRED:
        (tmp_path / n).write_text("{}" if n.endswith((".json", ".webmanifest")) else "<a/>" if n in v.XML_FILES else "x")
    (tmp_path / "feed.json").write_text('{"version": "https://jsonfeed.org/version/1.1", "items": [{"id": "a"}]}')
    (tmp_path / "index.html").write_text(html)
    return tmp_path


def test_a_good_folder_has_no_problems(tmp_path):
    assert v.problems(site(tmp_path)) == []


def test_a_missing_empty_or_broken_file_is_named(tmp_path):
    folder = site(tmp_path)
    (folder / "sitemap.xml").unlink()
    (folder / "badge.json").write_text("{nope")
    (folder / "robots.txt").write_text("")
    out = v.problems(folder)
    assert "sitemap.xml is missing" in out and "robots.txt is empty" in out
    assert any(p.startswith("badge.json is not valid JSON") for p in out)


def test_a_feed_or_sitemap_that_is_not_xml_is_named(tmp_path):
    folder = site(tmp_path)
    (folder / "feed.xml").write_text("<feed><entry></feed>")
    out = v.problems(folder)
    assert any(p.startswith("feed.xml is not valid XML") for p in out)
    assert not any(p.startswith("sitemap.xml") for p in out)


def test_the_feed_is_a_required_file(tmp_path):
    folder = site(tmp_path)
    (folder / "feed.xml").unlink()
    assert "feed.xml is missing" in v.problems(folder)


@pytest.mark.parametrize("html, text", [
    (GOOD.replace('<html lang="en">', "<html>"), "no lang"),
    (GOOD.replace("<title>t</title>", ""), "no <title>"),
    (GOOD.replace("<h1>x</h1>", "<h1>x</h1><h1>y</h1>"), "expected one <h1>, found 2"),
    (GOOD.replace("<h3>b</h3>", "<h4>b</h4>"), "jumps from h2 to h4"),
    (GOOD.replace('<h3>b</h3>', '<h3 id="a">b</h3>'), "id used more than once: a"),
    (GOOD.replace('href="#a"', 'href="#zzz"'), "#zzz but nothing has that id"),
    (GOOD.replace("<h1>", '<img src="https://cdn.example/x.png"><h1>'), "loads https://cdn.example/x.png"),
    (GOOD.replace("<h1>", '<script>1</script><h1>'), "no scripts"),
    (GOOD.replace("<title>", '<link rel="stylesheet" href="//cdn.example/a.css"><title>'), "loads //cdn.example/a.css"),
])
def test_each_page_problem_is_reported(html, text):
    assert any(text in p for p in v.check_page(html)), v.check_page(html)


def test_plain_outbound_links_are_fine():
    assert v.check_page(GOOD) == []


def test_the_command_line_reports_and_sets_the_exit_code(tmp_path, capsys):
    folder = site(tmp_path)
    assert v.main([str(folder)]) == 0 and "OK" in capsys.readouterr().out
    (folder / "data.csv").unlink()
    assert v.main([str(folder)]) == 1 and "data.csv is missing" in capsys.readouterr().out


def test_a_page_the_real_build_makes_passes(tmp_path):
    from datetime import datetime, timezone

    from delay_radar import site_build as sb
    from delay_radar.config import load_config
    from tests.test_site_data import LIVE, PIPE, scored
    cfg = load_config()
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, datetime(2026, 12, 18, 12, tzinfo=timezone.utc))
    assert v.problems(tmp_path) == []


def test_links_to_files_on_the_site_must_point_at_real_files(tmp_path):
    folder = site(tmp_path, GOOD.replace("</body>", '<a href="data.json">d</a><a href="hubs/ATL.json#x">h</a></body>'))
    out = v.problems(folder)
    assert out == ["index.html: links to hubs/ATL.json but that file is not in the folder"]
    (folder / "hubs").mkdir()
    (folder / "hubs" / "ATL.json").write_text("{}")
    (folder / "hubs" / "ATL.html").write_text(HUB_PAGE)
    (folder / "hubs" / "ATL.csv").write_text("hub,airline,direction,time_utc,risk_pct\n")
    assert v.problems(folder) == []


HUB_PAGE = ('<html lang="en"><head><title>t</title></head><body><a href="../index.html">all</a>'
            '<h1>x</h1><a href="ATL.json">json</a></body></html>')


def with_hub(folder, page=HUB_PAGE, json_too=True):
    (folder / "hubs").mkdir(exist_ok=True)
    (folder / "hubs" / "ATL.html").write_text(page)
    if json_too:
        (folder / "hubs" / "ATL.json").write_text("{}")
        (folder / "hubs" / "ATL.csv").write_text("hub,airline,direction,time_utc,risk_pct\n")
    return folder


def test_a_good_hub_page_beside_its_json_has_no_problems(tmp_path):
    assert v.problems(with_hub(site(tmp_path))) == []


def test_a_hub_page_is_checked_like_the_board_and_named_in_the_problem(tmp_path):
    folder = with_hub(site(tmp_path), HUB_PAGE.replace('<html lang="en">', "<html>").replace("ATL.json", "NOPE.json"))
    out = v.problems(folder)
    assert "hubs/ATL.html: <html> has no lang attribute" in out
    assert "hubs/ATL.html: links to NOPE.json but that file is not in the folder" in out


def test_a_hub_json_without_a_page_and_a_page_without_json_are_both_named(tmp_path):
    folder = site(tmp_path)
    (folder / "hubs").mkdir()
    (folder / "hubs" / "SEA.json").write_text("{}")
    (folder / "hubs" / "ATL.html").write_text(HUB_PAGE)
    out = v.problems(folder)
    assert "hubs/SEA.html is missing (hubs/SEA.json exists)" in out
    assert "hubs/ATL.html has no hubs/ATL.json beside it" in out


def test_a_hub_page_may_not_run_a_script(tmp_path):
    out = v.problems(with_hub(site(tmp_path), HUB_PAGE.replace("<h1>", "<script>1</script><h1>")))
    assert any("hubs/ATL.html" in p and "no scripts" in p for p in out)


def test_a_canonical_link_is_not_a_load_but_a_stylesheet_from_elsewhere_is():
    canonical = GOOD.replace("<title>t</title>", '<link rel="canonical" href="https://example.com/x"><title>t</title>')
    assert v.check_page(canonical) == []
    sheet = GOOD.replace("<title>t</title>", '<link rel="stylesheet" href="https://example.com/a.css"><title>t</title>')
    assert any("loads https://example.com/a.css" in p for p in v.check_page(sheet))


def test_the_ok_line_counts_hub_pages_and_says_nothing_extra_without_any(tmp_path, capsys):
    folder = site(tmp_path)
    assert v.main([str(folder)]) == 0
    assert capsys.readouterr().out.strip() == f"OK: {folder} looks right."
    with_hub(folder)
    assert v.main([str(folder)]) == 0
    assert capsys.readouterr().out.strip() == f"OK: {folder} looks right (1 hub page)."
    (folder / "hubs" / "SEA.html").write_text(HUB_PAGE)
    (folder / "hubs" / "SEA.json").write_text("{}")
    assert v.ok_line(folder).endswith("(2 hub pages).")


def test_a_hub_json_without_its_csv_is_reported(tmp_path):
    folder = with_hub(site(tmp_path))
    (folder / "hubs" / "ATL.csv").unlink()
    assert "hubs/ATL.csv is missing (hubs/ATL.json exists)" in v.problems(folder)


def test_a_hub_csv_with_the_wrong_header_is_named(tmp_path):
    folder = with_hub(site(tmp_path))
    (folder / "hubs" / "ATL.csv").write_text("a,b\n")
    assert any(p.startswith("hubs/ATL.csv: the first line should be hub,airline,") for p in v.problems(folder))


def test_the_json_feed_must_say_which_version_it_is_and_have_an_item(tmp_path):
    folder = site(tmp_path)
    (folder / "feed.json").write_text('{"version": "https://jsonfeed.org/version/1.1", "items": [{"id": "a"}]}')
    assert v.problems(folder) == []
    (folder / "feed.json").write_text('{"version": "nope", "items": []}')
    assert "feed.json is not a JSON Feed with at least one item" in v.problems(folder)
    (folder / "feed.json").write_text("[1, 2]")                     # valid JSON, wrong shape: still a clear message
    assert "feed.json is not a JSON Feed with at least one item" in v.problems(folder)


def test_a_hub_file_that_names_another_hub_or_another_build_time_is_reported(tmp_path):
    folder = with_hub(site(tmp_path))
    (folder / "data.json").write_text(json.dumps({"generated_at_utc": "2026-12-29 10:00"}))
    (folder / "hubs" / "ATL.json").write_text(json.dumps({"hub": "SEA", "generated_at_utc": "2026-12-29 09:30"}))
    found = v.problems(folder)
    assert "hubs/ATL.json says it is hub SEA" in found
    assert "hubs/ATL.json was built at 2026-12-29 09:30 but data.json at 2026-12-29 10:00" in found


def test_agreeing_or_silent_hub_files_are_not_reported(tmp_path):
    folder = with_hub(site(tmp_path))
    (folder / "data.json").write_text(json.dumps({"generated_at_utc": "2026-12-29 10:00"}))
    (folder / "hubs" / "ATL.json").write_text(json.dumps({"hub": "ATL", "generated_at_utc": "2026-12-29 10:00"}))
    assert v.cross_checks(folder) == []
    (folder / "hubs" / "ATL.json").write_text("{}")                  # says nothing: nothing to disagree with
    assert v.cross_checks(folder) == []


def test_the_two_feeds_must_carry_the_same_item_id(tmp_path):
    folder = site(tmp_path)
    atom = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:x,2026:a</id></entry></feed>'
    (folder / "feed.xml").write_text(atom)
    (folder / "feed.json").write_text(json.dumps({"version": "https://jsonfeed.org/version/1.1",
                                                  "items": [{"id": "tag:x,2026:a"}]}))
    assert v.cross_checks(folder) == []
    (folder / "feed.json").write_text(json.dumps({"version": "https://jsonfeed.org/version/1.1",
                                                  "items": [{"id": "tag:x,2026:b"}]}))
    assert v.cross_checks(folder) == ["feed.json and feed.xml carry different item ids"]
