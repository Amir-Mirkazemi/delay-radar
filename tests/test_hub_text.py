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


def test_main_without_a_hub_prints_usage(capsys):
    assert hub_text.main([]) == 2
    assert "Usage" in capsys.readouterr().err


def test_main_reports_a_missing_file_in_one_line(capsys):
    def broken(site, name):
        raise FileNotFoundError(name)

    assert hub_text.main(["ZZZ", "nowhere"], get=broken) == 1
    assert "Could not read hubs/ZZZ.json from nowhere: FileNotFoundError" in capsys.readouterr().err


def test_the_week_line_gives_calmest_and_busiest_hours_on_the_hubs_clock():
    doc = {**DOC, "week": {**DOC["week"], "calmest_hour_utc": 4, "busiest_hour_utc": 20}}
    text = hub_text.render(doc)
    assert "  calmest around 04:00 UTC (8 p.m. local), busiest around 20:00 UTC (noon local)" in text


def test_a_week_without_hours_or_a_bad_date_still_renders():
    assert "calmest" not in hub_text.render(DOC)
    doc = {**DOC, "generated_at_utc": "later", "week": {**DOC["week"], "calmest_hour_utc": 4, "busiest_hour_utc": 20}}
    assert "calmest around 04:00 UTC, busiest around 20:00 UTC" in hub_text.render(doc)
