"""Daily data pipeline for Delay Radar.

Every day at 07:00 UTC this fetches the prediction log (the `live-data` branch), checks it, rebuilds the
dbt warehouse (models and tests), writes the day's readings as a Parquet partition and saves a health
report. Each task is safe to run again for the same day, so `airflow dags backfill` can rebuild any range.

The logic is in src/delay_radar/daily.py; this file only wires the steps together.
Needs the delay_radar package on the worker (PYTHONPATH=src) and, for the warehouse, duckdb and dbt
(see docker-compose.yaml, which installs dbt in its own virtualenv)."""
from datetime import datetime, timedelta

from airflow.decorators import dag, task


def notify_failure(context):
    """After the last retry, say so (a chat message if DELAY_RADAR_ALERT_WEBHOOK is set)."""
    from delay_radar import alert
    alert.airflow_failure(context)


@dag(
    dag_id="delay_radar_daily",
    schedule="0 7 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"on_failure_callback": notify_failure, "retries": 3, "retry_delay": timedelta(minutes=10), "retry_exponential_backoff": True},
    tags=["delay-radar"],
    doc_md=__doc__,
)
def delay_radar_daily():
    @task
    def fetch() -> str:
        from delay_radar import daily
        return daily.fetch_log()

    @task
    def validate(path: str) -> dict:
        from delay_radar import daily
        return daily.validate(path)

    @task
    def warehouse(path: str, checks: dict) -> dict:
        from delay_radar import daily
        return daily.build_warehouse(path)

    @task
    def export(path: str, counts: dict, ds=None) -> dict:
        # `ds` is the run's logical date, so a backfill of an old day exports that day.
        from delay_radar import daily
        return daily.export_day(path, ds)

    @task
    def report(path: str, exported: dict, ds=None) -> dict:
        from delay_radar import daily
        return daily.report(path, ds)

    log = fetch()
    checks = validate(log)
    built = warehouse(log, checks)
    report(log, export(log, built))


delay_radar_daily()
