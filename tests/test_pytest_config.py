"""Plain `pytest` should work from the repo root with no PYTHONPATH, so a new contributor's first
command does not fail with 'No module named delay_radar'."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INI = ROOT / "pytest.ini"
if not INI.exists():
    # The Docker image only carries src, tests, dags and config.yaml, and sets PYTHONPATH itself.
    pytest.skip("pytest.ini is not part of this environment (Docker image)", allow_module_level=True)


def test_pytest_ini_puts_src_on_the_path():
    text = INI.read_text()
    assert "pythonpath = src" in text
    assert (ROOT / "src" / "delay_radar").is_dir()


def test_package_imports_without_the_environment_variable():
    import delay_radar  # noqa: F401  (the import itself is the test)
