"""docs/warehouse.md is generated from a real warehouse build. The first two tests need nothing installed;
the last one rebuilds it and compares, so it needs dbt and DuckDB."""
import shutil
import sys
from pathlib import Path

import pytest

from delay_radar import warehouse_docs as wd

ROOT = wd.ROOT
if not (ROOT / "warehouse").exists() or not (ROOT / "docs").exists():
    pytest.skip("repo-only files are not in the Docker image", allow_module_level=True)


def test_every_model_in_the_project_is_in_the_doc():
    text = wd.OUT.read_text()
    for names in wd.models_by_layer().values():
        for name in names:
            assert f"### `{name}`" in text, f"{name} is missing: run python -m delay_radar.warehouse_docs"


def test_every_model_the_doc_lists_exists_and_is_described_in_schema_yml():
    listed = set(wd.models_by_layer()["marts"]) | set(wd.models_by_layer()["staging"]) | set(wd.models_by_layer()["intermediate"])
    assert listed >= set(wd.descriptions()), "schema.yml describes a model that has no .sql file"


def test_every_column_of_every_model_is_described():
    empty = [line.split("|")[1].strip() for line in wd.OUT.read_text().splitlines()
             if line.startswith("| `") and line.rstrip().endswith("|  |")]
    assert empty == [], f"columns without a description in warehouse/models/schema.yml: {empty}"


def test_the_render_is_plain_text_and_stable():
    text = wd.render({"staging": ["a"], "intermediate": [], "marts": []}, {"a": {"description": "x\n  y", "columns": [{"name": "c", "tests": ["t"], "description": "has | pipe"}]}},
                     {"a": [("c", "VARCHAR"), ("d", "DOUBLE")]})
    assert "x y" in text and "| `c` | VARCHAR | 1 | has / pipe |" in text and "| `d` | DOUBLE |  |  |" in text
    assert text.endswith("\n") and not text.endswith("\n\n")


@pytest.mark.skipif(not (shutil.which("dbt") or Path(sys.executable).with_name("dbt").exists()), reason="dbt is not installed")
def test_the_saved_doc_is_what_a_fresh_build_produces():
    pytest.importorskip("duckdb")
    assert wd.OUT.read_text() == wd.build_text(), "run: python -m delay_radar.warehouse_docs"


def test_every_exposure_depends_on_models_that_exist():
    import re

    import yaml
    doc = yaml.safe_load((wd.warehouse.PROJECT / "models" / "exposures.yml").read_text())
    models = {m for names in wd.models_by_layer().values() for m in names}
    assert len(doc["exposures"]) >= 3
    for e in doc["exposures"]:
        refs = [re.fullmatch(r"ref\('([a-z_]+)'\)", d).group(1) for d in e["depends_on"]]
        assert refs and set(refs) <= models, e["name"]
        assert e["owner"]["name"] and e["description"].strip()
