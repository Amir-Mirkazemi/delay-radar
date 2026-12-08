import json
from datetime import datetime, timezone

import joblib

from delay_radar import retrain
from delay_radar.train_baseline import NUM
from tests.test_train_baseline import fake


def rec(arr_auc, dep_auc):
    return {"metrics": {"arrivals_after_takeoff": {"auc": arr_auc},
                        "departures_before_departure": {"auc": dep_auc}}}


def test_first_model_is_always_promoted():
    ok, why = retrain.should_promote(rec(0.9, 0.8), None)
    assert ok and "no previous" in why


def test_small_change_is_promoted_big_drop_is_blocked():
    assert retrain.should_promote(rec(0.975, 0.870), rec(0.979, 0.874))[0]
    ok, why = retrain.should_promote(rec(0.979, 0.80), rec(0.979, 0.874))
    assert not ok and "departures" in why


def test_run_writes_metrics_and_model(tmp_path):
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    out = retrain.run(fake(), NUM, tmp_path, now)
    assert out["promoted"] and out["rows"] == 6000
    assert (tmp_path / "runs" / "20261201T000000Z.json").exists()
    saved = json.loads((tmp_path / "latest.json").read_text())
    assert 0 <= saved["metrics"]["all_flights"]["accuracy"] <= 1
    bundle = joblib.load(tmp_path / "latest.joblib")
    assert bundle["features"] == NUM and "model" in bundle


def test_blocked_run_keeps_old_model_but_logs_the_attempt(tmp_path):
    first = datetime(2026, 12, 1, tzinfo=timezone.utc)
    retrain.run(fake(), NUM, tmp_path, first)
    before = (tmp_path / "latest.json").read_text()
    # pretend the current model was far better than anything we can train now
    good = json.loads(before)
    for part in ("arrivals_after_takeoff", "departures_before_departure"):
        good["metrics"][part]["auc"] = 0.99
    (tmp_path / "latest.json").write_text(json.dumps(good))
    second = datetime(2027, 1, 1, tzinfo=timezone.utc)
    out = retrain.run(fake(), NUM, tmp_path, second)
    assert not out["promoted"]
    assert json.loads((tmp_path / "latest.json").read_text())["metrics"]["arrivals_after_takeoff"]["auc"] == 0.99
    assert (tmp_path / "runs" / "20270101T000000Z.json").exists()
