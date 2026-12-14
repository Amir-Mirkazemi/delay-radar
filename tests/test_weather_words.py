import math

import pytest

from delay_radar import weather_words as ww


@pytest.mark.parametrize("vis,ceil,expected", [
    (10, 30000, "VFR"), (6, 5000, "VFR"), (5, 30000, "MVFR"), (10, 3000, "MVFR"),
    (10, 3001, "VFR"), (2.9, 30000, "IFR"), (10, 999, "IFR"), (3, 1000, "MVFR"),
    (0.9, 30000, "LIFR"), (10, 499, "LIFR"), (0.5, 200, "LIFR")])
def test_flight_category_follows_the_faa_thresholds(vis, ceil, expected):
    assert ww.flight_category(vis, ceil) == expected


def test_flight_category_uses_the_worse_of_visibility_and_ceiling():
    assert ww.flight_category(10, 400) == "LIFR" and ww.flight_category(0.5, 30000) == "LIFR"


def test_flight_category_copes_with_missing_values():
    assert ww.flight_category(None, None) is None and ww.flight_category(math.nan, math.nan) is None
    assert ww.flight_category(None, 800) == "IFR" and ww.flight_category(2, None) == "IFR"
    assert ww.flight_category("n/a", 30000) == "VFR"


def test_drivers_are_empty_on_a_calm_day():
    calm = {"thunder": 0, "ceiling_ft": 30000, "vis_mi": 10, "gust_kt": 0, "wind_kt": 6, "temp_f": 70}
    assert ww.drivers(calm) == []


def test_drivers_list_the_most_disruptive_first_and_stop_at_the_limit():
    storm = {"thunder": 1, "ceiling_ft": 700, "vis_mi": 2, "gust_kt": 35, "wind_kt": 20, "temp_f": 20}
    out = ww.drivers(storm)
    assert out[0] == "Thunderstorms in the area" and len(out) == 3
    assert ww.drivers(storm, limit=5)[-1] == "Freezing temperatures"


def test_drivers_name_the_numbers_people_would_ask_about():
    assert ww.drivers({"ceiling_ft": 800}) == ["Low clouds (800 ft)"]
    assert ww.drivers({"vis_mi": 0.5}) == ["Low visibility (0.5 mi)"]
    assert ww.drivers({"gust_kt": 31, "wind_kt": 18}) == ["Strong wind (31 kt)"]
    assert ww.drivers({"temp_f": 104}) == ["Extreme heat"]


def test_drivers_ignore_missing_or_nan_fields():
    assert ww.drivers({}) == [] and ww.drivers({"ceiling_ft": math.nan, "vis_mi": None}) == []


def test_summary_reads_like_a_sentence_fragment():
    w = {"wind_kt": 8, "gust_kt": 0, "vis_mi": 10, "ceiling_ft": 30000, "temp_f": 71.6}
    assert ww.summary(w) == "Wind 8 kt, visibility 10 mi, clear skies, 72 F"


def test_summary_mentions_gusts_only_when_they_exceed_the_wind_and_rounds_the_ceiling():
    w = {"wind_kt": 12, "gust_kt": 22, "vis_mi": 3.5, "ceiling_ft": 4512, "temp_f": 40}
    assert ww.summary(w) == "Wind 12 kt gusting 22, visibility 3.5 mi, clouds at 4,510 ft, 40 F"


def test_summary_is_empty_when_nothing_is_known():
    assert ww.summary({}) == ""
