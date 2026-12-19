# 4. Check every published file against a contract before writing any

Status: accepted

## Context

Other people and scripts can read `data.json`, `history.json`, `status.json`, `quality.json` and the
per-hub files. A silent change of shape would break them, and a half-written site would break the page.

## Decision

`src/delay_radar/contracts.py` describes each file. The build checks all of them first, writes files
atomically, and `docs/data-files.md` is generated from the same description. Files only grow additively
under the same `schema_version`.

## Consequences

- A bad build fails loudly and leaves the previous site up.
- Adding a key means updating the contract, the README table and the generated doc together. A test
  fails if any of them is stale.
