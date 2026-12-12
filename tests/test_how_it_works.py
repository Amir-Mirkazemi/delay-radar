"""The plain-words explainer quotes numbers. They must match the saved metrics, so the explanation
cannot drift away from what the model actually scored."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "how-it-works.md"
if not DOC.exists() or not (ROOT / "models" / "latest.json").exists():
    pytest.skip("docs and models are not part of this environment (Docker image)", allow_module_level=True)
TEXT = DOC.read_text()
LATEST = json.loads((ROOT / "models" / "latest.json").read_text())
LIVE = json.loads((ROOT / "models" / "live.json").read_text())


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def test_quoted_accuracies_match_the_saved_metrics():
    m = LATEST["metrics"]
    for key in ("arrivals_after_takeoff", "departures_before_departure"):
        assert pct(m[key]["accuracy"]) in TEXT, key
        assert pct(m[key]["baseline_always_on_time"]) in TEXT, key


def test_quoted_training_size_and_live_auc_match():
    assert f"{LATEST['rows'] / 1e6:.1f} million" in TEXT
    assert f"AUC {LIVE['auc']:.3f}" in TEXT


def test_quoted_late_rate_is_close_to_the_measured_one():
    assert f"{round(LIVE['late_rate'] * 100)}%" in TEXT


def test_bands_quoted_match_the_code():
    from delay_radar import site_data
    assert f"under {round(site_data.LOW * 100)}%" in TEXT
    assert f"{round(site_data.HIGH * 100)}% or more" in TEXT
