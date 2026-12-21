from datetime import datetime, timedelta, timezone

import pytest

from delay_radar import sources as src

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


def at(**kw):
    return NOW - timedelta(**kw)


def test_a_call_is_recorded_with_its_outcome(tmp_path):
    p = tmp_path / "s.csv"
    assert src.timed(p, "weather", lambda x: x * 2, 21) == 42
    rows = src.read(p)
    assert len(rows) == 1 and rows[0]["source"] == "weather" and rows[0]["ok"] is True and rows[0]["error"] == ""


def test_a_failed_call_is_recorded_and_the_original_error_still_raised(tmp_path):
    p = tmp_path / "s.csv"

    def boom():
        raise RuntimeError("504 Server Error:\nGateway Time-out " + "x" * 400)
    with pytest.raises(RuntimeError, match="504"):
        src.timed(p, "weather", boom)
    row = src.read(p)[0]
    assert row["ok"] is False and row["error"].startswith("RuntimeError: 504 Server Error: Gateway")
    assert "\n" not in row["error"] and len(row["error"]) <= 120


def test_a_log_that_cannot_be_written_never_hides_the_result(tmp_path):
    blocked = tmp_path / "is-a-folder"
    blocked.mkdir()
    assert src.timed(blocked, "faa", lambda: "fine") == "fine"
    with pytest.raises(ValueError):
        src.timed(blocked, "faa", lambda: (_ for _ in ()).throw(ValueError("real")))


def test_the_summary_counts_the_last_week_per_source(tmp_path):
    p = tmp_path / "s.csv"
    for ok, when in [(1, at(hours=1)), (1, at(hours=2)), (0, at(hours=3)), (1, at(days=9))]:
        src.record(p, "weather", bool(ok), 1.5, "" if ok else "down", now=when)
    src.record(p, "faa", True, 0.4, now=at(hours=1))
    out = {s["source"]: s for s in src.summary(src.read(p), NOW)}
    assert out["weather"]["checks"] == 3 and out["weather"]["ok"] == 2 and out["weather"]["uptime_pct"] == 66.7
    assert out["weather"]["last_failure_utc"] == at(hours=3).strftime(src.STAMP)
    assert out["faa"]["uptime_pct"] == 100.0 and out["faa"]["last_failure_utc"] is None


def test_damaged_rows_are_skipped_and_a_missing_file_is_empty(tmp_path):
    p = tmp_path / "s.csv"
    assert src.read(p) == []
    p.write_text("logged_at_utc,source,ok,seconds,error\nnot-a-time,weather,1,1.0,\n"
                 "2026-12-20T10:00:00Z,weather,1,abc,\n2026-12-20T10:00:00Z,weather,1,1.0,\n")
    assert len(src.read(p)) == 1


def test_trim_drops_only_old_rows(tmp_path):
    p = tmp_path / "s.csv"
    src.record(p, "weather", True, 1, now=at(days=40))
    src.record(p, "weather", True, 1, now=at(days=1))
    assert src.trim(p, NOW) == 1 and len(src.read(p)) == 1 and src.trim(p, NOW) == 0


def test_the_text_summary_names_each_source():
    assert "No source checks" in src.format_summary([])
    text = src.format_summary([{"source": "weather", "checks": 3, "ok": 2, "uptime_pct": 66.7,
                                "slowest_seconds": 1.5, "last_failure_utc": "2026-12-20T09:00:00Z"}])
    assert "weather" in text and "66.7%" in text and "last failure 2026-12-20T09:00:00Z" in text


def test_the_default_path_sits_next_to_the_prediction_log(monkeypatch, tmp_path):
    monkeypatch.delenv("DELAY_RADAR_SOURCES", raising=False)
    monkeypatch.setenv("DELAY_RADAR_LOG", str(tmp_path / "history" / "log.csv"))
    assert src.sources_path() == tmp_path / "history" / "sources.csv"


def test_the_command_line_summarises_and_trims(tmp_path, capsys):
    p = tmp_path / "s.csv"
    src.record(p, "weather", True, 1.0, now=at(days=45))
    src.record(p, "weather", True, 1.0)
    assert src.main(["trim", str(p)]) == 0 and "Dropped 1 row" in capsys.readouterr().out
    assert src.main([str(p)]) == 0 and "weather" in capsys.readouterr().out


def test_rows_with_an_unknown_flag_a_negative_time_or_no_source_are_skipped(tmp_path):
    p = tmp_path / "s.csv"
    p.write_text("logged_at_utc,source,ok,seconds,error\n"
                 "2026-12-20T10:00:00Z,weather,2,1.0,\n2026-12-20T10:00:00Z,weather,1,-1,\n"
                 "2026-12-20T10:00:00Z, ,1,1.0,\n2026-12-20T10:00:00Z, Weather ,0,1.0,x\n")
    assert [(r["source"], r["ok"]) for r in src.read(p)] == [("weather", False)]
