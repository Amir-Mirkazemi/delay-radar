# The daily pipeline as a one-shot container (Cloud Run job, a Kubernetes CronJob, or `docker run`).
# It fetches the log, validates it, builds the dbt warehouse, writes yesterday's Parquet partition and a report.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-warehouse.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-warehouse.txt
COPY config.yaml .
COPY src ./src
COPY warehouse ./warehouse
ENV PYTHONPATH=/app/src DBT_SEND_ANONYMOUS_USAGE_STATS=False DELAY_RADAR_WORK=/data/daily
# A day other than yesterday:  docker run ... python -m delay_radar.daily 2026-12-15
CMD ["python", "-m", "delay_radar.daily"]
