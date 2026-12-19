# 2. One static page, rebuilt by GitHub Actions

Status: accepted

## Context

The project needs to be live without a server to run or pay for, and it should keep working with no
attention for months.

## Decision

A scheduled workflow scores the hubs, builds one self-contained `index.html` (inline CSS, no scripts, no
outside requests) plus a few JSON and CSV files, and publishes them to GitHub Pages every 30 minutes.

## Consequences

- No server, database or secrets beyond the workflow's own token.
- The page loads fast and works without JavaScript, but cannot be interactive in the usual sense. Motion
  is CSS only and stops under `prefers-reduced-motion`.
- A bad build must not replace a good page, so files are checked (contracts, then `site_verify`) before
  upload, and written atomically.
