import re
from pathlib import Path

import pytest

from delay_radar import contracts

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "lineage.md"
pytestmark = pytest.mark.skipif(not DOC.exists(), reason="docs are not in the Docker image")


def test_every_top_level_key_of_data_json_is_explained():
    text = DOC.read_text()
    unexplained = [k for k in contracts.DATA if k not in {"schema_version", "generated_at_utc"} and f"`{k}`" not in text]
    assert unexplained == []


def test_every_file_and_module_it_names_exists():
    for path in set(re.findall(r"`((?:src|docs|models)/[\w./-]+)`", DOC.read_text())):
        assert (ROOT / path).exists(), path


def test_every_published_file_is_explained():
    text = DOC.read_text()
    for name in list(contracts.FILES) + ["data.csv", "badge.json", "quality-badge.json", "hubs/<HUB>.json",
                                                    "hubs/<HUB>.csv", "feed.json"]:
        assert f"`{name}`" in text, name
