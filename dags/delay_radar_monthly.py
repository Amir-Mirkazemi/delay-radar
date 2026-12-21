"""Monthly refresh for Delay Radar.

BTS publishes a new month about 6-8 weeks after it ends. On the 15th of each month this DAG
looks for new months and, only if it finds some, refreshes weather, rebuilds the training
table, checks data quality and retrains. If the quality check fails, nothing downstream runs
and the previous model stays in place.

Needs the delay_radar package on the worker (pip install -e . or PYTHONPATH=src)."""
from datetime import datetime, timedelta

from airflow.decorators import dag, task


def notify_failure(context):
    """After the last retry, say so (a chat message if DELAY_RADAR_ALERT_WEBHOOK is set)."""
    from delay_radar import alert
    alert.airflow_failure(context)


@dag(
    dag_id="delay_radar_monthly",
    schedule="0 6 15 * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    default_args={"on_failure_callback": notify_failure, "retries": 2, "retry_delay": timedelta(minutes=30)},
    tags=["delay-radar"],
)
def delay_radar_monthly():
    @task.short_circuit
    def download_new() -> bool:
        from delay_radar import pipeline
        result = pipeline.download_new()
        print(result)
        return bool(result["downloaded"])        # nothing new -> skip the rest

    @task
    def refresh_weather() -> list:
        from delay_radar import pipeline
        return pipeline.refresh_weather()

    @task
    def build_training() -> int:
        from delay_radar import pipeline
        return pipeline.build_training()

    @task
    def validate() -> int:
        from delay_radar import pipeline
        return pipeline.validate()               # raises DataQualityError on bad data

    @task
    def retrain_model() -> dict:
        from delay_radar import pipeline
        return pipeline.retrain_model()

    (download_new() >> refresh_weather() >> build_training() >> validate() >> retrain_model())


delay_radar_monthly()
