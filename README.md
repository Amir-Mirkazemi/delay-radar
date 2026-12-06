# Delay Radar

Flight delay risk for 5 US airlines at their main hubs: trained on BTS history, scored with live weather, FAA programs and OpenSky traffic.

**Scope (honest):** predicts delay risk per airline at an airport, not per ticketed flight. Free live data does not include per-flight schedules.

| Airline | Hub |
|---|---|
| Delta | ATL |
| American | DFW |
| United | IAH |
| Southwest | LAS |
| Alaska | SEA |

## Layout
- `config.yaml` airlines, hubs, threshold
- `src/delay_radar/ingest/` one module per source (raw response saved first, then parsed)
- `tests/` parser tests on fixtures
- `dags/` Airflow DAGs (next)
- `sql/` warehouse tables (next)

## Run
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    PYTHONPATH=src pytest
