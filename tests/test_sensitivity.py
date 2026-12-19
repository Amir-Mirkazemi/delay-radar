import pandas as pd
import pytest

from delay_radar import live_model as lm
from delay_radar import sensitivity as sn
from tests.test_live_model import fake
from tests.test_scenarios import scored


@pytest.fixture(scope="module")
def bundle(tmp_path_factory):
    folder = tmp_path_factory.mktemp("model")
    lm.train_and_save(fake(), folder)
    return lm.load_bundle(folder / "live.joblib")


def test_one_curve_per_input_each_with_its_whole_grid(bundle):
    out = sn.curves(bundle, scored())
    assert [c["key"] for c in out] == [k for k, *_ in sn.INPUTS]
    for c, (_, _, _, grid) in zip(out, sn.INPUTS):
        assert [p["x"] for p in c["points"]] == grid and all(0 <= p["pct"] <= 100 for p in c["points"])


def test_the_curves_do_not_change_the_rows_they_are_given(bundle):
    rows = scored()
    before = rows.copy()
    sn.curves(bundle, rows)
    pd.testing.assert_frame_equal(rows, before)


def test_a_curve_is_flat_for_an_input_the_model_ignores_and_moves_for_one_it_uses(bundle):
    # the stand-in model learned a thunder signal tied to weather; at least one input must move it
    curves = {c["key"]: c for c in sn.curves(bundle, scored())}
    assert max(sn.swing(c) for c in curves.values()) > 0
    flat = {"key": "x", "points": [{"x": 1, "pct": 7.0}, {"x": 2, "pct": 7.0}]}
    assert sn.swing(flat) == 0 and sn.swing({"points": []}) == 0


def test_empty_or_unsuitable_tables_give_no_curves(bundle):
    assert sn.curves(bundle, scored().iloc[0:0]) == []
    assert sn.curves(bundle, scored().drop(columns=["wind_kt"])) == []


def test_a_single_input_can_be_asked_for(bundle):
    out = sn.curves(bundle, scored(), inputs=[("wind_kt", "Wind", "kt", [0, 40])])
    assert len(out) == 1 and len(out[0]["points"]) == 2


def test_every_input_it_sweeps_and_every_what_if_override_is_a_real_model_feature():
    from delay_radar import scenarios
    swept = {key for key, *_ in sn.INPUTS}
    changed = {column for _, _, overrides in scenarios.CASES for column in overrides}
    assert swept <= set(lm.WEATHER) and changed <= set(lm.WEATHER)


def test_each_grid_is_increasing_and_inside_what_a_report_can_say():
    for key, _, _, grid in sn.INPUTS:
        assert grid == sorted(set(grid)) and len(grid) >= 5, key
    limits = {"vis_mi": (0, 10), "wind_kt": (0, 100), "gust_kt": (0, 100), "ceiling_ft": (0, 100000), "temp_f": (-60, 130)}
    for key, _, _, grid in sn.INPUTS:
        assert limits[key][0] <= grid[0] and grid[-1] <= limits[key][1], key
