from delay_radar.config import load_config
from delay_radar.ingest import iem

FIELDS = {"name", "bts_code", "callsign_prefix", "hub"}


def airlines():
    return load_config()["airlines"]


def test_every_airline_has_all_the_fields_the_pipeline_reads():
    for a in airlines():
        assert FIELDS <= set(a), a


def test_names_carrier_codes_and_callsign_prefixes_are_unique():
    for key in ("name", "bts_code", "callsign_prefix"):
        values = [a[key] for a in airlines()]
        assert len(values) == len(set(values)), key


def test_carrier_codes_and_prefixes_have_the_expected_shape():
    for a in airlines():
        assert len(a["bts_code"]) == 2 and a["bts_code"].isupper()
        assert len(a["callsign_prefix"]) == 3 and a["callsign_prefix"].isupper()
        assert len(a["hub"]) == 3 and a["hub"].isupper()


def test_every_hub_has_a_time_zone_for_weather_and_live_scoring():
    for a in airlines():
        assert a["hub"] in iem.HUB_TZ, f'add {a["hub"]} to HUB_TZ in ingest/iem.py'


def test_every_hub_has_a_city_and_coordinates_inside_the_united_states():
    airports = load_config()["airports"]
    for a in airlines():
        info = airports[a["hub"]]
        assert info["city"]
        assert 24 <= info["lat"] <= 50 and -125 <= info["lon"] <= -66, a["hub"]


def test_there_are_no_airports_listed_that_no_airline_uses():
    assert set(load_config()["airports"]) == {a["hub"] for a in airlines()}
