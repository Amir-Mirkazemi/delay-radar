import json

import pandas as pd

from delay_radar import contracts, health
from delay_radar import live_model as lm
from tests.test_live_model import fake


def write_log(path, rows):
    path.write_text("logged_at_utc,hub,airline,direction,risk\n" + "\n".join(rows) + "\n")


def runs(n, hubs=("ATL", "SEA"), start="2026-12-18 00:00"):
    t0 = pd.Timestamp(start, tz="UTC")
    out = []
    for i in range(n):
        for hub in hubs:
            for d in ("departure", "arrival"):
                out.append(f"{(t0 + pd.Timedelta(minutes=30 * i)).isoformat()},{hub},Delta,{d},{0.1 + 0.001 * i}")
    return out


def test_a_clean_log_is_ok_and_meets_the_contract(tmp_path):
    write_log(tmp_path / "log.csv", runs(40))
    doc = health.document("2026-12-18 12:00", tmp_path / "log.csv", ["ATL", "SEA"])
    assert doc["ok"] and doc["problems"] == [] and doc["log"]["runs"] == 40
    assert doc["model"]["checksum_ok"] is None
    assert contracts.check("quality.json", json.loads(json.dumps(doc))) == []


def test_every_kind_of_trouble_is_named(tmp_path):
    rows = runs(10) + ["not-a-time,ATL,Delta,departure,0.2"] + runs(1, start="2026-12-18 09:00")
    write_log(tmp_path / "log.csv", rows)
    doc = health.document("t", tmp_path / "log.csv", ["ATL", "SEA", "LAS"])
    text = "; ".join(doc["problems"])
    assert not doc["ok"] and "bad log rows" in text and "gaps between runs" in text
    assert "silent hubs: LAS" in text


def test_a_missing_log_is_not_a_crash(tmp_path):
    doc = health.document("t", tmp_path / "none.csv", ["ATL"])
    assert doc["log"]["rows"] == 0 and doc["drift"]["verdict"] == "not enough data"


def test_a_model_that_no_longer_matches_its_record_is_a_problem(tmp_path):
    lm.train_and_save(fake(), tmp_path)
    write_log(tmp_path / "log.csv", runs(5))
    ok = health.document("t", tmp_path / "log.csv", model_path=tmp_path / "live.joblib")
    assert ok["model"]["checksum_ok"] is True
    with open(tmp_path / "live.joblib", "ab") as f:
        f.write(b"x")
    bad = health.document("t", tmp_path / "log.csv", model_path=tmp_path / "live.joblib")
    assert bad["model"]["checksum_ok"] is False and "checksum" in "; ".join(bad["problems"])


def test_the_badge_is_green_when_healthy_and_names_the_first_problem_when_not():
    ok = health.badge({"ok": True, "problems": []})
    assert ok == {"schemaVersion": 1, "label": "data quality", "message": "healthy", "color": "brightgreen"}
    bad = health.badge({"ok": False, "problems": ["2 gaps between runs", "silent hubs: LAS"]})
    assert bad["message"] == "2 gaps between runs (+1)" and bad["color"] == "orange"
    assert health.badge({"ok": False, "problems": []})["message"] == "needs a look"


def test_source_reliability_is_in_the_document_but_is_never_a_problem(tmp_path):
    from datetime import datetime, timezone

    from delay_radar import sources
    write_log(tmp_path / "log.csv", runs(40))
    for ok in (True, False, True):
        sources.record(tmp_path / "sources.csv", "weather", ok, 1.2, "" if ok else "504", now=datetime.now(timezone.utc))
    doc = health.document("2026-12-18 12:00", tmp_path / "log.csv", ["ATL", "SEA"], None, tmp_path / "sources.csv")
    assert doc["ok"] and doc["problems"] == []
    assert doc["sources"][0]["source"] == "weather" and doc["sources"][0]["uptime_pct"] == 66.7
    assert contracts.check("quality.json", json.loads(json.dumps(doc))) == []
    assert health.document("t", tmp_path / "log.csv", ["ATL", "SEA"])["sources"] == []


def test_the_freshness_objective_is_reported_and_never_a_problem(tmp_path):
    from datetime import datetime, timezone
    write_log(tmp_path / "log.csv", runs(40))               # 20 hours of runs ending 2026-12-18 19:30
    doc = health.document("2026-12-18 20:00", tmp_path / "log.csv", ["ATL", "SEA"],
                          now=datetime(2026, 12, 18, 20, 0, tzinfo=timezone.utc))
    assert doc["slo"]["coverage_pct"] == 100.0 and doc["slo"]["met"] is True and doc["ok"]
    assert contracts.check("quality.json", json.loads(json.dumps(doc))) == []
    quiet = health.document("t", tmp_path / "none.csv", ["ATL"])
    assert quiet["slo"]["coverage_pct"] is None and quiet["ok"] is not None
