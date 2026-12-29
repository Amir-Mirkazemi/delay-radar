from delay_radar import hub_text

DOC = {
    "hub": "SEA", "city": "Seattle", "generated_at_utc": "2026-12-28 05:00", "pct": 22, "level": "Moderate",
    "summary": "Seattle is in the moderate band: the highest reading is 22% (Alaska, departures).",
    "airlines": [{"airline": "Alaska", "departure": {"pct": 22, "level": "Moderate"},
                  "arrival": {"pct": 19.4, "level": "Moderate"}}],
    "usual": {"word": "higher than usual"},
    "week": {"days": 3, "runs": 72, "mean_pct": 26, "max_pct": 32, "share_high_pct": 36},
    "what_if": [{"label": "Clear and calm", "pct": 22, "level": "Moderate", "change": 0},
                {"label": "Dense fog", "pct": 31, "level": "High", "change": 9},
                {"label": "Strong gusts", "pct": 18, "level": "Low", "change": -4}],
}


def test_the_text_has_the_summary_each_airline_usual_week_and_what_if():
    text = hub_text.render(DOC)
    assert text.splitlines()[0] == "Seattle (SEA), 2026-12-28 05:00 UTC"
    assert DOC["summary"] in text
    assert "Alaska: departures 22% (Moderate), arrivals 19% (Moderate)" in text
    assert "Compared with usual for this hour: higher than usual" in text
    assert "Last 3 days: average 26%, peak 32%, 36% of the time in the high band" in text
    assert "Dense fog" in text and "+9" in text and "-4" in text and "no change" in text


def test_parts_the_document_lacks_are_left_out():
    bare = {"hub": "SEA", "city": "Seattle", "generated_at_utc": "2026-12-28 05:00", "airlines": []}
    assert hub_text.render(bare) == "Seattle (SEA), 2026-12-28 05:00 UTC"


def test_main_reads_the_hub_file_and_upper_cases_the_code(capsys):
    seen = []

    def fake_get(site, name):
        seen.append((site, name))
        return DOC

    assert hub_text.main(["sea", "somewhere"], get=fake_get) == 0
    assert seen == [("somewhere", "hubs/SEA.json")]
    assert "Seattle (SEA)" in capsys.readouterr().out


def test_main_without_a_hub_lists_the_hubs_highest_first(capsys):
    board = {"generated_at_utc": "2026-12-28 05:00", "hubs": [
        {"hub": "SEA", "city": "Seattle", "pct": 9, "level": "Low"},
        {"hub": "LAS", "city": "Las Vegas", "pct": 40, "level": "High"}]}
    assert hub_text.main([], get=lambda site, name: board) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[1] == "  LAS  Las Vegas: 40% (High)" and out[2] == "  SEA  Seattle: 9% (Low)"


def test_an_empty_board_and_a_stray_option_are_handled(capsys):
    assert hub_text.listing({"generated_at_utc": "x", "hubs": []}) == "No hubs on the board."
    assert hub_text.main(["--nope"]) == 2
    assert "Usage" in capsys.readouterr().err
    assert hub_text.main(["--list"], get=lambda s, n: {"generated_at_utc": "x", "hubs": []}) == 0


def test_main_reports_a_missing_file_in_one_line(capsys):
    def broken(site, name):
        raise FileNotFoundError(name)

    assert hub_text.main(["ZZZ", "nowhere"], get=broken) == 1
    assert "Could not read hubs/ZZZ.json from nowhere: FileNotFoundError" in capsys.readouterr().err


def test_the_week_line_gives_calmest_and_busiest_hours_on_the_hubs_clock():
    doc = {**DOC, "week": {**DOC["week"], "calmest_hour_utc": 4, "busiest_hour_utc": 20}}
    text = hub_text.render(doc)
    assert "  calmest around 04:00 UTC (8 p.m. PST), busiest around 20:00 UTC (noon PST)" in text


def test_a_week_without_hours_or_a_bad_date_still_renders():
    assert "calmest" not in hub_text.render(DOC)
    doc = {**DOC, "generated_at_utc": "later", "week": {**DOC["week"], "calmest_hour_utc": 4, "busiest_hour_utc": 20}}
    assert "calmest around 04:00 UTC, busiest around 20:00 UTC" in hub_text.render(doc)


def test_what_if_columns_line_up_whatever_the_label_lengths():
    doc = {**DOC, "what_if": [{"label": "A", "pct": 5, "level": "Low", "change": 0},
                              {"label": "A much longer label", "pct": 50, "level": "High", "change": 45}]}
    rows = [ln for ln in hub_text.render(doc).splitlines() if ln.startswith("  A")]
    assert len({ln.index("%") - len(ln.split("%")[0].split()[-1]) for ln in rows}) == 1
    assert rows[1].endswith("50% (High, +45)")


def test_the_terminal_view_says_how_long_the_hub_has_been_in_its_band():
    doc = {**DOC, "streak": {"level": "Moderate", "pct": 22, "since_utc": "2026-12-28 01:30", "hours": 3.5}}
    assert "In the Moderate band for 3.5 hours, since 01:30 UTC" in hub_text.render(doc)
    assert "band for" not in hub_text.render(DOC)
    assert "band for" not in hub_text.render({**DOC, "streak": {**doc["streak"], "hours": 0.0}})


def test_json_option_prints_the_hub_file_itself(capsys):
    import json
    assert hub_text.main(["SEA", "--json"], get=lambda s, n: DOC) == 0
    assert json.loads(capsys.readouterr().out) == DOC
    assert hub_text.main(["--json", "SEA", "somewhere"], get=lambda s, n: DOC) == 0


def test_the_usage_line_mentions_the_json_option(capsys):
    assert hub_text.main(["-x"], get=lambda s, n: DOC) == 2
    assert "[--json]" in capsys.readouterr().err


def test_a_lowercase_hub_code_asks_for_the_uppercase_file():
    seen = []
    hub_text.main(["sea"], get=lambda s, n: seen.append(n) or DOC)
    assert seen == ["hubs/SEA.json"]
