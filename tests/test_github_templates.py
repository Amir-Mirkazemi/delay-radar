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
