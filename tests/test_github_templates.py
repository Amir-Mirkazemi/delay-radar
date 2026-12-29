"""The issue forms are YAML that GitHub parses. A typo would silently turn the form into nothing, so
check the structure here."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / ".github" / "ISSUE_TEMPLATE"
if not TEMPLATES.exists():
    pytest.skip(".github is not part of this environment (Docker image)", allow_module_level=True)


def test_bug_report_form_has_the_keys_github_requires():
    form = yaml.safe_load((TEMPLATES / "bug_report.yml").read_text())
    assert form["name"] and form["description"]
    ids = [b["id"] for b in form["body"] if "id" in b]
    assert len(ids) == len(set(ids)), "field ids must be unique"
    for b in form["body"]:
        assert b["type"] in {"markdown", "textarea", "input", "dropdown", "checkboxes"}
        if b["type"] != "markdown":
            assert b["attributes"]["label"]
    required = [b for b in form["body"] if b.get("validations", {}).get("required")]
    assert required, "at least one field should be required"


def test_issue_chooser_config_links_to_a_real_doc():
    cfg = yaml.safe_load((TEMPLATES / "config.yml").read_text())
    link = cfg["contact_links"][0]["url"]
    assert link.endswith("docs/how-it-works.md")
    assert (ROOT / "docs" / "how-it-works.md").exists()


def test_pull_request_template_has_a_checklist_that_names_real_commands():
    text = (ROOT / ".github" / "pull_request_template.md").read_text()
    assert text.count("- [ ]") >= 3
    makefile = (ROOT / "Makefile").read_text()
    for target in ("test", "lint"):
        assert f"`make {target}`" in text and f"\n{target}:" in makefile


def test_feature_request_form_has_the_keys_github_requires():
    form = yaml.safe_load((TEMPLATES / "feature_request.yml").read_text())
    assert form["name"] and form["description"]
    ids = [b["id"] for b in form["body"] if "id" in b]
    assert len(ids) == len(set(ids))
    for b in form["body"]:
        assert b["type"] in {"markdown", "textarea", "input", "dropdown", "checkboxes"}
        if b["type"] == "dropdown":
            assert len(b["attributes"]["options"]) >= 2
    assert any(b.get("validations", {}).get("required") for b in form["body"])


def test_codeowners_patterns_point_at_real_places():
    lines = [ln.split()[0] for ln in (ROOT / ".github" / "CODEOWNERS").read_text().splitlines()
             if ln.strip() and not ln.startswith("#")]
    assert "*" in lines
    for pattern in lines[1:]:
        assert (ROOT / pattern.lstrip("/")).exists(), pattern


def test_security_policy_names_the_checks_it_claims_exist():
    text = (ROOT / "SECURITY.md").read_text()
    assert "Report a vulnerability" in text
    assert (ROOT / "src" / "delay_radar" / "site_verify.py").exists() and "site_verify" in text
    assert "SHA-256" in text and (ROOT / "src" / "delay_radar" / "registry.py").exists()


def test_data_looks_wrong_form_is_valid_and_asks_for_the_build_time():
    form = yaml.safe_load((TEMPLATES / "data_looks_wrong.yml").read_text())
    assert form["name"] and form["description"] and form["labels"] == ["data"]
    ids = [b["id"] for b in form["body"] if "id" in b]
    assert len(ids) == len(set(ids)) and {"where", "build-time", "what-happened"} <= set(ids)
    for b in form["body"]:
        assert b["type"] in {"markdown", "textarea", "input", "dropdown", "checkboxes"}
        if b["type"] != "markdown":
            assert b["attributes"]["label"]
        if b["type"] == "dropdown":
            assert len(b["attributes"]["options"]) >= 2
    required = {b["id"] for b in form["body"] if b.get("validations", {}).get("required")}
    assert {"where", "build-time", "what-happened"} <= required


def test_pull_request_checklist_covers_the_generated_docs_and_the_ci_layouts():
    text = (ROOT / ".github" / "pull_request_template.md").read_text()
    assert "make openapi" in text and "make cli-docs" in text and "Docker image" in text
    assert "docs/api.md" in text and "COMMANDS" in text
    items = [ln for ln in text.splitlines() if ln.startswith("- [ ]")]
    assert len(items) == len(set(items)) >= 10


def test_dependabot_groups_plain_packages_but_never_the_model_stack():
    import yaml
    cfg = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text())
    pip = next(u for u in cfg["updates"] if u["package-ecosystem"] == "pip")
    group = pip["groups"]["python-minor-and-patch"]
    assert set(group["update-types"]) == {"minor", "patch"}
    stack = {"pandas", "numpy", "scipy", "pyarrow", "scikit-learn"}
    assert set(group["exclude-patterns"]) == stack
    ignored = {i["dependency-name"] for i in pip["ignore"]}
    assert stack <= ignored                              # the stack stays hand-upgraded: ignored for major bumps too
    assert {u["package-ecosystem"] for u in cfg["updates"]} == {"github-actions", "pip", "docker"}
