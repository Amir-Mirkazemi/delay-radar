import json

import joblib
import numpy as np
import pandas as pd

from delay_radar import live_model as lm


def fake(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({
        "flight_date": pd.to_datetime("2026-01-01") + pd.to_timedelta(rng.integers(0, 150, n), unit="D"),
        "airline": rng.choice(["Delta", "American"], n),
        "direction": rng.choice(["arrival", "departure"], n),
        "sched_hour": rng.integers(5, 23, n),
        "temp_f": rng.normal(60, 15, n), "vis_mi": rng.choice([1, 3, 10], n),
        "wind_kt": rng.integers(0, 25, n), "gust_kt": rng.integers(0, 35, n),
        "ceiling_ft": rng.choice([500, 3000, 30000], n), "thunder": rng.integers(0, 2, n)})
    d["month"] = d.flight_date.dt.month
    d["day_of_week"] = d.flight_date.dt.dayofweek
    p = 0.08 + 0.55 * d["thunder"]                      # planted, learnable weather signal
    d["delayed"] = (rng.random(n) < p).astype(int)
    return d


def test_model_learns_weather_signal_and_beats_constant_guess(tmp_path):
    m = lm.train_and_save(fake(), tmp_path)
    assert m["auc"] > 0.65
    assert m["brier"] < m["brier_constant"]


def test_saves_loadable_bundle_and_metrics(tmp_path):
    lm.train_and_save(fake(), tmp_path)
    bundle = joblib.load(tmp_path / "live.joblib")
    assert bundle["features"] == lm.FEATURES
    assert json.loads((tmp_path / "live.json").read_text())["n_test"] > 0


def test_precipitation_amount_is_not_a_feature():
    assert "precip_in" not in lm.FEATURES      # live METAR has no precip amount


def test_reliability_bins_match_observed_rate():
    rng = np.random.default_rng(1)
    p = rng.random(20000)
    y = (rng.random(20000) < p).astype(int)     # perfectly calibrated by construction
    for row in lm.reliability(y, p):
        assert abs(row["predicted"] - row["observed"]) < 0.05


def test_load_bundle_works_when_versions_match(tmp_path):
    lm.train_and_save(fake(), tmp_path)
    assert "model" in lm.load_bundle(tmp_path / "live.joblib")


def test_load_bundle_refuses_a_model_from_another_sklearn_version_with_a_fix(tmp_path):
    import pytest
    lm.train_and_save(fake(), tmp_path)
    meta = json.loads((tmp_path / "live.json").read_text())
    meta["sklearn_version"] = "0.0.1"
    (tmp_path / "live.json").write_text(json.dumps(meta))
    with pytest.raises(RuntimeError, match=r"Install scikit-learn==0\.0\.1"):
        lm.load_bundle(tmp_path / "live.joblib")


def test_older_metrics_file_without_a_version_still_loads(tmp_path):
    lm.train_and_save(fake(), tmp_path)
    meta = json.loads((tmp_path / "live.json").read_text())
    meta.pop("sklearn_version")
    (tmp_path / "live.json").write_text(json.dumps(meta))
    assert "model" in lm.load_bundle(tmp_path / "live.joblib")
