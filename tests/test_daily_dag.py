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


ROOT = DAGS.parent
needs_repo = pytest.mark.skipif(not (ROOT / "docker-compose.yaml").exists(), reason="compose files are not in the Docker image")


@needs_repo
def test_compose_builds_an_image_with_dbt_in_its_own_environment_and_mounts_what_the_dags_need():
    import yaml
    svc = yaml.safe_load((ROOT / "docker-compose.yaml").read_text())["services"]["airflow"]
    assert svc["build"]["dockerfile"] == "docker/airflow.Dockerfile" and (ROOT / svc["build"]["dockerfile"]).exists()
    mounts = " ".join(svc["volumes"])
    for needed in ("./dags:", "./src:", "./warehouse:", "./data:", "./models:", "./config.yaml:"):
        assert needed in mounts, needed
    assert svc["environment"]["DELAY_RADAR_WORK"].startswith("/opt/airflow/project/data/")


@needs_repo
def test_the_airflow_image_installs_the_pinned_warehouse_requirements_in_a_separate_venv():
    text = (ROOT / "docker" / "airflow.Dockerfile").read_text()
    assert "requirements-warehouse.txt" in text and (ROOT / "requirements-warehouse.txt").exists()
    assert "python -m venv /opt/airflow/dbt-venv" in text and "DELAY_RADAR_DBT=/opt/airflow/dbt-venv/bin/dbt" in text
    for line in (ROOT / "requirements-warehouse.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            assert "==" in line, line


@needs_repo
def test_the_compose_comment_shows_a_backfill_command_for_a_dag_that_exists():
    text = (ROOT / "docker-compose.yaml").read_text()
    assert "airflow dags backfill delay_radar_daily" in text


@needs_repo
def test_the_pipeline_image_runs_the_one_call_entry_point_with_dbt_and_the_project_files():
    text = (ROOT / "docker" / "pipeline.Dockerfile").read_text()
    assert "python -m delay_radar.daily" in text and "COPY warehouse ./warehouse" in text
    assert "requirements-warehouse.txt" in text and "DELAY_RADAR_WORK=/data/daily" in text


@pytest.mark.parametrize("name", ["delay_radar_daily.py", "delay_radar_monthly.py"])
def test_both_dags_alert_once_their_retries_are_used_up(name):
    src = (DAGS / name).read_text()
    assert '"on_failure_callback": notify_failure' in src
    assert "alert.airflow_failure(context)" in src
    assert "from delay_radar import alert" in src.split("def notify_failure")[1].split("@dag")[0]   # imported inside, not at parse time


def test_the_callback_is_loaded_by_airflow_and_calls_the_alert_module(monkeypatch):
    pytest.importorskip("airflow")
    import os

    from airflow.models import DagBag
    from delay_radar import alert
    seen = []
    monkeypatch.setattr(alert, "airflow_failure", lambda context: seen.append(context))
    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {}
    for dag_id in ("delay_radar_daily", "delay_radar_monthly"):
        callback = bag.dags[dag_id].default_args["on_failure_callback"]
        callback({"task_instance": None})
    assert len(seen) == 2 and os.environ is not None


@needs_repo
def test_compose_passes_the_alert_webhook_through_without_containing_it():
    import yaml
    svc = yaml.safe_load((ROOT / "docker-compose.yaml").read_text())["services"]["airflow"]
    assert svc["environment"]["DELAY_RADAR_ALERT_WEBHOOK"] == "${DELAY_RADAR_ALERT_WEBHOOK:-}"
    assert ".env" in (ROOT / ".gitignore").read_text().split()
