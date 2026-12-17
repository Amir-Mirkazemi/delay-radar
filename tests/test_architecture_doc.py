import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "architecture.md"
pytestmark = pytest.mark.skipif(not DOC.exists(), reason="docs are not in the Docker image")


def mentioned_paths():
    return set(re.findall(r"`((?:src/delay_radar|\.github/workflows|dags)/[\w./]+\.(?:py|yml))`", DOC.read_text()))


def test_every_file_the_architecture_names_exists():
    assert mentioned_paths(), "the doc should name files"
    missing = sorted(p for p in mentioned_paths() if not (ROOT / p).exists())
    assert missing == []


def test_every_module_is_named_somewhere():
    text = DOC.read_text()
    short = {p.split("/")[-1] for p in mentioned_paths()} | set(re.findall(r"`(\w+\.py)`", text))
    names = {p.name for p in (ROOT / "src" / "delay_radar").rglob("*.py") if p.name != "__init__.py"}
    assert sorted(names - short) == []


def test_the_diagram_is_a_mermaid_block_that_closes():
    text = DOC.read_text()
    assert text.count("```mermaid") == 1 and text.count("```") % 2 == 0
