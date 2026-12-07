import numpy as np
import pandas as pd
from delay_radar import tune
from delay_radar.train_baseline import NUM
from tests.test_train_baseline import fake


def test_split3_is_ordered_and_disjoint():
    tr, va, te = tune.split3(fake(), days=20)
    assert tr.flight_date.max() < va.flight_date.min() <= va.flight_date.max() < te.flight_date.min()
    assert len(tr) + len(va) + len(te) == len(fake())


def test_best_threshold_finds_the_separating_point():
    rng = np.random.default_rng(0)
    p = rng.random(5000)
    y = (p > 0.7).astype(int)   # labels flip at 0.7
    assert abs(tune.best_threshold(y, p) - 0.7) <= 0.04


def test_search_runs_and_ranks_by_val_auc():
    tr, va, _ = tune.split3(fake(6000), days=20)
    res = tune.search(tr, va, NUM, n_iter=2, sample_n=2000)
    assert len(res) == 2 and res.val_auc.is_monotonic_decreasing


def test_thresholds_apply_per_group():
    df = pd.DataFrame({"airline": ["Delta", "Delta", "Alaska"], "direction": ["arrival"] * 3})
    pred = tune.apply_thresholds(df, np.array([0.45, 0.45, 0.45]), {("Delta", "arrival"): 0.4})
    assert list(pred) == [True, True, False]   # Alaska falls back to 0.5


def test_clean_params_makes_real_ints():
    out = tune.clean_params({"max_iter": 300.0, "max_leaf_nodes": 127.0, "min_samples_leaf": 100.0,
                             "learning_rate": 0.03, "l2_regularization": 0.5, "val_auc": 0.87})
    assert out["max_iter"] == 300 and isinstance(out["max_iter"], int)
    assert isinstance(out["max_leaf_nodes"], int) and out["learning_rate"] == 0.03
    assert "val_auc" not in out


def test_search_result_can_be_fitted_after_cleaning():
    from delay_radar import train_baseline as tb
    tr, va, _ = tune.split3(fake(6000), days=20)
    res = tune.search(tr, va, NUM, n_iter=1, sample_n=2000)
    tb.fit(tr, NUM, tune.clean_params(res.iloc[0].to_dict()))  # used to crash with 300.0
