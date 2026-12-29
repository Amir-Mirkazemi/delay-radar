# 14. The API answers from the published files only

Status: accepted

## Context

The API gained comparison, band, network, usual and what-if endpoints. Each could have been computed from the
log or the model, but then the API and the page could show different numbers for the same moment, and the API
would need the model and the log in its container.

## Decision

Every new endpoint reads `data.json` or `hubs/<HUB>.json`, the same files the page is built from, and reshapes
them. Sorting, ranking and the gap between hubs are plain arithmetic on those numbers. Ties are broken by hub
code so the order never changes between calls. An answer the files do not contain (no usual comparison yet, no
network summary) is a 404 that says why, not an empty success.

## Consequences

- The API image stays small (`docker/api.Dockerfile` carries no model file) and matches the page to the minute.
- `docs/openapi.json` is regenerated with each endpoint and a test fails if it is out of date;
  `docs/api.md` has to list each path or a test fails.
- A newly added endpoint is only as fresh as the 30-minute build, and is cached for a minute on top.
