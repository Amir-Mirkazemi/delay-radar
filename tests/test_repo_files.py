import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "Makefile").exists(), reason="repo-only files are not in the Docker image")


def test_gitattributes_keeps_unix_line_endings_and_marks_generated_files():
    text = (ROOT / ".gitattributes").read_text()
    assert "* text=auto eol=lf" in text
    for generated in re.findall(r"^(\S+) linguist-generated=true$", text, re.M):
        assert (ROOT / generated).exists(), f"{generated} is marked generated but does not exist"


def test_the_files_the_makefile_regenerates_are_marked_generated():
    text = (ROOT / ".gitattributes").read_text()
    for name in ("docs/openapi.json", "docs/data-files.md", "docs/warehouse.md"):
        assert f"{name} linguist-generated=true" in text


def test_git_agrees_the_attributes_apply():
    out = subprocess.run(["git", "check-attr", "linguist-generated", "docs/openapi.json"], cwd=ROOT,
                         capture_output=True, text=True)
    if out.returncode == 0:                  # not a git checkout (a source archive): nothing to check
        assert out.stdout.strip().endswith("true")
