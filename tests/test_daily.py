import json
import random

import pytest

duckdb = pytest.importorskip("duckdb")
from delay_radar import daily  # noqa: E402
from delay_radar import warehouse as wh  # noqa: E402
from tests.test_warehouse import random_log, write_log  # noqa: E402


@pytest.fixture()
def log(tmp_path):
    frame = random_log(random.Random(5))
    path = tmp_path / "source.csv"
    write_log(path, frame[frame["hub"].isin(["ATL", "DFW", "SEA"])])
    return path


def test_fetch_copies_a_local_log_and_checks_it_looks_like_one(tmp_path, log):
    got = daily.fetch_log(str(log), tmp_path / "work")
    assert open(got).read() == log.read_text()
    bad = tmp_path / "bad.csv"
    bad.write_text("<html>not found</html>\n")
    with pytest.raises(daily.DailyError, match="does not look like the prediction log"):
        daily.fetch_log(str(bad), tmp_path / "work2")
    assert not (tmp_path / "work2" / "log.csv").exists() and not list((tmp_path / "work2").glob("*.tmp"))


def test_a_failed_download_leaves_yesterdays_file_alone(tmp_path, log):
    daily.fetch_log(str(log), tmp_path / "work")
    before = (tmp_path / "work" / "log.csv").read_text()
    junk = tmp_path / "junk.csv"
    junk.write_text("garbage\n")
    with pytest.raises(daily.DailyError):
        daily.fetch_log(str(junk), tmp_path / "work")
    assert (tmp_path / "work" / "log.csv").read_text() == before


def test_validate_reports_small_problems_and_stops_for_big_ones(tmp_path, log):
    facts = daily.validate(str(log))
    assert facts["usable_rows"] > 0 and facts["bad_rows"] == 0
    damaged = tmp_path / "damaged.csv"
    damaged.write_text(log.read_text() + "\n".join(["nope,ATL,Delta,departure,0.1"] * 5000) + "\n")
    with pytest.raises(daily.DailyError, match="damaged"):
        daily.validate(str(damaged))
    empty = tmp_path / "empty.csv"
    empty.write_text("logged_at_utc,hub,airline,direction,risk\n")
    with pytest.raises(daily.DailyError, match="no usable rows"):
        daily.validate(str(empty))


def test_the_whole_day_runs_and_can_be_run_again(tmp_path, log):
    db, work = tmp_path / "w.duckdb", tmp_path / "work"
    path = daily.fetch_log(str(log), work)
    day = "2026-12-03"
    counts = daily.build_warehouse(path, db)
    assert counts["prediction_log"] > 0
    first = daily.export_day(path, day, work / "exports")
    second = daily.export_day(path, day, work / "exports")
    assert first == second and first["readings"] > 0
    import pandas as pd
    assert len(pd.read_parquet(first["path"])) == first["readings"]
    out = daily.report(path, day, work, db)
    doc = json.loads(open(out["path"]).read())
    assert doc["day"] == day and doc["warehouse_daily"] and doc["log"]["runs"] > 0
    assert set(out) == {"path", "ok", "problems"}


def test_a_bad_backfill_date_fails_loudly(tmp_path, log):
    with pytest.raises(ValueError):
        daily.export_day(str(log), "2026-13-45", tmp_path)


def test_a_failing_dbt_test_stops_the_day(tmp_path):
    path = tmp_path / "log.csv"
    path.write_text("logged_at_utc,hub,airline,direction,risk\n2026-12-02T00:00:00+00:00,ZZZ,Nobody,departure,0.2\n")
    with pytest.raises(daily.DailyError, match="dbt build failed"):
        daily.build_warehouse(str(path), tmp_path / "w.duckdb")
    assert wh.PROJECT.exists()


def test_the_whole_pipeline_runs_in_one_call_without_airflow(tmp_path, log):
    out = daily.run("2026-12-03", str(log), tmp_path / "work")
    assert out["day"] == "2026-12-03" and out["exported"]["readings"] > 0 and out["report"]["path"].endswith("report-2026-12-03.json")
    assert (tmp_path / "work" / "warehouse.duckdb").exists()
    again = daily.run("2026-12-03", str(log), tmp_path / "work")
    assert again["exported"] == out["exported"]


def test_the_default_day_is_yesterday_in_utc(tmp_path, log, monkeypatch):
    seen = {}
    monkeypatch.setattr(daily, "export_day", lambda path, day, out_dir=None: seen.setdefault("day", day) and {"readings": 0})
    monkeypatch.setattr(daily, "report", lambda *a, **k: {"path": "x", "ok": True, "problems": []})
    monkeypatch.setattr(daily, "build_warehouse", lambda *a, **k: {})
    from datetime import datetime, timedelta, timezone
    daily.run(None, str(log), tmp_path / "work")
    assert seen["day"] == (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
