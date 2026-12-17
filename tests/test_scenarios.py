import pandas as pd
import pytest

from delay_radar import live_model as lm
from delay_radar import scenarios as sc
from tests.test_live_model import fake


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    folder = tmp_path_factory.mktemp("model")
    lm.train_and_save(fake(), folder)
    return lm.load_bundle(folder / "live.joblib")


def scored(hubs=("ATL", "SEA"), thunder=0):
    rows = []
    for i, hub in enumerate(hubs):
        for direction in ("departure", "arrival"):
            rows.append({"hub": hub, "airline": "Delta", "direction": direction, "month": 12,
                         "day_of_week": 2, "sched_hour": 14, "temp_f": 50.0, "vis_mi": 10.0,
                         "wind_kt": 6.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": thunder,
                         "risk": 0.1 + 0.05 * i})
    return pd.DataFrame(rows)


def test_one_entry_per_hub_in_table_order_with_every_case(bundle):
    out = sc.for_scored(bundle, scored(("SEA", "ATL")))
    assert [e["hub"] for e in out] == ["SEA", "ATL"]
    assert [c["key"] for c in out[0]["cases"]] == [k for k, _, _ in sc.CASES]


def test_now_matches_the_worst_current_reading(bundle):
    out = sc.for_scored(bundle, scored(("ATL",)))
    assert out[0]["now_pct"] == 10 and out[0]["now_level"] == "Low"


def test_a_thunderstorm_scores_higher_than_clear_skies(bundle):
    # the stand-in model was trained on a planted thunder signal, so the scenarios must show it
    cases = {c["key"]: c for c in sc.for_scored(bundle, scored(("ATL",)))[0]["cases"]}
    assert cases["storm"]["pct"] > cases["clear"]["pct"] + 20
    assert cases["storm"]["change"] == cases["storm"]["pct"] - 10


def test_every_case_has_a_whole_percent_and_a_band_that_matches_it(bundle):
    for entry in sc.for_scored(bundle, scored()):
        for c in entry["cases"]:
            assert 0 <= c["pct"] <= 100 and isinstance(c["pct"], int)
            assert c["level"] == ("Low" if c["pct"] < 15 else "Moderate" if c["pct"] < 30 else "High")


def test_the_input_table_is_not_changed(bundle):
    frame = scored()
    before = frame.copy()
    sc.for_scored(bundle, frame)
    pd.testing.assert_frame_equal(frame, before)


def test_empty_table_or_missing_columns_gives_nothing(bundle):
    assert sc.for_scored(bundle, scored().iloc[0:0]) == []
    assert sc.for_scored(bundle, scored().drop(columns=["gust_kt"])) == []
    assert sc.for_scored(bundle, pd.DataFrame({"hub": ["ATL"], "risk": [0.2]})) == []


def test_missing_weather_values_do_not_break_the_cases(bundle):
    frame = scored(("ATL",))
    frame["temp_f"] = float("nan")
    frame["vis_mi"] = float("nan")
    assert len(sc.for_scored(bundle, frame)[0]["cases"]) == len(sc.CASES)


def test_hub_frame_has_one_row_per_airline_and_direction_at_that_hub(bundle):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}, {"name": "Delta", "hub": "SEA"}]}
    frame = sc.hub_frame(bundle, cfg, "ATL", 8, pd.Timestamp("2026-12-16 08:00"))
    assert set(frame["hub"]) == {"ATL"} and len(frame) == 2
    assert set(frame["sched_hour"]) == {8} and set(frame["day_of_week"]) == {2}   # a Wednesday
    assert frame["risk"].between(0, 1).all()


def test_text_table_has_a_header_and_one_line_per_hub(bundle):
    entries = sc.for_scored(bundle, scored())
    lines = sc.as_text(entries).splitlines()
    assert len(lines) == 1 + len(entries) and "Thunderstorm" in lines[0]
    assert sc.as_text([]) == "No scores to show."


def test_command_line_rejects_unknown_hubs_and_bad_hours():
    with pytest.raises(SystemExit, match="Unknown hub: ZZZ"):
        sc.main(["ZZZ"])
    with pytest.raises(SystemExit, match="between 0 and 23"):
        sc.main(["ATL", "--hour", "25"])
