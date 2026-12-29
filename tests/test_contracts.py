import copy
import json

import pytest

from delay_radar import contracts as c
from delay_radar import site_data as sd
from tests import test_site_data as t


def data():
    return sd.assemble(t.scored(), t.AIRLINES, t.LIVE, t.PIPE, "2026-12-14 20:07", t.history_for(), t.AIRPORTS)


def test_the_real_data_json_history_json_and_status_json_meet_the_contract():
    d = data()
    assert c.check("data.json", json.loads(json.dumps(d))) == []
    assert c.check("history.json", json.loads(json.dumps(sd.history_doc(t.history_for(), d["generated_at_utc"])))) == []
    assert c.check("status.json", sd.status(d, {"SEA": ["report is 5.0 hours old"]})) == []


def test_a_board_with_nothing_scored_still_meets_the_contract():
    empty = sd.assemble(t.scored().iloc[0:0], t.AIRLINES, t.LIVE, t.PIPE, "t")
    assert c.check("data.json", empty) == []
    assert c.check("status.json", sd.status(empty)) == []


def test_extra_keys_are_allowed_because_the_files_grow_additively():
    d = data()
    d["something_new"] = {"a": 1}
    d["board"][0]["extra"] = True
    assert c.check("data.json", d) == []


def test_a_missing_key_is_named_with_its_path():
    d = data()
    del d["board"][0]["departure"]["level"]
    del d["bands"]
    found = c.check("data.json", d)
    assert "data.json.board[0].departure.level: missing" in found and "data.json.bands: missing" in found


@pytest.mark.parametrize("edit, fragment", [
    (lambda d: d["board"][0]["departure"].update(pct=101), "outside 0 to 100"),
    (lambda d: d["board"][0]["departure"].update(pct="12"), "expected a number"),
    (lambda d: d["board"][0]["departure"].update(level="Severe"), "is not one of"),
    (lambda d: d["board"][0].update(faa_program=1), "expected true or false"),
    (lambda d: d["board"][0].update(local_hour=24), "outside 0 to 23"),
    (lambda d: d.update(schema_version=2), "is not one of [1]"),
    (lambda d: d.update(generated_at_utc=None), "expected text, got null"),
    (lambda d: d["live_model"].update(n_test=True), "expected a whole number, got bool"),
    (lambda d: d["live_model"].update(auc=float("nan")), "outside 0 to 1"),
    (lambda d: d.update(board={}), "expected a list"),
])
def test_wrong_values_are_caught(edit, fragment):
    d = copy.deepcopy(data())
    edit(d)
    assert any(fragment in p for p in c.check("data.json", d)), c.check("data.json", d)


def test_null_is_fine_only_where_the_contract_says_so():
    d = data()
    d["highest"], d["per_flight"] = None, None
    assert c.check("data.json", d) == []
    d["network"]["average_pct"] = None
    assert any("average_pct" in p for p in c.check("data.json", d))


def test_a_status_with_the_wrong_skipped_shape_fails():
    s = sd.status(data())
    s["skipped"] = ["ATL"]
    assert any("expected an object" in p for p in c.check("status.json", s))


def test_every_published_file_with_a_contract_is_listed():
    assert set(c.FILES) == {"data.json", "history.json", "status.json", "quality.json"}


def test_conditions_and_what_if_rows_are_checked_when_present():
    d = data()
    d["conditions"] = {"ATL": {"category": "VFR", "summary": "Calm", "watch": [], "observed_utc": None}}
    d["scenarios"] = [{"hub": "ATL", "now_pct": 12, "now_level": "Low",
                       "cases": [{"key": "fog", "label": "Fog", "pct": 24, "level": "Moderate", "change": 12}]}]
    assert c.check("data.json", d) == []
    d["conditions"]["ATL"]["watch"] = "wind"
    d["scenarios"][0]["cases"][0]["change"] = 1.5
    found = c.check("data.json", d)
    assert len(found) == 2 and any("conditions.ATL.watch" in p for p in found)


def test_require_lists_problems_together_and_caps_the_message():
    d = data()
    d["board"] = [dict(d["board"][0], local_hour=99) for _ in range(12)]
    with pytest.raises(c.ContractError) as e:
        c.require({"data.json": d})
    assert "and 4 more" in str(e.value)
    c.require({"data.json": data()})                      # a good file returns quietly


def test_docs_data_files_is_current_with_the_contract():
    from pathlib import Path
    doc = Path(__file__).resolve().parents[1] / "docs" / "data-files.md"
    if not doc.exists():
        pytest.skip("docs are not in the Docker image")
    assert doc.read_text() == c.markdown(), "run: PYTHONPATH=src python -m delay_radar.contracts"


def test_the_generated_doc_names_every_top_level_key_of_every_file():
    text = c.markdown()
    for name, spec in c.FILES.items():
        assert f"## {name}" in text
        for key in spec:
            assert f"| `{key}` |" in text


def test_describe_reads_in_plain_words():
    assert c.describe(c.Maybe(c.INT)) == "whole number or null"
    assert c.describe(c.ListOf(c.STR)) == "list of text"
    assert c.describe(c.MapOf(c.ListOf(c.STR))) == "object keyed by name, each list of text"


def test_the_per_flight_simple_rule_may_be_null_because_the_page_already_allows_it():
    d = data()
    d["per_flight"]["departures_before_departure"]["simple_rule"] = None
    assert c.check("data.json", d) == []
    d["per_flight"]["departures_before_departure"]["accuracy"] = None
    assert c.check("data.json", d) != []


def test_a_bad_hub_file_is_refused_by_require():
    import pytest
    with pytest.raises(c.ContractError, match="hubs/"):
        c.require({"hubs/ATL.json": {"hub": "ATL"}})


def test_the_generated_doc_lists_the_columns_of_both_csv_files():
    from delay_radar import site_data
    text = c.markdown()
    assert "## CSV files" in text
    for col in site_data.CSV_COLUMNS + site_data.HUB_CSV_COLUMNS:
        assert f"`{col}`" in text.split("## CSV files", 1)[1]
