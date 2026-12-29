import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from delay_radar import api  # noqa: E402

HUB_DOC = {"schema_version": 1, "generated_at_utc": "2026-12-19T10:00:00Z", "hub": "ATL", "city": "Atlanta", "pct": 21,
           "level": "Moderate", "airlines": [], "what_if": None, "usual": None, "series": []}
DATA = {"generated_at_utc": "2026-12-19T10:00:00Z", "bands": {"low_below": 15, "high_from": 30},
        "hubs": [{"hub": "ATL", "city": "Atlanta", "pct": 21, "level": "Moderate", "extra": 1},
                 {"hub": "SEA", "city": "Seattle", "pct": 9, "level": "Low"}]}
QUALITY = {"ok": False, "problems": ["silent hubs: LAS"], "generated_at_utc": "2026-12-19T10:00:00Z", "log": {"runs": 44}}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    (tmp_path / "hubs").mkdir()
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps(HUB_DOC))
    (tmp_path / "data.json").write_text(json.dumps(DATA))
    (tmp_path / "quality.json").write_text(json.dumps(QUALITY))
    monkeypatch.setattr(api, "SITE", str(tmp_path))
    api._cache.clear()
    return TestClient(api.app)


def test_health_summarises_quality_json(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"ok": False, "problems": ["silent hubs: LAS"],
                                                 "generated_at_utc": "2026-12-19T10:00:00Z", "log_runs": 44}


def test_hub_list_only_returns_the_documented_fields(client):
    body = client.get("/v1/hubs").json()
    assert [h["hub"] for h in body["hubs"]] == ["ATL", "SEA"] and "extra" not in body["hubs"][0]


def test_one_hub_is_case_insensitive_and_bad_codes_are_rejected(client):
    assert client.get("/v1/hubs/atl").json()["city"] == "Atlanta"
    assert client.get("/v1/hubs/ZZZ").status_code == 404
    assert client.get("/v1/hubs/ATLANTA").status_code == 422
    assert client.get("/v1/hubs/A1B").status_code == 422


def test_responses_are_cached_for_a_minute(client, tmp_path):
    assert client.get("/v1/hubs").status_code == 200
    (tmp_path / "data.json").write_text("not json")          # would fail if it were read again
    assert client.get("/v1/hubs").status_code == 200
    api._cache.clear()
    assert client.get("/v1/hubs").status_code == 503


def test_daily_needs_a_built_warehouse_and_validates_the_range(client, monkeypatch, tmp_path):
    monkeypatch.setenv("DELAY_RADAR_WAREHOUSE", str(tmp_path / "none.duckdb"))
    assert client.get("/v1/hubs/ATL/daily").status_code == 503
    assert client.get("/v1/hubs/ATL/daily?days=0").status_code == 422
    assert client.get("/v1/hubs/ATL/daily?days=999").status_code == 422


def test_daily_reads_the_warehouse_oldest_first_and_cannot_be_injected(client, monkeypatch, tmp_path):
    pytest.importorskip("duckdb")
    from delay_radar import warehouse as wh
    db = tmp_path / "w.duckdb"
    con = wh.connect(db)
    con.execute("create schema analytics")
    con.execute("create table analytics.mart_daily_hub as select * from (values "
                "(date '2026-12-17','ATL',48,96,12.5,30.1,5.0),(date '2026-12-18','ATL',48,96,14.0,35.0,8.3)) "
                "t(date_utc,hub,runs,readings,mean_pct,max_pct,share_high_pct)")
    con.close()
    monkeypatch.setenv("DELAY_RADAR_WAREHOUSE", str(db))
    body = client.get("/v1/hubs/ATL/daily?days=7").json()
    assert [d["date_utc"] for d in body["days"]] == ["2026-12-17", "2026-12-18"] and body["days"][1]["max_pct"] == 35.0
    assert client.get("/v1/hubs/SEA/daily").status_code == 404
    assert client.get("/v1/hubs/AT'L/daily").status_code == 422


def test_model_endpoint_matches_the_saved_metrics():
    if not (Path(api.ROOT) / "models" / "registry.json").exists():
        pytest.skip("models are not in this layout")
    body = TestClient(api.app).get("/v1/model").json()
    saved = json.loads((api.ROOT / "models" / "live.json").read_text())
    assert body["auc"] == saved["auc"] and len(body["sha256"]) == 64


def test_the_openapi_document_describes_every_route(client):
    spec = client.get("/openapi.json").json()
    assert {"/health", "/v1/hubs", "/v1/hubs/{hub}", "/v1/hubs/{hub}/daily", "/v1/model"} <= set(spec["paths"])
    assert all(op.get("summary") for p in spec["paths"].values() for op in p.values())


ROOT = Path(__file__).resolve().parents[1]


def test_the_api_requirements_are_pinned_and_the_container_installs_them():
    if not (ROOT / "docker" / "api.Dockerfile").exists():
        pytest.skip("docker files are not in this layout")
    for line in (ROOT / "requirements-api.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            assert "==" in line, line
    text = (ROOT / "docker" / "api.Dockerfile").read_text()
    assert "requirements-api.txt" in text and "delay_radar.api:app" in text and "${PORT}" in text
    assert "models/live.json" in text and "models/registry.json" in text
    assert "live.joblib" not in text        # the API never loads the model, so the image does not carry it


def test_sources_and_incidents_come_from_quality_json(client, tmp_path):
    doc = {**QUALITY, "sources": [{"source": "weather", "checks": 3, "ok": 2, "uptime_pct": 66.7,
                                   "slowest_seconds": 1.5, "last_failure_utc": "2026-12-19T09:00:00Z"}],
           "incidents": [{"opened_utc": "2026-12-19T08:00:00Z", "closed_utc": None, "minutes": None,
                          "problems": ["silent hubs: LAS"]}]}
    (tmp_path / "quality.json").write_text(json.dumps(doc))
    api._cache.clear()
    s = client.get("/v1/sources").json()
    assert s["window_days"] == 7 and s["sources"][0]["uptime_pct"] == 66.7
    i = client.get("/v1/incidents").json()["incidents"]
    assert i[0]["closed_utc"] is None and i[0]["problems"] == ["silent hubs: LAS"]


def test_an_older_quality_file_without_the_new_keys_gives_empty_lists(client):
    assert client.get("/v1/sources").json()["sources"] == []
    assert client.get("/v1/incidents").json()["incidents"] == []


def test_good_answers_may_be_cached_for_a_minute_and_errors_never(client):
    assert client.get("/v1/hubs").headers["cache-control"] == "public, max-age=60"
    assert client.get("/v1/hubs/ATLANTA").headers["cache-control"] == "no-store"
    assert client.get("/v1/hubs/ZZZ").headers["cache-control"] == "no-store"


@pytest.mark.skipif(not (api.ROOT / "docs").exists(), reason="docs are not in the Docker image")
def test_the_saved_openapi_description_is_current():
    saved = json.loads((api.ROOT / "docs" / "openapi.json").read_text())
    assert saved == json.loads(json.dumps(api.app.openapi())), "run: python -m delay_radar.api"
    assert {"/health", "/v1/hubs", "/v1/hubs/{hub}", "/v1/hubs/{hub}/daily", "/v1/sources", "/v1/incidents",
            "/v1/model"} <= set(saved["paths"])


def test_the_freshness_objective_is_served_with_its_targets(client, tmp_path):
    doc = {**QUALITY, "slo": {"window_days": 7, "expected_slots": 336, "covered_slots": 330, "coverage_pct": 98.2,
                              "longest_gap_hours": 1.5, "met": True}}
    (tmp_path / "quality.json").write_text(json.dumps(doc))
    api._cache.clear()
    body = client.get("/v1/slo").json()
    assert body["coverage_pct"] == 98.2 and body["met"] is True
    assert body["target_coverage_pct"] == 95.0 and body["max_gap_hours"] == 3.0


def test_the_objective_is_a_clear_404_on_a_page_published_before_it_existed(client):
    r = client.get("/v1/slo")
    assert r.status_code == 404 and "before the freshness objective" in r.json()["detail"]


def test_livez_answers_without_reading_anything(client, tmp_path, monkeypatch):
    monkeypatch.setattr(api, "SITE", str(tmp_path / "no-such-folder"))          # the data is unreachable...
    api._cache.clear()
    assert client.get("/health").status_code == 404 or client.get("/health").status_code == 503
    r = client.get("/livez")                                                      # ...but the process is fine
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_the_container_and_the_terraform_probe_use_livez_not_health():
    if not (ROOT / "docker" / "api.Dockerfile").exists() or not (ROOT / "infra").exists():
        pytest.skip("docker and infra files are not in this layout")
    assert "/livez" in (ROOT / "docker" / "api.Dockerfile").read_text()
    tf = (ROOT / "infra" / "gcp" / "main.tf").read_text()
    assert tf.count('path = "/livez"') == 2 and "/health" not in tf


def test_hubs_can_be_filtered_by_band_in_any_case(client):
    assert [h["hub"] for h in client.get("/v1/hubs?level=Moderate").json()["hubs"]] == ["ATL"]
    assert [h["hub"] for h in client.get("/v1/hubs?level=low").json()["hubs"]] == ["SEA"]
    assert client.get("/v1/hubs?level=HIGH").json()["hubs"] == []
    assert len(client.get("/v1/hubs").json()["hubs"]) == 2


def test_an_unknown_band_is_a_422_that_names_the_choices(client):
    r = client.get("/v1/hubs?level=severe")
    assert r.status_code == 422 and "Low, Moderate or High" in r.json()["detail"]
    assert r.headers["cache-control"] == "no-store"


def test_summary_gives_the_outlook_the_average_and_the_highest_reading(client, tmp_path):
    doc = {**DATA, "outlook": "Atlanta is in the moderate band right now. The other 1 hub is Low.",
           "network": {"average_pct": 15, "level": "Moderate", "counts": {"Low": 2, "Moderate": 2, "High": 0}, "extra": 1},
           "highest": {"hub": "ATL", "airline": "Delta", "direction": "departure", "pct": 21, "level": "Moderate"}}
    (tmp_path / "data.json").write_text(json.dumps(doc))
    api._cache.clear()
    body = client.get("/v1/summary").json()
    assert body["outlook"].startswith("Atlanta is in the moderate band") and body["average_pct"] == 15
    assert body["counts"] == {"Low": 2, "Moderate": 2, "High": 0} and body["highest"]["airline"] == "Delta"
    assert "extra" not in body


def test_summary_is_still_an_answer_when_no_hub_could_be_scored(client):
    body = client.get("/v1/summary").json()           # the fixture has no network section
    assert body["outlook"] is None and body["average_pct"] is None and body["highest"] is None
    assert body["counts"] == {"Low": 0, "Moderate": 0, "High": 0}


def test_week_is_served_from_the_hub_file_and_404s_until_there_is_history(client, tmp_path):
    week = {"days": 6, "runs": 288, "mean_pct": 11, "max_pct": 40, "share_high_pct": 4,
            "calmest_hour_utc": 3, "busiest_hour_utc": 18}
    assert client.get("/v1/hubs/ATL/week").status_code == 404              # the fixture file has no week
    assert "two days" in client.get("/v1/hubs/atl/week").json()["detail"]
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps({**HUB_DOC, "week": week}))
    api._cache.clear()
    assert client.get("/v1/hubs/atl/week").json() == {"hub": "ATL", "generated_at_utc": "2026-12-19T10:00:00Z", **week}
    assert client.get("/v1/hubs/ATLANTA/week").status_code == 422


def test_a_good_answer_has_an_etag_and_a_matching_request_gets_a_304_with_no_body(client):
    first = client.get("/v1/hubs")
    tag = first.headers["etag"]
    assert tag.startswith('"') and len(tag) == 18
    again = client.get("/v1/hubs", headers={"If-None-Match": tag})
    assert again.status_code == 304 and again.content == b""
    assert again.headers["etag"] == tag and again.headers["cache-control"] == "public, max-age=60"
    assert client.get("/v1/hubs", headers={"If-None-Match": '"other", ' + tag}).status_code == 304
    assert client.get("/v1/hubs", headers={"If-None-Match": '"nope"'}).status_code == 200


def test_the_etag_changes_when_the_answer_changes_and_errors_have_none(client, tmp_path):
    before = client.get("/v1/hubs").headers["etag"]
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "hubs": DATA["hubs"][:1]}))
    api._cache.clear()
    assert client.get("/v1/hubs").headers["etag"] != before
    bad = client.get("/v1/hubs/ZZZ")
    assert "etag" not in bad.headers and bad.headers["cache-control"] == "no-store"


def test_every_response_carries_a_request_id_and_a_good_caller_id_is_kept(client):
    made = client.get("/v1/hubs").headers["x-request-id"]
    assert len(made) == 16 and made.isalnum()
    assert client.get("/v1/hubs", headers={"X-Request-ID": "run-42.a_b"}).headers["x-request-id"] == "run-42.a_b"
    assert client.get("/v1/hubs/ZZZ", headers={"X-Request-ID": "err-1"}).headers["x-request-id"] == "err-1"
    assert client.get("/v1/hubs/ATLANTA").headers["x-request-id"]            # a 422 has one too


def test_an_unsafe_or_long_request_id_is_replaced_not_echoed(client):
    for bad in ("has space", "semi;colon", "x" * 65, "a<b>"):
        got = client.get("/v1/hubs", headers={"X-Request-ID": bad}).headers["x-request-id"]
        assert got != bad and len(got) == 16
    assert client.get("/v1/hubs", headers={"X-Request-ID": ""}).headers["x-request-id"]


def test_origins_are_split_trimmed_and_blanks_dropped():
    assert api.cors_origins(None) == [] and api.cors_origins("") == [] and api.cors_origins(" , ") == []
    assert api.cors_origins("https://a.example, https://b.example,") == ["https://a.example", "https://b.example"]


def test_cors_is_off_unless_origins_are_named():
    from fastapi import FastAPI
    plain = FastAPI()
    assert api.add_cors(plain, []) is False
    assert plain.user_middleware == []


def test_a_named_origin_may_read_and_others_get_no_cors_headers():
    from fastapi import FastAPI
    app2 = FastAPI()

    @app2.get("/x")
    def x():
        return {"ok": True}

    assert api.add_cors(app2, ["https://a.example"]) is True
    c2 = TestClient(app2)
    ok = c2.get("/x", headers={"Origin": "https://a.example"})
    assert ok.headers["access-control-allow-origin"] == "https://a.example"
    assert "etag" in ok.headers.get("access-control-expose-headers", "").lower()
    assert "access-control-allow-origin" not in c2.get("/x", headers={"Origin": "https://evil.example"}).headers
    pre = c2.options("/x", headers={"Origin": "https://a.example", "Access-Control-Request-Method": "POST"})
    assert pre.status_code == 400                                        # only GET is allowed


def test_the_real_app_has_no_cors_by_default(client):
    assert "access-control-allow-origin" not in client.get("/v1/hubs", headers={"Origin": "https://a.example"}).headers


def test_version_names_the_api_the_schema_the_build_and_the_model(client, tmp_path):
    (tmp_path / "status.json").write_text(json.dumps({"schema_version": 1, "build": {"commit": "abc1234"}}))
    body = client.get("/v1/version").json()
    assert body["api_version"] == "1" and body["data_schema_version"] == 1 and body["site_commit"] == "abc1234"
    assert len(body["model_sha256"]) == 64
    (tmp_path / "status.json").write_text(json.dumps({"schema_version": 1, "build": {"commit": None}}))
    api._cache.clear()
    assert client.get("/v1/version").json()["site_commit"] is None


def test_readings_are_the_hub_files_series_and_empty_when_the_log_is_young(client, tmp_path):
    assert client.get("/v1/hubs/atl/readings").json() == {"hub": "ATL", "generated_at_utc": "2026-12-19T10:00:00Z", "series": []}
    series = [{"airline": "Delta", "direction": "departure",
               "readings": [{"time_utc": "2026-12-19T09:30:00Z", "risk_pct": 18}, {"time_utc": "2026-12-19T10:00:00Z", "risk_pct": 21, "x": 1}]}]
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps({**HUB_DOC, "series": series}))
    api._cache.clear()
    body = client.get("/v1/hubs/ATL/readings").json()
    assert [r["risk_pct"] for r in body["series"][0]["readings"]] == [18, 21] and "x" not in body["series"][0]["readings"][1]
    assert client.get("/v1/hubs/ZZZ/readings").status_code == 404
    assert client.get("/v1/hubs/ATLANTA/readings").status_code == 422


def test_hubs_can_be_sorted_by_risk_or_city_and_a_bad_sort_is_rejected(client):
    assert [h["hub"] for h in client.get("/v1/hubs?sort=risk").json()["hubs"]] == ["ATL", "SEA"]
    assert [h["hub"] for h in client.get("/v1/hubs?sort=city").json()["hubs"]] == ["ATL", "SEA"]
    assert [h["hub"] for h in client.get("/v1/hubs").json()["hubs"]] == ["ATL", "SEA"]
    assert client.get("/v1/hubs?sort=best").status_code == 422


def test_sorting_by_risk_breaks_ties_by_hub_code():
    rows = [{"hub": "SEA", "pct": 20, "city": "Seattle"}, {"hub": "ATL", "pct": 20, "city": "Atlanta"},
            {"hub": "LAS", "pct": 31, "city": "Las Vegas"}]
    assert [h["hub"] for h in sorted(rows, key=api.SORTS["risk"])] == ["LAS", "ATL", "SEA"]


def test_bands_say_where_each_level_starts(client):
    assert client.get("/v1/bands").json() == {"low_below": 15, "high_from": 30, "levels": ["Low", "Moderate", "High"]}


def test_compare_ranks_the_hubs_and_gives_the_gap(client):
    body = client.get("/v1/compare?hubs=sea,ATL").json()
    assert [h["hub"] for h in body["hubs"]] == ["SEA", "ATL"]          # in the order asked
    assert (body["highest"], body["lowest"], body["spread_pts"]) == ("ATL", "SEA", 12)


def test_compare_needs_two_to_five_known_hubs(client):
    assert client.get("/v1/compare").status_code == 422
    assert client.get("/v1/compare?hubs=ATL").status_code == 422
    assert client.get("/v1/compare?hubs=ATL,atl").status_code == 422        # the same hub twice is one hub
    assert client.get("/v1/compare?hubs=ATL,SEA,A1B").status_code == 422
    assert client.get("/v1/compare?hubs=ATL,ZZZ").status_code == 404
    assert "ZZZ" in client.get("/v1/compare?hubs=ATL,ZZZ").json()["detail"]


def test_network_returns_the_summary_without_the_trend_line(client, tmp_path):
    assert client.get("/v1/network").status_code == 404                # the small test board has none
    net = {"average_pct": 15, "level": "Moderate", "counts": {"Low": 1, "Moderate": 1, "High": 0}, "readings": 2,
           "calmest": {"hub": "SEA", "airline": "Alaska", "direction": "arrival", "pct": 9, "level": "Low"},
           "trend": [1, 2, 3]}
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "network": net}))
    api._cache.clear()
    body = client.get("/v1/network").json()
    assert body["average_pct"] == 15 and body["calmest"]["hub"] == "SEA" and "trend" not in body


def test_usual_and_what_if_come_from_the_hub_file_and_are_404_when_absent(client, tmp_path):
    assert client.get("/v1/hubs/ATL/usual").status_code == 404
    assert client.get("/v1/hubs/ATL/what-if").status_code == 404
    doc = {**HUB_DOC, "usual": {"usual_pct": 15, "days": 4, "change": 6, "word": "higher than usual"},
           "what_if": [{"key": "fog", "label": "Dense fog", "pct": 30, "level": "High", "change": 9, "extra": 1}]}
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps(doc))
    api._cache.clear()
    usual = client.get("/v1/hubs/atl/usual").json()
    assert usual["usual_pct"] == 15 and usual["pct"] == 21 and usual["word"] == "higher than usual"
    what_if = client.get("/v1/hubs/ATL/what-if").json()
    assert what_if["scenarios"] == [{"key": "fog", "label": "Dense fog", "pct": 30, "level": "High", "change": 9}]
    assert "not a forecast" in what_if["note"]
    assert client.get("/v1/hubs/A1B/usual").status_code == 422


def test_a_503_says_when_to_try_again_and_a_404_does_not(client, tmp_path):
    (tmp_path / "data.json").write_text("not json")
    api._cache.clear()
    r = client.get("/v1/hubs")
    assert r.status_code == 503 and r.headers["retry-after"] == "60" and r.headers["cache-control"] == "no-store"
    assert "retry-after" not in client.get("/v1/hubs/ZZZ").headers


def test_airlines_at_a_hub_drop_the_trend_and_keep_both_directions(client, tmp_path):
    row = {"hub": "ATL", "airline": "Delta", "local_hour": 14, "faa_program": False,
           "departure": {"pct": 20, "level": "Moderate"}, "arrival": {"pct": 12, "level": "Low"},
           "trend": {"departure": [1, 2], "arrival": [3, 4]}, "change_3h": {"departure": 1, "arrival": 2}}
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps({**HUB_DOC, "airlines": [row]}))
    api._cache.clear()
    body = client.get("/v1/hubs/atl/airlines").json()
    assert body["hub"] == "ATL" and list(body["airlines"][0]) == ["airline", "local_hour", "faa_program",
                                                                  "departure", "arrival"]
    assert body["airlines"][0]["arrival"] == {"pct": 12, "level": "Low"}
    assert client.get("/v1/hubs/ZZZ/airlines").status_code == 404
    assert client.get("/v1/hubs/A1B/airlines").status_code == 422


def test_min_pct_keeps_hubs_at_or_above_it_and_combines_with_level(client):
    assert [h["hub"] for h in client.get("/v1/hubs?min_pct=21").json()["hubs"]] == ["ATL"]       # 21 counts
    assert [h["hub"] for h in client.get("/v1/hubs?min_pct=22").json()["hubs"]] == []
    assert [h["hub"] for h in client.get("/v1/hubs?min_pct=5&level=low").json()["hubs"]] == ["SEA"]
    assert client.get("/v1/hubs?min_pct=-1").status_code == 422
    assert client.get("/v1/hubs?min_pct=101").status_code == 422


def test_the_root_points_at_the_docs_and_every_start_here_path_is_a_real_route(client):
    body = client.get("/").json()
    assert body["docs"] == "/docs" and body["api_version"] == "1"
    assert client.get(body["openapi"]).status_code == 200
    routes = {r.path for r in api.app.routes}
    for path in body["start_here"]:
        assert path.split("?")[0] in routes, path


def test_every_answer_says_not_to_sniff_the_type_even_a_304_and_an_error(client):
    ok = client.get("/v1/hubs")
    assert ok.headers["x-content-type-options"] == "nosniff"
    again = client.get("/v1/hubs", headers={"If-None-Match": ok.headers["etag"]})
    assert again.status_code == 304 and again.headers["x-content-type-options"] == "nosniff"
    assert client.get("/v1/hubs/ZZZ").headers["x-content-type-options"] == "nosniff"


def test_readings_can_be_limited_to_one_airline_case_insensitively(client, tmp_path):
    def s(airline, direction):
        return {"airline": airline, "direction": direction,
                "readings": [{"time_utc": "2026-12-19T10:00:00Z", "risk_pct": 21}]}
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps(
        {**HUB_DOC, "series": [s("Delta", "departure"), s("Delta", "arrival"), s("Other", "departure")]}))
    api._cache.clear()
    both = client.get("/v1/hubs/ATL/readings?airline=delta").json()["series"]
    assert [x["direction"] for x in both] == ["departure", "arrival"] and {x["airline"] for x in both} == {"Delta"}
    assert len(client.get("/v1/hubs/ATL/readings").json()["series"]) == 3
    missing = client.get("/v1/hubs/ATL/readings?airline=Nobody")
    assert missing.status_code == 404 and "Nobody" in missing.json()["detail"]


def test_hours_keeps_only_the_newest_readings_measured_from_the_latest_one(client, tmp_path):
    times = ["2026-12-19T04:00:00Z", "2026-12-19T07:30:00Z", "2026-12-19T09:30:00Z", "2026-12-19T10:00:00Z"]
    series = [{"airline": "Delta", "direction": "departure",
               "readings": [{"time_utc": t, "risk_pct": 10 + i} for i, t in enumerate(times)]}]
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps({**HUB_DOC, "series": series}))
    api._cache.clear()
    kept = lambda q: [r["time_utc"] for r in client.get(f"/v1/hubs/ATL/readings{q}").json()["series"][0]["readings"]]  # noqa: E731
    assert kept("") == times
    assert kept("?hours=3") == times[1:]                     # newer than 07:00, so 07:30 stays and 04:00 goes
    assert kept("?hours=1") == times[2:]                     # newer than 09:00: 09:30 and 10:00
    assert kept("?hours=24") == times
    assert client.get("/v1/hubs/ATL/readings?hours=0").status_code == 422
    assert client.get("/v1/hubs/ATL/readings?hours=25").status_code == 422


def test_compare_with_five_hubs_and_ties_and_the_order_asked(client, tmp_path):
    hubs = [{"hub": h, "city": h, "pct": p, "level": "Moderate"} for h, p in
            [("ATL", 20), ("DFW", 20), ("IAH", 25), ("LAS", 5), ("SEA", 5)]]
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "hubs": hubs}))
    api._cache.clear()
    body = client.get("/v1/compare?hubs=SEA,LAS,IAH,DFW,ATL").json()
    assert [h["hub"] for h in body["hubs"]] == ["SEA", "LAS", "IAH", "DFW", "ATL"]
    assert body["highest"] == "IAH" and body["spread_pts"] == 20
    assert body["lowest"] == "SEA"                                      # a tie at the bottom goes to the later code
    assert client.get("/v1/compare?hubs=ATL,DFW,IAH,LAS,SEA,ABQ").status_code == 422      # six is one too many
    assert client.get("/v1/compare?hubs=ATL,DFW,IAH,LAS,SEA,ATL").status_code == 200     # a repeat is not a sixth


def test_sorting_and_filtering_hubs_together(client, tmp_path):
    hubs = [{"hub": h, "city": c, "pct": p, "level": lv} for h, c, p, lv in
            [("ATL", "Atlanta", 20, "Moderate"), ("DFW", "Dallas", 35, "High"), ("LAS", "Las Vegas", 31, "High"),
             ("SEA", "Seattle", 9, "Low")]]
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "hubs": hubs}))
    api._cache.clear()
    got = lambda q: [h["hub"] for h in client.get("/v1/hubs" + q).json()["hubs"]]  # noqa: E731
    assert got("?level=high&sort=risk") == ["DFW", "LAS"]
    assert got("?level=high&sort=city") == ["DFW", "LAS"]
    assert got("?sort=city") == ["ATL", "DFW", "LAS", "SEA"]
    assert got("?min_pct=20&sort=risk") == ["DFW", "LAS", "ATL"]
    assert got("?level=low&min_pct=10") == []


def test_movers_ranks_the_three_hour_changes_and_takes_a_count(client, tmp_path):
    def r(hub, dep, change):
        return {"hub": hub, "airline": "X", "departure": {"pct": dep, "level": "Low"},
                "arrival": {"pct": 5, "level": "Low"}, "change_3h": {"departure": change, "arrival": 0}}
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "board": [r("ATL", 10, 5), r("SEA", 12, 9), r("LAS", 8, -6)]}))
    api._cache.clear()
    body = client.get("/v1/movers?n=1").json()
    assert body["window_hours"] == 3
    assert [m["hub"] for m in body["rising"]] == ["SEA"] and [m["hub"] for m in body["falling"]] == ["LAS"]
    assert [m["hub"] for m in client.get("/v1/movers").json()["rising"]] == ["SEA", "ATL"]
    assert client.get("/v1/movers?n=0").status_code == 422 and client.get("/v1/movers?n=11").status_code == 422
    assert client.get("/v1/movers").headers["etag"]


def test_the_hub_document_types_its_core_fields_and_passes_the_rest_through(client, tmp_path):
    doc = {**HUB_DOC, "schema_version": 1, "summary": "ok", "week": {"days": 3}, "airlines": [{"airline": "Delta"}]}
    (tmp_path / "hubs" / "ATL.json").write_text(json.dumps(doc))
    api._cache.clear()
    body = client.get("/v1/hubs/ATL").json()
    assert body["week"] == {"days": 3} and body["airlines"] == [{"airline": "Delta"}] and body["summary"] == "ok"
    assert (body["hub"], body["city"], body["pct"], body["level"]) == ("ATL", "Atlanta", 21, "Moderate")
    assert client.get("/livez").json() == {"status": "ok"}


def test_streaks_are_listed_longest_first_and_per_hub(client, tmp_path):
    streaks = [{"hub": "ATL", "level": "Low", "pct": 9, "since_utc": "2026-12-19 08:00", "hours": 2.0},
               {"hub": "SEA", "level": "High", "pct": 33, "since_utc": "2026-12-19 02:00", "hours": 8.0}]
    (tmp_path / "data.json").write_text(json.dumps({**DATA, "streaks": streaks}))
    (tmp_path / "hubs" / "SEA.json").write_text(json.dumps(
        {**HUB_DOC, "hub": "SEA", "streak": {k: v for k, v in streaks[1].items() if k != "hub"}}))
    api._cache.clear()
    assert [s["hub"] for s in client.get("/v1/streaks").json()["streaks"]] == ["SEA", "ATL"]
    one = client.get("/v1/hubs/sea/streak").json()
    assert one["hub"] == "SEA" and one["hours"] == 8.0 and one["level"] == "High"
    assert client.get("/v1/hubs/ATL/streak").status_code == 404          # that hub file has no streak
    assert client.get("/v1/hubs/A1B/streak").status_code == 422


def test_every_answer_points_at_the_docs_and_the_machine_readable_description(client):
    for path in ("/v1/hubs", "/v1/hubs/ZZZ", "/livez"):
        link = client.get(path).headers["link"]
        assert '</docs>; rel="service-doc"' in link and '</openapi.json>; rel="service-desc"' in link
    assert client.get("/docs").status_code == 200 and client.get("/openapi.json").status_code == 200


def test_streaks_are_an_empty_list_when_the_board_has_none(client, tmp_path):
    (tmp_path / "data.json").write_text(json.dumps({k: v for k, v in DATA.items() if k != "streaks"}))
    api._cache.clear()
    body = client.get("/v1/streaks").json()
    assert body["streaks"] == [] and body["generated_at_utc"] == DATA["generated_at_utc"]


def test_the_movers_count_is_checked_and_defaults_to_a_short_list(client):
    assert client.get("/v1/movers?n=0").status_code == 422
    assert client.get("/v1/movers?n=abc").status_code == 422
    assert client.get("/v1/movers").status_code == 200
