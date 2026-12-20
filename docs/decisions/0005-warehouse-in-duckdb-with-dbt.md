# 5. Model the prediction log in DuckDB with dbt

Status: accepted

## Context

The log is a CSV on a branch. Questions such as "how does today compare with this hub's usual" were
answered by code in several places, each with its own copy of the thresholds.

## Decision

`warehouse/` is a dbt project on DuckDB: staging models clean the raw text columns, marts hold the
daily and hub-versus-usual views, and 25 dbt tests check them. Tests in Python compare the SQL results
with the existing Python functions, so the two cannot drift apart silently. The dbt project is optional:
the page build does not need it.

## Consequences

- The thresholds live in `dbt_project.yml` vars and must match `config.yaml`; a parity test fails if not.
- Installing it needs `requirements-warehouse.txt`; tests skip when duckdb or dbt are missing.
- One machine and one file, so concurrent writers are not supported.
