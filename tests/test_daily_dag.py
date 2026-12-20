import ast
from pathlib import Path

import pytest

DAGS = Path(__file__).resolve().parents[1] / "dags"
FILE = DAGS / "delay_radar_daily.py"
pytestmark = pytest.mark.skipif(not FILE.exists(), reason="dags are not in this layout")


def test_the_file_parses_and_every_task_calls_a_daily_function_that_exists():
    from delay_radar import daily
    tree = ast.parse(FILE.read_text())
    called = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
              and isinstance(n.value, ast.Name) and n.value.id == "daily"}
    assert {"fetch_log", "validate", "build_warehouse", "export_day", "report"} <= called
    for name in called:
        assert hasattr(daily, name), name


def test_the_dag_has_the_settings_a_daily_job_needs():
    src = FILE.read_text()
    for needle in ('dag_id="delay_radar_daily"', 'schedule="0 7 * * *"', "catchup=False", "max_active_runs=1",
                   '"retries": 3', "retry_exponential_backoff"):
        assert needle in src, needle


def test_the_dag_loads_in_airflow_with_the_expected_shape():
    pytest.importorskip("airflow")
    from airflow.models import DagBag
    bag = DagBag(str(DAGS), include_examples=False)
    assert not bag.import_errors
    dag = bag.dags["delay_radar_daily"]
    assert [t.task_id for t in dag.topological_sort()] == ["fetch", "validate", "warehouse", "export", "report"]
    assert dag.get_task("report").upstream_task_ids == {"fetch", "export"}
    assert dag.get_task("warehouse").upstream_task_ids == {"fetch", "validate"}
    assert dag.get_task("export").upstream_task_ids == {"fetch", "warehouse"}


def test_the_export_and_report_tasks_use_the_runs_logical_date_so_a_backfill_works():
    src = FILE.read_text()
    assert "daily.export_day(path, ds)" in src and "daily.report(path, ds)" in src
