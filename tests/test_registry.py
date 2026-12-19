import json

import pytest

from delay_radar import live_model as lm
from delay_radar import registry as rg
from tests.test_live_model import fake


@pytest.fixture()
def folder(tmp_path):
    lm.train_and_save(fake(), tmp_path)
    return tmp_path


def test_training_records_the_model_file(folder):
    rows = json.loads((folder / "registry.json").read_text())["models"]
    assert rows[0]["file"] == "live.joblib" and rows[0]["sha256"] == rg.sha256(folder / "live.joblib")
    assert rows[0]["bytes"] == (folder / "live.joblib").stat().st_size
    assert "auc" in rows[0]["metrics"] and "reliability" not in rows[0]["metrics"]


def test_a_matching_file_loads(folder):
    assert rg.problem(folder / "live.joblib") is None
    assert "model" in lm.load_bundle(folder / "live.joblib")


def test_a_changed_file_is_refused_with_the_fix(folder):
    with open(folder / "live.joblib", "ab") as f:
        f.write(b"x")
    with pytest.raises(RuntimeError, match="does not match its checksum.*python -m delay_radar.registry"):
        lm.load_bundle(folder / "live.joblib")


def test_no_record_means_no_check(folder):
    (folder / "registry.json").unlink()
    assert rg.problem(folder / "live.joblib") is None


def test_a_broken_record_is_reported(folder):
    (folder / "registry.json").write_text("{nope")
    assert "not valid" in rg.problem(folder / "live.joblib")


def test_writing_again_fixes_a_mismatch(folder):
    with open(folder / "live.joblib", "ab") as f:
        f.write(b"x")
    rg.write(folder / "live.joblib")
    assert rg.problem(folder / "live.joblib") is None


def test_the_committed_model_matches_its_record():
    from delay_radar.registry import MODELS
    if not (MODELS / "registry.json").exists():
        pytest.skip("models are not in this layout")
    assert rg.problem(MODELS / "live.joblib") is None
