"""CONTRIBUTING.md gives commands and links. Keep them real so a new contributor is never sent to a
Make target or a file that does not exist."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "CONTRIBUTING.md"
if not DOC.exists() or not (ROOT / "Makefile").exists():
    pytest.skip("repo files are not part of this environment (Docker image)", allow_module_level=True)
TEXT = DOC.read_text()
MAKEFILE = (ROOT / "Makefile").read_text()


def test_make_targets_mentioned_exist():
    targets = set(re.findall(r"`make ([a-z-]+)`", TEXT)) | set(re.findall(r"^    make ([a-z-]+)", TEXT, re.M))
    assert {"install", "test", "lint"} <= targets
    defined = set(re.findall(r"^([a-z-]+):", MAKEFILE, re.M))
    assert targets <= defined, f"missing in Makefile: {targets - defined}"


def test_relative_links_point_at_real_files():
    for target in re.findall(r"\]\(([^)\s]+)\)", TEXT):
        if not target.startswith(("http://", "https://", "#")):
            assert (ROOT / target.split("#")[0]).exists(), target


def test_schema_version_name_is_real():
    from delay_radar import site_data
    assert "SCHEMA_VERSION" in TEXT and hasattr(site_data, "SCHEMA_VERSION")


def test_readme_links_to_it():
    assert "CONTRIBUTING.md" in (ROOT / "README.md").read_text()


def test_the_guide_and_the_pull_request_template_name_commands_and_files_that_exist():
    import re
    text = DOC.read_text() + (ROOT / ".github" / "pull_request_template.md").read_text()
    for mod in set(re.findall(r"python -m (delay_radar\.\w+)", text)):
        assert (ROOT / "src" / (mod.replace(".", "/") + ".py")).exists(), mod
    for target in set(re.findall(r"`make ([a-z-]+)", text)):
        assert re.search(rf"^{target}:", (ROOT / "Makefile").read_text(), re.M), target
    for path in set(re.findall(r"\]\((docs/[\w./-]+)\)", text)):
        assert (ROOT / path).exists(), path


def test_the_setup_steps_name_real_targets_and_the_pinned_python():
    assert "make setup" in TEXT and "make doctor" in TEXT and "Python 3.12" in TEXT
    assert (ROOT / ".python-version").read_text().strip() == "3.12"


def test_the_guide_explains_how_to_add_a_command_and_the_file_it_names_exists():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    text = (root / "CONTRIBUTING.md").read_text()
    assert "**A new command-line tool**" in text and "COMMANDS" in text
    assert "COMMANDS" in (root / "src" / "delay_radar" / "__main__.py").read_text()


def test_contributing_points_at_make_docs_for_stale_generated_docs():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "CONTRIBUTING.md").read_text()
    assert "`make docs`" in text and "docs/cli.md" in text
