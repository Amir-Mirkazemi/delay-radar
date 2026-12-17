from datetime import datetime, timedelta, timezone

import pytest

from delay_radar import live_checks as lc

NOW = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)
GOOD = {"temp_f": 55.0, "vis_mi": 10.0, "wind_kt": 8.0, "gust_kt": 0.0, "ceiling_ft": 30000.0,
        "thunder": 0, "obs_utc": "2026-12-16T19:53:00Z"}


def test_a_normal_fresh_report_has_no_problems():
    assert lc.problems(GOOD, NOW) == []


@pytest.mark.parametrize("column,value", [("temp_f", 999.0), ("temp_f", -200.0), ("vis_mi", -1.0),
                                          ("wind_kt", 500.0), ("gust_kt", -3.0), ("ceiling_ft", -10.0)])
def test_impossible_values_are_named(column, value):
    found = lc.problems({**GOOD, column: value}, NOW)
    assert len(found) == 1 and found[0].startswith(column) and "outside" in found[0]


def test_limits_are_inclusive_at_both_ends():
    for column, (lo, hi) in lc.LIMITS.items():
        assert lc.problems({**GOOD, column: lo}, NOW) == []
        assert lc.problems({**GOOD, column: hi}, NOW) == []


def test_missing_values_are_not_a_problem_on_their_own_but_a_blank_report_is():
    assert lc.problems({**GOOD, "gust_kt": None, "ceiling_ft": float("nan")}, NOW) == []
    blank = {**GOOD, "temp_f": None, "vis_mi": float("nan")}
    assert lc.problems(blank, NOW) == ["no temperature or visibility in the report"]


def test_thunder_must_be_zero_or_one():
    assert "thunder flag" in lc.problems({**GOOD, "thunder": 2}, NOW)[0]
    assert lc.problems({**GOOD, "thunder": 1}, NOW) == []


def test_old_reports_are_named_with_their_age():
    old = {**GOOD, "obs_utc": "2026-12-16T15:30:00Z"}
    assert lc.problems(old, NOW) == ["report is 4.5 hours old"]
    edge = {**GOOD, "obs_utc": (NOW - lc.MAX_AGE).strftime("%Y-%m-%dT%H:%M:%SZ")}
    assert lc.problems(edge, NOW) == []                      # exactly three hours old is still allowed


def test_future_dated_reports_are_a_problem_but_a_little_clock_skew_is_not():
    assert lc.problems({**GOOD, "obs_utc": "2026-12-16T20:10:00Z"}, NOW) == []
    assert lc.problems({**GOOD, "obs_utc": "2026-12-16T21:00:00Z"}, NOW) == ["report is dated in the future"]


def test_no_report_time_means_age_is_not_checked():
    assert lc.problems({k: v for k, v in GOOD.items() if k != "obs_utc"}, NOW) == []
    assert lc.problems({**GOOD, "obs_utc": "not a time"}, NOW) == []


def test_parse_time_accepts_strings_and_datetimes():
    assert lc.parse_time("2026-12-16T19:53:00Z") == datetime(2026, 12, 16, 19, 53, tzinfo=timezone.utc)
    assert lc.parse_time(datetime(2026, 12, 16, 19, 53)) == datetime(2026, 12, 16, 19, 53, tzinfo=timezone.utc)
    assert lc.parse_time(12345) is None and lc.parse_time(None) is None


def test_split_keeps_good_hubs_and_says_why_the_others_were_left_out():
    weather = {"ATL": GOOD, "SEA": {**GOOD, "temp_f": 999.0},
               "LAS": {**GOOD, "obs_utc": (NOW - timedelta(hours=9)).strftime("%Y-%m-%dT%H:%M:%SZ")}}
    good, bad = lc.split(weather, NOW)
    assert list(good) == ["ATL"] and set(bad) == {"SEA", "LAS"}
    assert "temp_f" in bad["SEA"][0] and "9.0 hours old" in bad["LAS"][0]
