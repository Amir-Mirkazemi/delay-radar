import pandas as pd

from delay_radar import slo

NOW = pd.Timestamp("2026-12-20 12:10", tz="UTC")


def log_of(times):
    return pd.DataFrame({"logged_at_utc": pd.to_datetime(times, utc=True)})


def every_30(start, end):
    return list(pd.date_range(start, end, freq="30min", tz="UTC") + pd.Timedelta(minutes=7))


def test_a_log_with_every_slot_met_the_objective():
    m = slo.measure(log_of(every_30("2026-12-13 12:00", "2026-12-20 11:30")), NOW)
    assert m["coverage_pct"] == 100.0 and m["longest_gap_hours"] <= 0.6 and m["met"] is True


def test_the_slot_in_progress_is_not_a_miss():
    # no run yet in the 12:00 slot at 12:10 (the next run is due at 12:07..12:37), but earlier ones are all there
    m = slo.measure(log_of(every_30("2026-12-13 12:00", "2026-12-20 11:30")), NOW)
    assert m["expected_slots"] == m["covered_slots"]


def test_a_five_hour_hole_breaks_the_objective_even_with_good_coverage():
    times = [t for t in every_30("2026-12-13 12:00", "2026-12-20 11:30")
             if not (pd.Timestamp("2026-12-17 02:00", tz="UTC") <= t < pd.Timestamp("2026-12-17 07:00", tz="UTC"))]
    m = slo.measure(log_of(times), NOW)
    assert m["coverage_pct"] > 95.0 and m["longest_gap_hours"] >= 5.0 and m["met"] is False


def test_low_coverage_breaks_it_too():
    times = every_30("2026-12-13 12:00", "2026-12-20 11:30")[::3]           # every third run only
    m = slo.measure(log_of(times), NOW)
    assert m["coverage_pct"] < 40 and m["met"] is False


def test_a_young_log_is_judged_from_its_first_run():
    m = slo.measure(log_of(every_30("2026-12-20 06:00", "2026-12-20 11:30")), NOW)
    assert m["coverage_pct"] == 100.0 and m["expected_slots"] < 14 and m["met"] is True


def test_the_current_silence_counts_as_a_gap():
    m = slo.measure(log_of(every_30("2026-12-13 12:00", "2026-12-19 22:00")), NOW)      # nothing for 13 hours
    assert m["longest_gap_hours"] >= 13 and m["met"] is False


def test_an_empty_log_cannot_be_measured_and_reads_in_words():
    m = slo.measure(log_of([]), NOW)
    assert m["coverage_pct"] is None and m["met"] is False
    assert slo.format_report(m) == "Not enough log yet to measure."


def test_the_report_states_the_numbers_and_the_verdict():
    text = slo.format_report(slo.measure(log_of(every_30("2026-12-13 12:00", "2026-12-20 11:30")), NOW))
    assert "100.0%" in text and "target 95%" in text and "limit 3 h" in text and text.endswith("Objective met.")


def write(path, times):
    rows = [t.strftime("%Y-%m-%dT%H:%M:%S+00:00") for t in times]
    pd.DataFrame({"logged_at_utc": rows, "hub": "ATL", "airline": "Delta", "direction": "departure", "risk": 0.2}).to_csv(path, index=False)


def test_the_command_exits_zero_when_met_and_one_when_not(tmp_path, capsys):
    good, bad = tmp_path / "good.csv", tmp_path / "bad.csv"
    write(good, every_30("2026-12-13 12:00", "2026-12-20 11:30"))
    write(bad, every_30("2026-12-13 12:00", "2026-12-20 11:30")[::4])
    assert slo.main([str(good)], NOW) == 0 and "Objective met." in capsys.readouterr().out
    assert slo.main([str(bad)], NOW) == 1 and "Objective NOT met." in capsys.readouterr().out
    assert slo.main([str(tmp_path / "missing.csv")], NOW) == 0            # nothing to measure is not a failure
    assert "Not enough log" in capsys.readouterr().out
