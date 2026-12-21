from datetime import datetime, timedelta, timezone

from delay_radar import incidents as inc

T0 = datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)


def t(minutes):
    return T0 + timedelta(minutes=minutes)


def test_an_incident_opens_lasts_and_closes(tmp_path):
    p = tmp_path / "i.csv"
    assert inc.update(p, True, [], t(0)) is None and not p.exists()      # healthy and nothing open: nothing written
    assert inc.update(p, False, ["2 gaps between runs"], t(30)) == "opened"
    assert inc.update(p, False, ["2 gaps between runs"], t(60)) is None
    assert inc.update(p, True, [], t(90)) == "closed"
    [row] = inc.recent(p)
    assert row["opened_utc"] == "2026-12-20T06:30:00Z" and row["closed_utc"] == "2026-12-20T07:30:00Z"
    assert row["minutes"] == 60.0 and row["problems"] == ["2 gaps between runs"]


def test_new_problems_during_an_incident_are_added_not_a_second_incident(tmp_path):
    p = tmp_path / "i.csv"
    inc.update(p, False, ["silent hubs: LAS"], t(0))
    inc.update(p, False, ["silent hubs: LAS", "model outputs moved"], t(30))
    inc.update(p, False, ["model outputs moved"], t(60))
    [row] = inc.read(p)
    assert row["problems"] == ["silent hubs: LAS", "model outputs moved"] and row["closed_utc"] is None


def test_a_new_incident_after_a_closed_one_is_a_new_row(tmp_path):
    p = tmp_path / "i.csv"
    inc.update(p, False, ["a"], t(0))
    inc.update(p, True, [], t(30))
    assert inc.update(p, False, ["b"], t(60)) == "opened"
    newest, oldest = inc.recent(p)
    assert newest["problems"] == ["b"] and newest["minutes"] is None and oldest["minutes"] == 30.0


def test_recent_returns_only_the_last_n_newest_first(tmp_path):
    p = tmp_path / "i.csv"
    for i in range(5):
        inc.update(p, False, [f"p{i}"], t(i * 100))
        inc.update(p, True, [], t(i * 100 + 10))
    assert [r["problems"] for r in inc.recent(p, 2)] == [["p4"], ["p3"]]


def test_damaged_rows_and_missing_files_are_harmless(tmp_path):
    p = tmp_path / "i.csv"
    assert inc.read(p) == [] and inc.format_recent(inc.recent(p)) == "No incidents recorded."
    p.write_text("opened_utc,closed_utc,problems\nnope,,x\n2026-12-20T06:00:00Z,,a; b\n")
    assert inc.read(p) == [{"opened_utc": "2026-12-20T06:00:00Z", "closed_utc": None, "problems": ["a", "b"]}]
    assert "still open: a; b" in inc.format_recent(inc.recent(p))


def test_the_default_path_sits_next_to_the_prediction_log(monkeypatch, tmp_path):
    monkeypatch.delenv("DELAY_RADAR_INCIDENTS", raising=False)
    monkeypatch.setenv("DELAY_RADAR_LOG", str(tmp_path / "h" / "log.csv"))
    assert inc.incidents_path() == tmp_path / "h" / "incidents.csv"
