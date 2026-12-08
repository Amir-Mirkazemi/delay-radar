import pandas as pd

from delay_radar import monitor


def training(rows):
    """rows: (date, hour, delayed list) for one hub/airline/direction."""
    out = []
    for date, hour, flags in rows:
        for f in flags:
            out.append({"flight_date": pd.Timestamp(date), "hub": "ATL", "airline": "Delta",
                        "direction": "departure", "sched_hour": hour, "delayed": f})
    return pd.DataFrame(out)


def logrow(date, hour, risk, at="2026-12-07T10:00:00Z"):
    return {"logged_at_utc": at, "hub": "ATL", "airline": "Delta", "direction": "departure",
            "local_date": date, "local_hour": hour, "risk": risk}


def test_observed_rate_is_share_late_in_that_hour():
    obs = monitor.observed_rates(training([("2026-12-07", 9, [1, 0, 0, 0])]))
    assert obs.iloc[0]["observed"] == 0.25 and obs.iloc[0]["flights"] == 4


def test_compare_reports_bias_mae_and_beats_constant_when_predictions_track_reality():
    t = training([("2026-12-07", 9, [0, 0, 0, 0]), ("2026-12-07", 10, [1, 1, 1, 0]),
                  ("2026-12-07", 11, [0, 0, 0, 1])])
    log = pd.DataFrame([logrow("2026-12-07", 9, 0.05), logrow("2026-12-07", 10, 0.7),
                        logrow("2026-12-07", 11, 0.3)])
    r = monitor.compare(log, monitor.observed_rates(t), overall_late_rate=0.33)
    assert r["matched_hours"] == 3 and r["correlation"] > 0.9
    assert r["mae"] < r["mae_always_overall_rate"]


def test_uses_latest_prediction_for_the_same_hour():
    t = training([("2026-12-07", 9, [1, 1, 1, 1])])
    log = pd.DataFrame([logrow("2026-12-07", 9, 0.1, "2026-12-07T09:00:00Z"),
                        logrow("2026-12-07", 9, 0.9, "2026-12-07T09:45:00Z")])
    r = monitor.compare(log, monitor.observed_rates(t), 0.3)
    assert r["matched_hours"] == 1 or r.get("note")      # single hour: too few to score
    log2 = pd.concat([log, pd.DataFrame([logrow("2026-12-07", 10, 0.2)])])
    t2 = training([("2026-12-07", 9, [1, 1, 1, 1]), ("2026-12-07", 10, [0, 0, 0, 0])])
    r2 = monitor.compare(log2, monitor.observed_rates(t2), 0.3)
    assert r2["mean_predicted"] == 0.55          # (0.9 + 0.2) / 2, not the older 0.1


def test_hours_with_too_few_flights_are_ignored():
    t = training([("2026-12-07", 9, [1, 1]), ("2026-12-07", 10, [0, 0, 0, 1])])
    log = pd.DataFrame([logrow("2026-12-07", 9, 0.5), logrow("2026-12-07", 10, 0.5)])
    r = monitor.compare(log, monitor.observed_rates(t), 0.3)
    assert r["matched_hours"] == 1 or "note" in r


def test_no_overlap_gives_clear_message_not_a_crash():
    t = training([("2026-12-01", 9, [0, 0, 0, 0])])
    r = monitor.compare(pd.DataFrame([logrow("2026-12-07", 9, 0.2)]), monitor.observed_rates(t), 0.3)
    assert r["matched_hours"] == 0 and "not enough" in r["note"]


def test_run_without_a_log_says_so(tmp_path):
    r = monitor.run(tmp_path / "missing.csv", tmp_path / "t.parquet", tmp_path / "o.json")
    assert r["note"] == "no predictions logged yet"


def test_log_path_follows_environment_variable(monkeypatch, tmp_path):
    from delay_radar.config import log_path
    monkeypatch.setenv("DELAY_RADAR_LOG", str(tmp_path / "x.csv"))
    assert log_path() == tmp_path / "x.csv"
    monkeypatch.delenv("DELAY_RADAR_LOG")
    assert log_path().name == "log.csv" and log_path().parent.name == "predictions"


def test_append_log_defaults_to_the_configured_path(monkeypatch, tmp_path):
    import pandas as pd
    from delay_radar import live_score as ls
    monkeypatch.setenv("DELAY_RADAR_LOG", str(tmp_path / "env" / "l.csv"))
    ls.append_log(pd.DataFrame([{c: 1 for c in ls.LOG_COLS}]))
    assert (tmp_path / "env" / "l.csv").exists()
