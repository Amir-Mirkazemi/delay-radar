import importlib
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"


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
