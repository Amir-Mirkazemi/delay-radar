import pytest

from delay_radar import doctor

PINS = "# comment\nrequests==2.32.3\npandas==2.2.2\nscikit-learn==1.5.1\npytest==9.2.0\n"


def root(tmp_path, python="3.12", reqs=PINS):
    (tmp_path / ".python-version").write_text(python + "\n")
    (tmp_path / "requirements.txt").write_text(reqs)
    return tmp_path


def run(tmp_path, installed, version=(3, 12), **kw):
    return doctor.check(root(tmp_path), version=version, prefix="/venv", base_prefix="/usr", get=installed.get, **kw)


def levels(results):
    return [lvl for lvl, _ in results]


GOOD = {"requests": "2.32.3", "pandas": "2.2.2", "scikit-learn": "1.5.1", "pytest": "9.2.0",
        "duckdb": "2", "dbt-core": "1", "fastapi": "1", "ruff": "0.17"}


def test_pins_are_read_from_requirements(tmp_path):
    assert doctor.pins(root(tmp_path)) == {"requests": "2.32.3", "pandas": "2.2.2", "scikit-learn": "1.5.1", "pytest": "9.2.0"}
    assert doctor.pins(tmp_path / "nowhere") == {}


def test_a_matching_machine_has_nothing_to_fix(tmp_path):
    got = run(tmp_path, GOOD)
    assert "error" not in levels(got) and ("ok", "Python 3.12") in got
    assert any("matches its checksum" in m for _, m in got) or any("live.joblib is missing" in m for _, m in got)


def test_the_wrong_python_is_the_first_thing_reported(tmp_path):
    got = run(tmp_path, GOOD, version=(3, 14))
    assert got[0][0] == "error" and "3.14" in got[0][1] and "python3.12 -m venv .venv" in got[0][1]


def test_a_scientific_package_at_the_wrong_version_is_an_error_but_others_only_warn(tmp_path):
    got = dict((m.split()[0], lvl) for lvl, m in run(tmp_path, {**GOOD, "pandas": "3.0.0", "pytest": "8.0.0"}))
    assert got["pandas"] == "error" and got["pytest"] == "warn"


def test_a_missing_pinned_package_says_how_to_install_it(tmp_path):
    got = run(tmp_path, {k: v for k, v in GOOD.items() if k != "pandas"})
    assert ("error", "pandas is not installed (pinned 2.2.2). Run: make install") in got


def test_missing_optional_parts_only_warn(tmp_path):
    got = run(tmp_path, {k: v for k, v in GOOD.items() if k not in ("duckdb", "fastapi")})
    assert [m for lvl, m in got if "not installed" in m and lvl == "warn"] and "error" not in levels(got)


def test_outside_a_virtual_environment_is_a_warning(tmp_path):
    got = doctor.check(root(tmp_path), version=(3, 12), prefix="/usr", base_prefix="/usr", get=GOOD.get)
    assert any(lvl == "warn" and "virtual environment" in m for lvl, m in got)


@pytest.mark.skipif(not (doctor.ROOT / ".python-version").exists(), reason="repo-only files are not in the Docker image")
def test_the_repo_pins_python_3_12_like_ci():
    assert doctor.wanted_python() == "3.12"
    ci = (doctor.ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert 'python-version: "3.12"' in ci
