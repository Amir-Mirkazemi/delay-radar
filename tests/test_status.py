import json
from datetime import datetime, timezone

from delay_radar import status

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
GOOD = {"generated_at_utc": "2026-12-20 11:45", "ok": True, "problems": [],
        "slo": {"window_days": 7, "expected_slots": 336, "covered_slots": 330, "coverage_pct": 98.2,
                "longest_gap_hours": 1.5, "met": True},
        "sources": [{"source": "weather", "checks": 336, "ok": 334, "uptime_pct": 99.4, "slowest_seconds": 31.0,
                     "last_failure_utc": "2026-12-20T08:05:30Z"}],
        "incidents": [{"opened_utc": "2026-12-19T22:00:00Z", "closed_utc": "2026-12-19T23:00:00Z", "minutes": 60.0, "problems": ["a"]}]}


def test_a_healthy_fresh_page_reads_in_a_few_lines_and_exits_zero():
    text, ok = status.report(GOOD, None, NOW)
    assert ok is True and text.splitlines()[0] == "Page built 2026-12-20 11:45 UTC, 15 minutes ago"
    assert "Data: healthy" in text and "98.2% of slots, longest gap 1.5 h, met" in text
    assert "Feed weather: 99.4% of 336 calls worked, last failure 2026-12-20T08:05 UTC" in text
    assert "Last incident: 2026-12-19T22:00 UTC, 60 minutes" in text


def test_problems_and_open_incidents_are_listed_and_fail_the_exit_code():
    sick = {**GOOD, "ok": False, "problems": ["silent hubs: LAS"],
            "incidents": [{"opened_utc": "2026-12-20T10:00:00Z", "closed_utc": None, "minutes": None, "problems": ["silent hubs: LAS"]}]}
    text, ok = status.report(sick, None, NOW)
    assert ok is False and "Data: needs a look" in text and "  - silent hubs: LAS" in text
    assert "Incident open since 2026-12-20T10:00 UTC: silent hubs: LAS" in text


def test_an_old_page_is_called_stale_even_when_the_data_is_healthy():
    text, ok = status.report({**GOOD, "generated_at_utc": "2026-12-20 04:00"}, None, NOW)
    assert ok is False and "(STALE)" in text.splitlines()[0]


def test_status_json_gives_the_build_time_when_present():
    text, _ = status.report(GOOD, {"generated_at_utc": "2026-12-20 11:55"}, NOW)
    assert text.startswith("Page built 2026-12-20 11:55 UTC, 5 minutes ago")


def test_an_older_page_without_the_new_keys_still_reports():
    text, ok = status.report({"generated_at_utc": "2026-12-20 11:50", "ok": True, "problems": []}, None, NOW)
    assert ok is True and "Feed" not in text and "Freshness objective" not in text


def test_the_command_reads_a_folder_and_says_when_it_cannot(tmp_path, capsys):
    (tmp_path / "quality.json").write_text(json.dumps(GOOD))
    assert status.main([str(tmp_path)], NOW) == 0 and "Data: healthy" in capsys.readouterr().out
    assert status.main([str(tmp_path / "nowhere")], NOW) == 1 and "Cannot read" in capsys.readouterr().out
