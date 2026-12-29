import importlib
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
pytestmark = pytest.mark.skipif(not PYPROJECT.exists(), reason="repo-only files are not in the Docker image")


def load():
    return tomllib.loads(PYPROJECT.read_text())


def test_the_file_parses_and_names_the_project():
    doc = load()
    assert doc["project"]["name"] == "delay-radar"
    assert doc["project"]["readme"] == "README.md"


def test_every_script_points_at_a_function_that_exists():
    scripts = load()["project"]["scripts"]
    assert "delay-radar" in scripts
    for target in scripts.values():
        module, func = target.split(":")
        assert callable(getattr(importlib.import_module(module), func))


def test_dependencies_come_from_the_pinned_requirements_not_a_second_list():
    doc = load()
    assert "dependencies" in doc["project"]["dynamic"]
    assert doc["tool"]["setuptools"]["dynamic"]["dependencies"]["file"] == ["requirements.txt"]
    assert (ROOT / "requirements.txt").exists()


def test_the_python_range_includes_the_pinned_version():
    version = (ROOT / ".python-version").read_text().strip()
    major, minor = (int(x) for x in version.split(".")[:2])
    assert (major, minor) == (3, 12)
    assert ">=3.12" in load()["project"]["requires-python"]


def test_the_package_is_found_under_src():
    assert load()["tool"]["setuptools"]["packages"]["find"]["where"] == ["src"]
    assert (ROOT / "src" / "delay_radar" / "__init__.py").exists()


def test_each_extra_reads_one_of_the_pinned_requirements_files():
    doc = load()
    extras = doc["tool"]["setuptools"]["dynamic"]["optional-dependencies"]
    assert {k: v["file"] for k, v in extras.items()} == {
        "api": ["requirements-api.txt"], "warehouse": ["requirements-warehouse.txt"], "dev": ["requirements-dev.txt"]}
    for files in extras.values():
        for name in files["file"]:
            assert (ROOT / name).is_file()


def test_the_package_builds_metadata_with_the_extras(tmp_path):
    import subprocess
    import sys
    import pytest
    pytest.importorskip("setuptools")
    out = subprocess.run([sys.executable, "-c", "from setuptools import setup; setup()", "--quiet", "egg_info",
                          "--egg-base", str(tmp_path)], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-400:]
    info = next(tmp_path.glob("*.egg-info/requires.txt")).read_text()
    assert "[api]" in info and "[warehouse]" in info and "[dev]" in info


def test_the_version_is_written_once_in_the_package_and_read_from_there():
    import re

    import delay_radar
    doc = load()
    assert "version" not in doc["project"] and "version" in doc["project"]["dynamic"]
    assert doc["tool"]["setuptools"]["dynamic"]["version"] == {"attr": "delay_radar.__version__"}
    assert re.fullmatch(r"\d+\.\d+\.\d+", delay_radar.__version__)
