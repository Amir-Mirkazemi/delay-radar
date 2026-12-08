import ast
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from delay_radar import pipeline
from delay_radar.ingest import bts_download

ROOT = Path(__file__).resolve().parents[1]


def test_weather_end_is_month_end_plus_one_day():
    assert pipeline.weather_end((2026, 8)) == "2026-09-01"
    assert pipeline.weather_end((2026, 12)) == "2027-01-01"
    assert pipeline.weather_end((2024, 2)) == "2024-03-01"      # leap year


def test_newest_month_uses_numeric_not_text_order(tmp_path):
    for m in (9, 10):
        (tmp_path / bts_download.filename(2025, m)).write_bytes(b"x")
    assert pipeline.newest_month(tmp_path) == (2025, 10)


def test_newest_month_errors_when_empty(tmp_path):
    with pytest.raises(SystemExit):
        pipeline.newest_month(tmp_path)


def test_refresh_weather_fetches_every_hub_through_newest_month(tmp_path, monkeypatch):
    (tmp_path / bts_download.filename(2026, 8)).write_bytes(b"x")
    calls = []
    monkeypatch.setattr(pipeline.iem, "fetch", lambda hub, s, e: calls.append((hub, s, e)))
    done = pipeline.refresh_weather(tmp_path, pause=0)
    assert sorted(done) == ["ATL", "DFW", "IAH", "LAS", "SEA"]
    assert {c[1:] for c in calls} == {("2023-08-31", "2026-09-01")}


def test_validate_raises_on_bad_data(tmp_path):
    p = tmp_path / "t.parquet"
    pd.DataFrame({"flight_date": [pd.Timestamp("2026-01-01")]}).to_parquet(p)
    with pytest.raises(Exception, match="missing columns"):
        pipeline.validate(p)


def test_dag_file_is_valid_and_wires_all_steps():
    src = (ROOT / "dags" / "delay_radar_monthly.py").read_text()
    tree = ast.parse(src)                                   # syntax check without Airflow
    funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    assert {"download_new", "refresh_weather", "build_training", "validate", "retrain_model"} <= funcs
    assert 'dag_id="delay_radar_monthly"' in src


def test_dag_loads_in_airflow_if_installed():
    pytest.importorskip("airflow")
    from airflow.models import DagBag
    bag = DagBag(str(ROOT / "dags"), include_examples=False)
    assert not bag.import_errors
    dag = bag.get_dag("delay_radar_monthly")
    assert [t.task_id for t in dag.topological_sort()] == [
        "download_new", "refresh_weather", "build_training", "validate", "retrain_model"]
