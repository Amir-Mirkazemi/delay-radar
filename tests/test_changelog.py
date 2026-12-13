"""The changelog is newest first and every entry has a date, so it stays readable as it grows.
The last section, "Earlier", summarizes the work before dated entries began."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "CHANGELOG.md"
if not LOG.exists():
    pytest.skip("CHANGELOG.md is not part of this environment (Docker image)", allow_module_level=True)


def headings() -> list[str]:
    return re.findall(r"^## (.+)$", LOG.read_text(), re.M)


def test_every_entry_heading_starts_with_a_date_except_earlier():
    found = headings()
    assert found
    for h in found:
        assert h == "Earlier" or re.match(r"\d{4}-\d{2}-\d{2}: ", h), h


def test_earlier_is_last_when_present():
    found = headings()
    if "Earlier" in found:
        assert found[-1] == "Earlier"


def test_entries_are_newest_first():
    dates = re.findall(r"^## (\d{4}-\d{2}-\d{2}):", LOG.read_text(), re.M)
    assert len(dates) >= 3
    assert dates == sorted(dates, reverse=True)


def test_latest_entry_mentions_the_published_files_that_exist_in_the_build():
    """A changelog line that names a published file must name one the build really writes."""
    import re
    from delay_radar import site_build
    latest = LOG.read_text().split("\n## ")[1]
    named = set(re.findall(r"`((?:history|data|badge)\.(?:json|csv))`", latest))
    assert "history.json" in named
    source = Path(site_build.__file__).read_text()
    for name in named:
        assert name in source, name
