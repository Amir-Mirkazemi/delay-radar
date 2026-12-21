"""The dbt models against the Python tools. dbt and DuckDB are optional, so these skip without them."""
import random
import shutil
import sys
from pathlib import Path

import pandas as pd
import pytest

duckdb = pytest.importorskip("duckdb")
from delay_radar import log_export, usual  # noqa: E402
from delay_radar import warehouse as wh  # noqa: E402

if not (shutil.which("dbt") or Path(sys.executable).with_name("dbt").exists()) or not wh.PROJECT.exists():
    pytest.skip("dbt or the warehouse project is not available here", allow_module_level=True)

from tests.test_properties_more import random_log  # noqa: E402


def write_log(path, frame, extra=()):
    out = frame.copy()
    out["logged_at_utc"] = out["logged_at_utc"].dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    out.to_csv(path, index=False)
    with open(path, "a") as f:
        f.writelines(extra)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    folder = tmp_path_factory.mktemp("wh")
    log = random_log(random.Random(11))
    log = log[log["hub"].isin(["ATL", "DFW", "SEA"])]
    # the same damage the Python tools drop: a bad time, a bad direction, a risk out of range and a repeat
    damage = ["not-a-time,ATL,Delta,departure,0.2\n", "2026-12-02T00:00:00+00:00,ATL,Delta,sideways,0.2\n",
              "2026-12-02T00:00:00+00:00,ATL,Delta,arrival,1.7\n"]
    path = folder / "log.csv"
    write_log(path, log, damage)
    with open(path, "a") as f:
        f.write(open(path).read().splitlines()[1] + "\n")         # a repeat of the first reading
    db = folder / "w.duckdb"
    wh.build(path, db)
    return {"db": db, "log": path, "clean": pd.read_csv(path)}


def test_load_keeps_everything_as_text_and_counts_the_rows(tmp_path):
    p = tmp_path / "log.csv"
    p.write_text("logged_at_utc,hub,airline,direction,risk,extra\n2026-12-02T00:00:00+00:00,ATL,Delta,departure,0.2,x\n")
    counts = wh.load(p, tmp_path / "w.duckdb")
    assert counts == {"prediction_log": 1, "airports": 5, "airlines": 5, "source_checks": 0, "incidents": 0}
    assert wh.query("select typeof(risk) t from raw.prediction_log", tmp_path / "w.duckdb")["t"][0] == "VARCHAR"


def test_load_of_a_missing_log_is_an_empty_table(tmp_path):
    assert wh.load(tmp_path / "none.csv", tmp_path / "w.duckdb")["prediction_log"] == 0


def test_staging_drops_the_same_rows_the_python_tools_drop(built):
    from delay_radar import history
    py = history.load(built["log"])
    stg = wh.query("select count(*) n from analytics.stg_prediction_log", built["db"])["n"][0]
    assert stg == len(py.drop_duplicates(["logged_at_utc", "hub", "airline", "direction"]))


def test_the_daily_mart_matches_log_export_daily(built):
    from delay_radar import history
    py = log_export.daily(history.load(built["log"]))
    sql = wh.query("select * from analytics.mart_daily_hub order by date_utc, hub", built["db"])
    assert len(sql) == len(py)
    for col in ("runs", "readings", "mean_pct", "max_pct", "share_high_pct"):
        assert sql[col].astype(float).round(1).tolist() == pytest.approx(py[col].astype(float).round(1).tolist(), abs=0.11), col
    assert sql["hub"].tolist() == py["hub"].tolist()


def test_the_usual_mart_matches_usual_compare(built):
    from delay_radar import history
    py = {r["hub"]: r for r in usual.compare(history.load(built["log"]))}
    sql = wh.query("select * from analytics.mart_hub_vs_usual order by hub", built["db"])
    assert set(sql["hub"]) == set(py) and py
    for _, row in sql.iterrows():
        want = py[row["hub"]]
        assert (row["now_pct"], row["usual_pct"], row["days"], row["word"]) == (want["now_pct"], want["usual_pct"], want["days"], want["word"])


def test_the_levels_in_the_warehouse_match_the_pages_bands(built):
    from delay_radar.site_data import level_of_pct
    rows = wh.query("select worst_pct, level from analytics.fct_hub_runs", built["db"])
    assert rows["level"].tolist() == [level_of_pct(int(p)) for p in rows["worst_pct"]]


def test_a_dbt_test_failure_stops_the_build(tmp_path):
    p = tmp_path / "log.csv"
    p.write_text("logged_at_utc,hub,airline,direction,risk\n2026-12-02T00:00:00+00:00,ZZZ,Nobody,departure,0.2\n")
    with pytest.raises(RuntimeError, match="every_hub_has_an_airport"):
        wh.build(p, tmp_path / "w.duckdb")


def test_the_docs_target_writes_inside_the_warehouse_folder_and_never_sends_usage_stats():
    makefile = (wh.ROOT / "Makefile").read_text()
    line = next(ln for ln in makefile.splitlines() if "dbt docs generate" in ln)
    assert "--target-path target/docs" in line and "DBT_SEND_ANONYMOUS_USAGE_STATS=False" in line
    assert wh.dbt("parse").returncode == 0


def test_dbt_can_live_in_its_own_virtualenv(monkeypatch):
    monkeypatch.setenv("DELAY_RADAR_DBT", "/opt/dbt-venv/bin/dbt")
    cmd = wh.dbt_command("build")
    assert cmd[0] == "/opt/dbt-venv/bin/dbt" and cmd[1] == "build" and "--profiles-dir" in cmd


def test_source_freshness_warns_on_an_old_log_and_passes_a_new_one(tmp_path):
    from datetime import datetime, timedelta, timezone

    def freshness(hours_old):
        stamp = (datetime.now(timezone.utc) - timedelta(hours=hours_old)).strftime("%Y-%m-%dT%H:%M:%S+00:00")
        p = tmp_path / f"log{hours_old}.csv"
        p.write_text(f"logged_at_utc,hub,airline,direction,risk\n{stamp},ATL,Delta,departure,0.2\n")
        (tmp_path / "sources.csv").write_text(f"logged_at_utc,source,ok,seconds,error\n{stamp.replace('+00:00', 'Z')},weather,1,1.0,\n")
        db = tmp_path / f"w{hours_old}.duckdb"
        wh.load(p, db)
        return wh.dbt("source", "freshness", db=db)

    assert freshness(1).returncode == 0
    old = freshness(20)
    assert old.returncode != 0 and "ERROR STALE" in old.stdout
    warn = freshness(5)
    assert warn.returncode == 0 and "WARN" in warn.stdout


def test_the_freshness_target_exists_in_the_makefile():
    assert "warehouse-freshness:" in (wh.ROOT / "Makefile").read_text()


def test_load_brings_in_the_source_checks_and_incidents_kept_next_to_the_log(tmp_path):
    from datetime import datetime, timezone

    from delay_radar import incidents, sources
    log = tmp_path / "log.csv"
    log.write_text("logged_at_utc,hub,airline,direction,risk\n")
    sources.record(tmp_path / "sources.csv", "weather", True, 1.2, now=datetime(2026, 12, 20, 6, tzinfo=timezone.utc))
    sources.record(tmp_path / "sources.csv", "weather", False, 31.0, "504", now=datetime(2026, 12, 20, 7, tzinfo=timezone.utc))
    incidents.update(tmp_path / "incidents.csv", False, ["silent hubs: LAS"], datetime(2026, 12, 20, 7, tzinfo=timezone.utc))
    counts = wh.load(log, tmp_path / "w.duckdb")
    assert counts["source_checks"] == 2 and counts["incidents"] == 1
    assert wh.query("select ok from raw.source_checks order by logged_at_utc", tmp_path / "w.duckdb")["ok"].tolist() == ["1", "0"]


def test_the_reliability_mart_matches_the_python_summary(tmp_path):
    from datetime import datetime, timedelta, timezone

    from delay_radar import sources
    log = tmp_path / "log.csv"
    log.write_text("logged_at_utc,hub,airline,direction,risk\n")
    now = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    rng = random.Random(5)
    for i in range(60):
        sources.record(tmp_path / "sources.csv", rng.choice(["weather", "faa"]), rng.random() > 0.2,
                       rng.random() * 3, "504", now=now - timedelta(hours=i * 3))
    with open(tmp_path / "sources.csv", "a") as f:
        f.write("garbage,weather,1,1.0,\nnot-a-time,faa,1,1.0,\n2026-12-20T00:00:00Z,faa,2,1.0,\n")   # dropped
    db = tmp_path / "w.duckdb"
    wh.build(log, db)
    py = {s["source"]: s for s in sources.summary(sources.read(tmp_path / "sources.csv"), now, days=60)}
    sql = wh.query("select source, sum(checks) c, sum(ok_checks) o from analytics.mart_source_reliability group by 1", db)
    for _, r in sql.iterrows():
        assert (int(r["c"]), int(r["o"])) == (py[r["source"]]["checks"], py[r["source"]]["ok"])


def test_the_incident_mart_has_lengths_and_marks_open_ones(tmp_path):
    from datetime import datetime, timezone

    from delay_radar import incidents
    log = tmp_path / "log.csv"
    log.write_text("logged_at_utc,hub,airline,direction,risk\n")
    t = datetime(2026, 12, 20, 6, tzinfo=timezone.utc)
    incidents.update(tmp_path / "incidents.csv", False, ["a"], t)
    incidents.update(tmp_path / "incidents.csv", True, [], t.replace(hour=7))
    incidents.update(tmp_path / "incidents.csv", False, ["b"], t.replace(hour=9))
    db = tmp_path / "w.duckdb"
    wh.build(log, db)
    rows = wh.query("select minutes, is_open, problems from analytics.mart_incidents", db)
    assert rows["problems"].tolist() == ["b", "a"] and rows["is_open"].tolist() == [True, False]
    assert rows["minutes"].tolist()[1] == 60.0 and pd.isna(rows["minutes"][0])


def test_an_empty_feed_log_is_reported_rather_than_passed(tmp_path):
    """No feed checks at all cannot be called fresh. After the first live run the file exists."""
    p = tmp_path / "log.csv"
    p.write_text("logged_at_utc,hub,airline,direction,risk\n")
    wh.load(p, tmp_path / "w.duckdb")
    out = wh.dbt("source", "freshness", "--select", "source:raw.source_checks", db=tmp_path / "w.duckdb")
    assert out.returncode != 0


def test_even_empty_raw_tables_have_text_columns(tmp_path):
    """A bare empty frame gives NULL-typed columns, which breaks dbt unit tests and anything casting from them."""
    log = tmp_path / "log.csv"
    log.write_text("logged_at_utc,hub,airline,direction,risk\n")
    db = tmp_path / "w.duckdb"
    wh.load(log, db)
    types = wh.query("select table_name, data_type from information_schema.columns where table_schema = 'raw'", db)
    assert set(types["data_type"]) == {"VARCHAR"} and set(types["table_name"]) == set(wh.TABLES)


def test_the_dbt_unit_tests_pass_and_cover_the_cleaning_rules_and_the_band_edges(built):
    done = wh.dbt("test", "--select", "test_type:unit", db=built["db"])
    assert done.returncode == 0 and "PASS=4" in done.stdout, done.stdout[-800:]
    names = (wh.PROJECT / "models" / "unit_tests.yml").read_text()
    for needle in ("bands_start_at_15_and_30_percent", "staging_drops_damaged_log_rows", "daily_uptime_is_the_share"):
        assert needle in names
