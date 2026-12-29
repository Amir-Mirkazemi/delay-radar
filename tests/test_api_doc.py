import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "docs" / "api.md").exists(), reason="docs are not in this layout")


def _documented():
    text = (ROOT / "docs" / "api.md").read_text()
    return set(re.findall(r"^\| `(/[^`?]*)", text, re.M))


def test_every_api_path_is_in_the_api_guide_and_nothing_else_is():
    spec = json.loads((ROOT / "docs" / "openapi.json").read_text())
    assert _documented() == set(spec["paths"])


def test_the_guide_links_the_openapi_file_and_the_readme_links_the_guide():
    assert "(openapi.json)" in (ROOT / "docs" / "api.md").read_text()
    assert "docs/api.md" in (ROOT / "README.md").read_text()


def test_the_example_calls_use_real_paths():
    spec = json.loads((ROOT / "docs" / "openapi.json").read_text())
    text = (ROOT / "docs" / "api.md").read_text()
    for path in re.findall(r"localhost:8000(/[^\s\"?]*)", text):
        template = re.sub(r"/(?:[A-Z]{3})(?=/|$)", "/{hub}", path)
        assert path in spec["paths"] or template in spec["paths"], path
