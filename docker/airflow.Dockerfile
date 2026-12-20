# Airflow for the two Delay Radar DAGs, with dbt in its own virtualenv.
# dbt pins versions of its own dependencies that clash with Airflow's, so the usual practice is to
# keep it apart and call it as a command: DELAY_RADAR_DBT points the pipeline at that copy.
FROM apache/airflow:2.10.5

USER airflow
COPY requirements-warehouse.txt /tmp/requirements-warehouse.txt
RUN python -m venv /opt/airflow/dbt-venv \
 && /opt/airflow/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-warehouse.txt
RUN pip install --no-cache-dir requests pyyaml pandas pyarrow scikit-learn duckdb==2.0.1

ENV DELAY_RADAR_DBT=/opt/airflow/dbt-venv/bin/dbt \
    PYTHONPATH=/opt/airflow/project/src \
    AIRFLOW__CORE__LOAD_EXAMPLES=false \
    AIRFLOW__CORE__DAGS_FOLDER=/opt/airflow/project/dags \
    DBT_SEND_ANONYMOUS_USAGE_STATS=False
