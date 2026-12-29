"""docs/site-files.md must name every file a build writes, and nothing it does not write."""
import re
from pathlib import Path

import pytest

from tests.test_site_full import rich_build

DOC = Path(__file__).resolve().parents[1] / "docs" / "site-files.md"
pytestmark = pytest.mark.skipif(not DOC.exists(), reason="docs are not in the Docker image")


def documented() -> set[str]:
    return set(re.findall(r"^\| `([^`]+)` \|", DOC.read_text(), re.M))


def written(folder: Path) -> set[str]:
    names = set()
    for p in folder.rglob("*"):
        if p.is_file():
            rel = p.relative_to(folder).as_posix()
            names.add(re.sub(r"^hubs/[A-Z]{3}\.(html|json|csv)$", r"hubs/<HUB>.\1", rel))
    return names


def test_every_file_a_full_build_writes_is_in_the_catalogue(tmp_path):
    missing = sorted(written(rich_build(tmp_path)) - documented())
    assert missing == [], f"add these to docs/site-files.md: {missing}"


def test_the_catalogue_names_no_file_the_build_does_not_write(tmp_path):
    extra = sorted(documented() - written(rich_build(tmp_path)))
    assert extra == [], f"docs/site-files.md names files that are not built: {extra}"
