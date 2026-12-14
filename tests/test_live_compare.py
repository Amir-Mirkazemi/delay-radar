import json
import math

import numpy as np
import pytest

from delay_radar import live_compare as lc
from delay_radar import live_features as lf
from tests.test_live_model import fake

A = {"auc": 0.725, "brier": 0.1731, "accuracy": 0.747}


def b(auc=0.735, brier=0.1725, acc=0.75):
    return {"auc": auc, "brier": brier, "accuracy": acc}


def test_a_clear_gain_with_a_range_above_zero_is_recommended():
    ok, why = lc.recommend(A, b(), (0.004, 0.016))
    assert ok and "0.7250 -> 0.7350" in why


def test_a_gain_below_the_margin_is_not_worth_changing_the_model_for():
    ok, why = lc.recommend(A, b(auc=0.7265), (0.0001, 0.003))
    assert not ok and "below" in why


def test_a_gain_whose_range_touches_zero_could_be_noise():
    ok, why = lc.recommend(A, b(), (-0.001, 0.02))
    assert not ok and "not clearly above zero" in why


def test_worse_probabilities_block_a_better_auc():
    ok, why = lc.recommend(A, b(brier=0.1731 + 0.002), (0.004, 0.016))
    assert not ok and "Brier" in why


def test_a_loss_is_never_recommended_and_the_margin_edge_is_inclusive():
    assert not lc.recommend(A, b(auc=0.70), (-0.03, -0.01))[0]
    assert lc.recommend(A, b(auc=0.725 + lc.MIN_AUC_GAIN + 1e-9), (0.001, 0.01))[0]


def test_bootstrap_range_is_ordered_and_reproducible():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 3000)
    pa = np.clip(y * 0.2 + rng.random(3000) * 0.8, 0, 1)
    pb = np.clip(y * 0.4 + rng.random(3000) * 0.6, 0, 1)
    r1, r2 = lc.bootstrap_gain(y, pa, pb, 30), lc.bootstrap_gain(y, pa, pb, 30)
    assert r1 == r2 and r1[0] <= r1[1] and r1[0] > 0           # B is genuinely better here


def test_bootstrap_of_identical_models_straddles_zero():
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 3000)
    p = rng.random(3000)
    lo, hi = lc.bootstrap_gain(y, p, p, 20)
    assert lo == 0 == hi


def test_compare_trains_both_sets_on_the_same_split_and_reports_a_verdict():
    r = lc.compare(fake(5000), n_boot=10)
    assert r["n_train"] + r["n_test"] == 5000 and r["new_features"] == lf.NEW
    assert set(r["shipped"]) == {"auc", "brier", "accuracy"} == set(r["with_new_features"])
    assert math.isclose(r["auc_gain"], r["with_new_features"]["auc"] - r["shipped"]["auc"])
    assert isinstance(r["recommend"], bool) and r["reason"]
    assert r["shipped"]["auc"] > 0.6                      # both models learn the planted signal


def test_new_features_do_not_help_when_the_signal_is_already_in_the_old_ones():
    r = lc.compare(fake(6000, seed=3), n_boot=10)         # the planted signal is thunder, already a feature
    assert abs(r["auc_gain"]) < 0.03


def test_run_writes_json_that_can_be_read_back_and_never_touches_the_shipped_model(tmp_path):
    r = lc.run(fake(4000), tmp_path, n_boot=5)
    saved = json.loads((tmp_path / "live_compare.json").read_text())
    assert saved["recommend"] == r["recommend"] and saved["new_features"] == lf.NEW
    assert [p.name for p in tmp_path.iterdir()] == ["live_compare.json"]


def test_predict_returns_probabilities_for_every_test_row():
    d = lf.add(fake(3000))
    p = lc.predict(d.iloc[:2000], d.iloc[2000:], lc.lm.FEATURES)
    assert p.shape == (1000,) and ((0 <= p) & (p <= 1)).all()


@pytest.mark.parametrize("name", ["MIN_AUC_GAIN", "MAX_BRIER_WORSE"])
def test_margins_are_small_positive_numbers(name):
    assert 0 < getattr(lc, name) < 0.01
