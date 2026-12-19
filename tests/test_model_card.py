import json
from pathlib import Path

import pytest

from delay_radar import live_model, model_card as mc

ROOT = Path(__file__).resolve().parents[1]
METRICS = {"n_test": 1000, "late_rate": 0.25, "accuracy": 0.75, "accuracy_always_on_time": 0.7,
           "auc": 0.7, "brier": 0.17, "brier_constant": 0.2,
           "reliability": [{"predicted": 0.1, "observed": 0.09, "n": 500},
                           {"predicted": 0.5, "observed": 0.5, "n": 500}]}


def test_card_reports_the_numbers_it_is_given_and_the_features_in_the_code():
    text = mc.render(METRICS)
    assert "1,000 flights" in text and "| Accuracy | 75.0% | 70.0%" in text and "0.030 lower" in text
    assert "| 10.0% | 9.0% | 500 |" in text and "0.5 points away" in text
    for feature in live_model.FEATURES:
        assert f"`{feature}`" in text


def test_card_always_carries_the_limits_and_never_promises_more_than_a_gauge():
    text = mc.render(METRICS)
    assert text.count("\n- ") >= len(mc.LIMITS) and "risk gauge" in text and "not a statement" in text
    assert "guarantee" not in text.lower() and "accurate to" not in text.lower()


def test_card_without_reliability_bins_still_renders():
    text = mc.render({**METRICS, "reliability": []})
    assert "points away" not in text and "## Limits" in text


def test_test_window_in_the_limits_matches_the_training_default():
    assert f"most recent {mc.TEST_DAYS} days" in mc.render(METRICS) and mc.TEST_DAYS == 61


def test_committed_model_card_is_current():
    if not (ROOT / "docs" / "model-card.md").exists() or not (ROOT / "models" / "live.json").exists():
        pytest.skip("repo-only files are not in the Docker image")
    expected = mc.render(json.loads((ROOT / "models" / "live.json").read_text()))
    assert (ROOT / "docs" / "model-card.md").read_text() == expected, "run: PYTHONPATH=src python -m delay_radar.model_card"


def test_card_says_how_to_look_inside_the_model_and_names_only_files_that_exist():
    import re
    text = mc.render(METRICS)
    assert "## How to look inside it" in text and "## Which file is it?" in text
    assert "models/registry.json" in text and "SHA-256" in text
    for path in re.findall(r"`(src/delay_radar/\w+\.py)`", text):
        assert (ROOT / path).exists(), path
