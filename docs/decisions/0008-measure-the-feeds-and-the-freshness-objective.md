# 8. Measure the feeds and the freshness objective

Status: accepted

## Context

On 2026-12-20 a live run failed on one 504 from the weather server and the page was then eight hours old,
partly because GitHub also skipped a scheduled run. Afterwards nobody could say how often that happens, whether
it was our fault, or whether the page was "fresh enough" in any measurable sense.

## Decision

Every call to an outside feed is logged (`src/delay_radar/sources.py`), every time the data is unhealthy is
kept as an incident (`src/delay_radar/incidents.py`) and the freshness of the page is measured against a
written objective (`src/delay_radar/slo.py`): a run in at least 95% of the half-hour slots of the last
week and no gap over three hours. All three are published inside quality.json and shown on the run summary,
in the failed-run alert and on the page. They are information: they never make the data count as unhealthy
on their own, because an alert about an alert metric is how alerts get ignored.

## Consequences

- A red run can be classed in one line as "the other side was down" or "our bug".
- Retries are tuned from evidence: five tries over about 75 seconds, then three attempts of the whole step.
- Three more small files live on the `live-data` branch next to the prediction log.
- The objective is only as good as the log: gaps before the log existed are not counted.
