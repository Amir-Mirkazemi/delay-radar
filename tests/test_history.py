from datetime import timedelta

import pandas as pd

from delay_radar import history as h

NOW = h.utc(2026, 12, 12, 20, 0)
HEADER = "logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program\n"


def write_log(tmp_path, rows):
    p = tmp_path / "log.csv"
    p.write_text(HEADER + "".join(rows))
    return p


def row(t, hub="ATL", airline="Delta", direction="departure", risk=0.12):
    return f"{t},{hub},{airline},{direction},2026-12-12,15,{risk},False\n"


def test_missing_or_empty_log_gives_an_empty_history(tmp_path):
    assert h.series(h.load(tmp_path / "nope.csv"), NOW) == {}
    (tmp_path / "empty.csv").write_text("")
    assert h.series(h.load(tmp_path / "empty.csv"), NOW) == {}
    assert h.series(h.load(write_log(tmp_path, [])), NOW) == {}


def test_a_log_with_the_wrong_columns_is_ignored(tmp_path):
    p = tmp_path / "other.csv"
    p.write_text("a,b\n1,2\n")
    assert h.load(p).empty


def test_bad_rows_are_dropped_and_good_rows_kept(tmp_path):
    p = write_log(tmp_path, [row("2026-12-12T19:00:00Z"),
                             row("not a time"),
                             row("2026-12-12T19:10:00Z", risk="abc"),
                             row("2026-12-12T19:20:00Z", risk=1.5),
                             row("2026-12-12T19:30:00Z", direction="sideways")])
    log = h.load(p)
    assert len(log) == 1 and log["risk"].iloc[0] == 0.12


def test_series_is_sorted_rounded_and_grouped_by_hub_airline_direction(tmp_path):
    p = write_log(tmp_path, [row("2026-12-12T19:30:00Z", risk=0.2049),
                             row("2026-12-12T19:00:00Z", risk=0.1251),
                             row("2026-12-12T19:00:00Z", hub="SEA", airline="Alaska", risk=0.3)])
    s = h.series(h.load(p), NOW)
    assert list(s) == [("ATL", "Delta", "departure"), ("SEA", "Alaska", "departure")]
    assert [pct for _, pct in s[("ATL", "Delta", "departure")]] == [13, 20]
    times = [t for t, _ in s[("ATL", "Delta", "departure")]]
    assert times == sorted(times)


def test_only_the_last_24_hours_and_nothing_from_the_future(tmp_path):
    p = write_log(tmp_path, [row((NOW - timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%SZ")),
                             row((NOW - timedelta(hours=23)).strftime("%Y-%m-%dT%H:%M:%SZ")),
                             row((NOW + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"))])
    pts = h.series(h.load(p), NOW)[("ATL", "Delta", "departure")]
    assert len(pts) == 1


def test_a_reading_logged_twice_at_the_same_time_counts_once(tmp_path):
    p = write_log(tmp_path, [row("2026-12-12T19:00:00Z", risk=0.1), row("2026-12-12T19:00:00Z", risk=0.3)])
    assert [pct for _, pct in h.series(h.load(p), NOW)[("ATL", "Delta", "departure")]] == [30]


def test_window_can_be_shorter(tmp_path):
    p = write_log(tmp_path, [row("2026-12-12T10:00:00Z"), row("2026-12-12T19:00:00Z")])
    assert len(h.series(h.load(p), NOW, hours=3)[("ATL", "Delta", "departure")]) == 1
    assert len(h.series(h.load(p), NOW, hours=24)[("ATL", "Delta", "departure")]) == 2


def test_load_returns_timezone_aware_times(tmp_path):
    log = h.load(write_log(tmp_path, [row("2026-12-12T19:00:00Z")]))
    assert isinstance(log["logged_at_utc"].iloc[0], pd.Timestamp) and log["logged_at_utc"].iloc[0].tzinfo is not None
