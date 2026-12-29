"""Every relative link in every Markdown file in the repository points at a file that exists."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "docs").exists(), reason="docs are not in the Docker image")
SKIP_DIRS = {".git", ".venv", "node_modules", "site", "target", "dbt_packages", "__pycache__"}


def markdown_files():
    return [p for p in ROOT.rglob("*.md") if not SKIP_DIRS & set(p.relative_to(ROOT).parts)]


def relative_links(text: str) -> list[str]:
    text = re.sub(r"```.*?```", "", text, flags=re.S)                  # code samples are not links
    text = re.sub(r"`[^`\n]*`", "", text)
    found = re.findall(r"\]\(([^)\s]+)\)", text)
    return [t.split("#")[0] for t in found if not re.match(r"[a-z]+:|#|mailto:", t) and t.split("#")[0]]


def test_there_are_markdown_files_to_check():
    assert len(markdown_files()) >= 10


def test_every_relative_markdown_link_lands_on_a_real_file():
    bad = []
    for md in markdown_files():
        for target in relative_links(md.read_text()):
            if not (md.parent / target).exists():
                bad.append(f"{md.relative_to(ROOT)} -> {target}")
    assert bad == []


def test_the_link_finder_ignores_code_urls_and_anchors():
    sample = "[a](x.md) [b](https://e.com) [c](#top) `[d](nope.md)`\n```\n[e](nope2.md)\n```\n[f](y.md#part)"
    assert relative_links(sample) == ["x.md", "y.md"]
