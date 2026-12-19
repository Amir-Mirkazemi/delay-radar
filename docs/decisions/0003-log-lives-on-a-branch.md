# 3. The prediction log lives on a `live-data` branch

Status: accepted

## Context

The page's history charts, drift check and "usual for this hour" comparison need a record of what was
predicted and when. GitHub Pages is rebuilt from scratch every run, so it cannot hold state.

## Decision

Each run downloads `log.csv` from the `live-data` branch, appends its readings, and pushes it back. The
log is plain CSV so it can be read with anything. `make export-log` turns it into Parquet for analysis.

## Consequences

- No database to host, and the history is versioned and diffable.
- The branch grows forever. It is small (a few rows per half hour) but will need trimming eventually.
- Appends must be repeat-safe: a retried step skips rows already logged. The checks (`make log-check`, `make log-drift`) read the log without changing it.
