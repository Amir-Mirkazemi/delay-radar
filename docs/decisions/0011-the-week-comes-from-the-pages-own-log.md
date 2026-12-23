# 11. The seven-day summary comes from the page's own log

Status: accepted

## Context

A reading now is easier to judge next to the week behind it. The warehouse already has daily tables
(`mart_daily_hub`), but it is built by a daily job and is not part of the page build, which runs every 30
minutes on a runner that has only Python and the log.

## Decision

`src/delay_radar/weekly.py` summarizes the last seven days straight from the prediction log, the same way
`usual.py` does: the hub's worst reading in each run, then the average, the peak, the share of runs in the high
band and the UTC hours that were calmest and busiest. A hub with under two days or under a day of runs gets
nothing. The numbers go into `data.json` and each hub file, and the page and the API read them from there.

## Consequences

- The page needs no warehouse and no extra download, and a log that cannot be read gives an empty week, never a
  failed build.
- Two places now compute daily-ish numbers (the warehouse in SQL, this in Python). They answer different
  questions (a day per row, against a week per hub), so they are not forced to match, but both read the same
  log and use the same band edges through `site_data.level_of_pct`.
- The hours are UTC, because the log's timestamps are, and the page says so.
- A week made of a few readings is a guess, so the thresholds are part of the module and tested.
