import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "Makefile").exists(), reason="repo-only files are not in the Docker image")


def test_make_check_runs_lint_then_tests():
    make = (ROOT / "Makefile").read_text()
    assert re.search(r"^check: lint test\s+##", make, re.M)
    assert "check" in re.search(r"^\.PHONY:.*$", make, re.M).group(0).split()


def test_pre_commit_runs_the_same_commands_as_ci():
    cfg = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    hooks = {h["id"]: h for repo in cfg["repos"] for h in repo["hooks"]}
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert hooks["ruff"]["entry"].removeprefix("python -m ") in ci
    assert "pytest -q" in hooks["tests"]["entry"] and "pytest -q" in ci
    assert hooks["tests"]["stages"] == ["pre-push"]          # tests on push, so a commit stays fast


def test_editorconfig_keeps_makefile_tabs_and_unix_line_endings():
    text = (ROOT / ".editorconfig").read_text()
    assert "root = true" in text and "end_of_line = lf" in text
    assert re.search(r"\[Makefile\]\s+indent_style = tab", text)
    assert "\t" in (ROOT / "Makefile").read_text()           # the Makefile really does use tabs


def test_no_python_file_has_trailing_whitespace_or_a_missing_final_newline():
    bad = []
    for path in list((ROOT / "src").rglob("*.py")) + list((ROOT / "tests").rglob("*.py")) + list((ROOT / "dags").rglob("*.py")):
        text = path.read_text()
        if text and not text.endswith("\n"):
            bad.append(f"{path.name}: no final newline")
        bad += [f"{path.name}:{n}: trailing whitespace" for n, line in enumerate(text.splitlines(), 1) if line != line.rstrip()]
    assert bad == []


def test_coverage_is_one_make_target_and_one_ci_job_with_the_same_floor():
    make = (ROOT / "Makefile").read_text()
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    floor = re.search(r"^COVERAGE_MIN \?= (\d+)", make, re.M).group(1)
    step = " ".join(s.get("run", "") for s in ci["jobs"]["coverage"]["steps"])
    assert f"--cov-fail-under={floor}" in step and "--cov=delay_radar" in step
    assert "coverage" in re.search(r"^\.PHONY:.*$", make, re.M).group(0).split()


def test_the_dev_requirements_are_pinned_and_ci_lints_with_the_same_ruff():
    pins = dict(line.split("==") for line in (ROOT / "requirements-dev.txt").read_text().splitlines()
                if line and not line.startswith("#"))
    assert set(pins) == {"ruff", "pytest-cov"}
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    # CI installs the pins from the file, so a dependabot bump of requirements-dev.txt cannot leave CI on another ruff
    assert "pip install -r requirements-dev.txt" in ci and "ruff==" not in ci


def test_demo_check_builds_the_sample_site_then_runs_the_site_check_on_it():
    make = (ROOT / "Makefile").read_text()
    assert re.search(r"^demo-check: demo\s+##", make, re.M)
    body = make.split("demo-check:", 1)[1].split("\n\n", 1)[0]
    assert "site_verify site/demo" in body


def test_ci_has_a_demo_site_job_that_builds_and_checks_the_sample_site():
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text())
    job = ci["jobs"]["demo-site"]
    runs = " ".join(s.get("run", "") for s in job["steps"])
    assert "delay_radar.demo site/demo" in runs and "delay_radar.site_verify site/demo" in runs
    assert job["timeout-minutes"] <= 20


def test_make_docs_regenerates_every_generated_doc_that_needs_no_network():
    make = (ROOT / "Makefile").read_text()
    assert re.search(r"^docs: openapi cli-docs data-docs\s+##", make, re.M)
    assert "$(PY) -m delay_radar.contracts" in make.split("data-docs:", 1)[1].split("\n\n", 1)[0]
    attrs = (ROOT / ".gitattributes").read_text()
    for generated in ("docs/openapi.json", "docs/cli.md", "docs/data-files.md"):
        assert f"{generated} linguist-generated=true" in attrs


def test_every_make_target_is_declared_phony():
    import re
    make = (ROOT / "Makefile").read_text()
    phony = set(re.search(r"^\.PHONY:(.*)$", make, re.M).group(1).split())
    targets = set(re.findall(r"^([a-z][a-z-]*):", make, re.M))
    assert targets - phony == set(), sorted(targets - phony)
