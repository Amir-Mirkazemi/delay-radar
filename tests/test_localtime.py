from datetime import date

import pytest

from delay_radar import localtime as lt
from delay_radar.ingest.iem import HUB_TZ


def test_the_same_utc_hour_moves_with_daylight_saving():
    assert lt.local_hour(4, "SEA", date(2026, 1, 15)) == 20          # PST, UTC-8
    assert lt.local_hour(4, "SEA", date(2026, 7, 15)) == 21          # PDT, UTC-7
    assert lt.local_hour(4, "ATL", date(2026, 1, 15)) == 23          # EST, UTC-5, the day before
    assert lt.local_hour(4, "DFW", date(2026, 7, 15)) == 23          # CDT, UTC-5


def test_an_unknown_hub_has_no_local_time():
    assert lt.local_hour(4, "ZZZ", date(2026, 1, 1)) is None
    assert lt.local_clock(4, "ZZZ", date(2026, 1, 1)) is None


@pytest.mark.parametrize("hour,words", [(0, "midnight"), (1, "1 a.m."), (11, "11 a.m."), (12, "noon"),
                                        (13, "1 p.m."), (23, "11 p.m.")])
def test_clock_words(hour, words):
    assert lt.clock(hour) == words


def test_every_known_hub_gives_an_hour_for_every_utc_hour():
    for hub in HUB_TZ:
        hours = {lt.local_hour(h, hub, date(2026, 12, 28)) for h in range(24)}
        assert hours == set(range(24))                              # a shift of whole hours: a permutation


def test_an_hour_of_24_wraps_to_midnight_utc():
    assert lt.local_hour(24, "LAS", date(2026, 1, 15)) == lt.local_hour(0, "LAS", date(2026, 1, 15))


def test_local_time_is_whole_hours_behind_utc_all_year_for_every_hub():
    import random
    from datetime import timedelta
    rnd = random.Random(3)
    for _ in range(300):
        hub = rnd.choice(sorted(HUB_TZ))
        day = date(2026, 1, 1) + timedelta(days=rnd.randrange(365))
        h = rnd.randrange(24)
        lag = (h - lt.local_hour(h, hub, day)) % 24
        assert 4 <= lag <= 8, (hub, day, h, lag)          # US Eastern to Pacific, standard or daylight time


def test_the_two_clock_changes_are_visible_in_march_and_november():
    assert lt.local_hour(12, "SEA", date(2026, 3, 7)) == 4        # still PST
    assert lt.local_hour(12, "SEA", date(2026, 3, 9)) == 5        # PDT began on Sunday 8 March
    assert lt.local_hour(12, "ATL", date(2026, 10, 31)) == 8      # EDT
    assert lt.local_hour(12, "ATL", date(2026, 11, 2)) == 7       # EST began on Sunday 1 November


def test_local_hour_agrees_with_an_independent_offset_table():
    offsets = {"ATL": (-5, -4), "DFW": (-6, -5), "IAH": (-6, -5), "LAS": (-8, -7), "SEA": (-8, -7)}   # standard, daylight
    for hub, (std, dst) in offsets.items():
        assert lt.local_hour(12, hub, date(2026, 1, 20)) == (12 + std) % 24
        assert lt.local_hour(12, hub, date(2026, 7, 20)) == (12 + dst) % 24


def test_zone_names_change_with_daylight_saving_and_the_label_joins_clock_and_zone():
    assert lt.zone_name(4, "SEA", date(2026, 1, 15)) == "PST" and lt.zone_name(4, "SEA", date(2026, 7, 15)) == "PDT"
    assert lt.zone_name(4, "ATL", date(2026, 1, 15)) == "EST" and lt.zone_name(4, "DFW", date(2026, 7, 15)) == "CDT"
    assert lt.local_label(4, "SEA", date(2026, 1, 15)) == "8 p.m. PST"
    assert lt.local_label(20, "SEA", date(2026, 1, 15)) == "noon PST"
    assert lt.zone_name(4, "ZZZ", date(2026, 1, 1)) is None and lt.local_label(4, "ZZZ", date(2026, 1, 1)) is None


def test_the_zone_name_flips_on_the_day_of_the_clock_change():
    assert lt.zone_name(12, "SEA", date(2026, 3, 8)) == "PDT"      # 10:00 UTC onward is already daylight time
    assert lt.zone_name(12, "SEA", date(2026, 3, 7)) == "PST"


def test_zone_names_follow_daylight_saving_for_a_west_and_an_east_hub():
    assert lt.zone_name(4, "SEA", date(2026, 1, 15)) == "PST" and lt.zone_name(4, "SEA", date(2026, 7, 15)) == "PDT"
    assert lt.zone_name(4, "ATL", date(2026, 1, 15)) == "EST" and lt.zone_name(4, "ATL", date(2026, 7, 15)) == "EDT"


def test_the_label_joins_the_clock_and_the_zone_and_is_none_for_an_unknown_hub():
    assert lt.local_label(4, "SEA", date(2026, 1, 15)) == "8 p.m. PST"
    assert lt.local_label(8, "SEA", date(2026, 1, 15)) == "midnight PST"
    assert lt.local_label(4, "ZZZ", date(2026, 1, 15)) is None and lt.zone_name(4, "ZZZ", date(2026, 1, 15)) is None


def test_the_label_is_stable_across_the_spring_forward_day():
    before = lt.local_label(10, "DFW", date(2026, 3, 7))
    after = lt.local_label(10, "DFW", date(2026, 3, 9))
    assert before.endswith("CST") and after.endswith("CDT") and before != after
