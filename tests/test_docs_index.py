import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
pytestmark = pytest.mark.skipif(not DOCS.exists(), reason="docs are not in the Docker image")


def test_the_docs_index_links_every_document_and_nothing_missing():
    index = (DOCS / "README.md").read_text()
    linked = {m.rstrip("/") for m in re.findall(r"\]\(([^)#]+)\)", index)}
    on_disk = {p.name for p in DOCS.iterdir() if p.is_file() and p.suffix in {".md", ".json"} and p.name != "README.md"}
    assert on_disk <= linked, sorted(on_disk - linked)
    assert "decisions/README.md" in linked
    for target in linked:
        assert (DOCS / target).exists(), target


def test_the_glossary_defines_the_words_the_page_uses():
    text = (DOCS / "glossary.md").read_text()
    for word in ("Risk", "Band", "Hub", "Run", "Log", "Usual", "What-if", "Streak", "Mover", "Local time", "Contract",
                 "Stale"):
        assert f"**{word}.**" in text, word


def test_the_band_edges_in_the_glossary_match_the_code():
    from delay_radar import site_data
    text = (DOCS / "glossary.md").read_text()
    assert f"Low is under {round(site_data.LOW * 100)}%" in text
    assert f"{round(site_data.HIGH * 100)}% or more" in text


def test_the_hub_page_guide_covers_every_section_the_hub_page_has():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "docs" / "reading-a-hub-page.md").read_text()
    for part in ("The headline", "Higher than usual", "In the band for", "Times", "The last 24 hours",
                 "The last 7 days", "What would change the number", "The other hubs", "If the page looks old"):
        assert f"**{part}" in text, part


def test_every_document_starts_with_one_level_one_heading():
    for path in sorted(DOCS.glob("*.md")):
        lines = path.read_text().splitlines()
        assert lines and lines[0].startswith("# "), path.name
        assert sum(1 for line in lines if line.startswith("# ")) == 1, f"{path.name} has more than one h1"
