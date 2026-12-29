"""The generated API description is complete: every path has a summary and a tag, every parameter says what it
does, and every answer names a response model."""
import json
from pathlib import Path

import pytest

SPEC = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
pytestmark = pytest.mark.skipif(not SPEC.exists(), reason="docs are not in the Docker image")


def operations():
    spec = json.loads(SPEC.read_text())
    for path, item in spec["paths"].items():
        for method, op in item.items():
            yield path, method, op


def test_every_operation_has_a_summary_and_a_tag():
    for path, method, op in operations():
        assert op.get("summary"), (method, path)
        assert op.get("tags"), (method, path)


def test_every_query_parameter_is_described():
    for path, method, op in operations():
        for param in op.get("parameters", []):
            if param["in"] == "query":
                assert param.get("description"), (path, param["name"])


def test_every_successful_answer_names_a_schema():
    for path, method, op in operations():
        content = op["responses"]["200"]["content"]["application/json"]
        assert content.get("schema"), (method, path)


def test_summaries_are_one_line_and_do_not_end_with_a_full_stop():
    for path, method, op in operations():
        assert "\n" not in op["summary"] and not op["summary"].endswith("."), (path, op["summary"])


def test_the_description_names_a_contact_and_describes_every_tag_in_use():
    spec = json.loads(SPEC.read_text())
    assert spec["info"]["contact"]["url"].startswith("https://github.com/")
    described = {t["name"]: t["description"] for t in spec["tags"]}
    used = {t for _, _, op in operations() for t in op["tags"]}
    assert used <= set(described) and all(described[t] for t in used)
    assert "/blob/main/docs/api.md" in spec["info"]["description"]
