import copy

import pytest
import yaml

from delay_radar import config as cf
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




def good():
    return copy.deepcopy(load_config())


def test_the_real_config_has_no_problems():
    assert cf.problems(good()) == []


@pytest.mark.parametrize("edit, text", [
    (lambda c: c.pop("airlines"), "`airlines` must be a non-empty list"),
    (lambda c: c["airlines"][0].pop("hub"), "Delta: missing `hub`"),
    (lambda c: c["airlines"][0].update(bts_code="dl"), "`bts_code` should be 2 capital letters"),
    (lambda c: c["airlines"][1].update(name="Delta"), "`name` 'Delta' is already used by Delta"),
    (lambda c: c.update(delay_threshold_minutes=0), "`delay_threshold_minutes` must be a whole number above 0"),
    (lambda c: c.pop("airports"), "`airports` must list each hub"),
    (lambda c: c["airports"].pop("SEA"), "airport SEA: needs a `city`"),
    (lambda c: c["airports"]["ATL"].update(lat=133.0), "airport ATL: `lat` must be a number from -90 to 90"),
    (lambda c: c["airports"]["ATL"].update(lon="west"), "airport ATL: `lon` must be a number from -180 to 180"),
])
def test_each_mistake_is_named(edit, text):
    cfg = good()
    edit(cfg)
    assert any(text in p for p in cf.problems(cfg)), cf.problems(cfg)


def test_all_the_problems_come_back_at_once():
    cfg = good()
    cfg["airlines"][0]["bts_code"] = "x"
    cfg["airports"].pop("DFW")
    assert len(cf.problems(cfg)) == 2


def test_a_file_that_is_not_a_mapping_is_reported():
    assert cf.problems(["nope"]) == ["config.yaml must be a mapping with an `airlines` list"]


def test_loading_a_bad_file_raises_with_every_problem(tmp_path):
    cfg = good()
    cfg["airlines"][0]["hub"] = "atl"
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(cf.ConfigError, match=r"config.yaml has \d+ problem.*`hub` should be 3 capital letters"):
        load_config(path)
