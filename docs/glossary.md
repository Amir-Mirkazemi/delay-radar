# Words used on the page and in the code

**Risk.** The model's chance that a typical flight of one airline leaves or arrives 15 or more minutes late,
given the weather at its hub right now. It is a gauge for an airline at an airport, not a verdict for one flight.

**Band.** Low is under 15%, Moderate is 15% to under 30%, High is 30% or more. The edges live in
`site_data.LOW` and `site_data.HIGH` and are served by `/v1/bands`. A reading that shows as 30% is High.

**Hub.** One of the five airports the page scores, by its 3-letter code (ATL, DFW, IAH, LAS, SEA). A hub's
reading is its worst airline and direction in one run.

**Run.** One 30-minute build: fetch weather, score, write the page, append to the log.

**Log.** The prediction log, `predictions.csv` on the `live-data` branch. The seven-day summary, the usual
comparison and the quality checks are all computed from it.

**Usual.** The median of this hub's reading at the same UTC hour on earlier days. It needs three earlier days.

**What-if.** The same model asked again with made-up weather (clear, fog, gusts, thunderstorm). Not a forecast.

**Streak.** How long a hub has been in its current band, counted back through the log. A gap of more than 90
minutes between runs ends it, because a skipped run means we do not know what happened in between
(`src/delay_radar/streaks.py`).

**Mover.** A reading whose three-hour change is among the biggest rises or falls on the board
(`src/delay_radar/movers.py`, `/v1/movers`).

**Local time.** A UTC hour as the clock on the wall at a hub, with its zone name (8 p.m. PST), daylight saving
included. The UTC time is always shown beside it.

**Contract.** The checked shape of a published JSON file (`docs/data-files.md`). A build that breaks one writes
nothing.

**Stale.** Older than the freshness limit. The page never shows old weather to hide an outage.

**Freshness objective.** At least 95% of half-hour slots in the last seven days scored, with no gap over three
hours (`/v1/slo`).

**Golden page.** The saved copy of the board page that a test compares against, so a visual change is a visible
change in review.

**Demo site.** `make demo`: the same pages built from invented weather with no network, marked as a demo on
every page.
