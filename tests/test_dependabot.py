"""The scientific stack is pinned together with the saved model, so Dependabot must not bump it."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / ".github" / "dependabot.yml").exists():
    # The Docker image only carries src, tests, dags and config.yaml, so there is no .github folder.
    pytest.skip(".github is not part of this environment (Docker image)", allow_module_level=True)
CONFIG = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text())
PINNED_TOGETHER = {"pandas", "numpy", "scipy", "pyarrow", "scikit-learn"}


def pip_rules():
    (pip,) = [u for u in CONFIG["updates"] if u["package-ecosystem"] == "pip"]
    return {r["dependency-name"]: set(r["update-types"]) for r in pip.get("ignore", [])}


def test_major_upgrades_of_the_pinned_stack_are_ignored():
    rules = pip_rules()
    for name in PINNED_TOGETHER:
        assert "version-update:semver-major" in rules.get(name, set()), name


def test_scikit_learn_minor_upgrades_are_ignored_too():
    assert "version-update:semver-minor" in pip_rules()["scikit-learn"]


def test_every_ignored_package_is_actually_pinned_in_requirements():
    pins = {line.split("==")[0].lower() for line in (ROOT / "requirements.txt").read_text().splitlines() if "==" in line}
    assert PINNED_TOGETHER <= pins


def test_github_actions_updates_stay_on():
    assert any(u["package-ecosystem"] == "github-actions" for u in CONFIG["updates"])


def test_actions_bumps_arrive_as_one_pull_request():
    (acts,) = [u for u in CONFIG["updates"] if u["package-ecosystem"] == "github-actions"]
    assert acts["groups"]["actions"]["patterns"] == ["*"]


def test_airflow_major_versions_are_left_for_a_deliberate_upgrade():
    (docker,) = [u for u in CONFIG["updates"] if u["package-ecosystem"] == "docker"]
    rules = {r["dependency-name"]: set(r["update-types"]) for r in docker["ignore"]}
    assert "version-update:semver-major" in rules["apache/airflow"]
    assert "apache/airflow:2." in (ROOT / "docker" / "airflow.Dockerfile").read_text()
