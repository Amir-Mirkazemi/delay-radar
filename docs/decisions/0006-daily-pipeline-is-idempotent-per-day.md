# 6. The daily pipeline is idempotent per day

Status: accepted

## Context

A daily Airflow run fetches the log, validates it, rebuilds the warehouse and exports a partition.
Runs get retried and backfilled, so running a day twice has to be safe.

## Decision

Each run is keyed by the Airflow date. Fetching writes a temporary file and replaces atomically, the
warehouse is rebuilt from the whole log, and the export replaces its `dt=<day>` partition atomically.
Validation stops the run when there are no usable rows or more than 1% are bad. The same steps run
without Airflow through `python -m delay_radar.daily [day]`.

## Consequences

- Retries and backfills never duplicate data.
- Rebuilding from the whole log is simple and cheap at this size and would change first when the log grows.
