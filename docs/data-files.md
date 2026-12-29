# The published data files

Generated from `src/delay_radar/contracts.py` by `python -m delay_radar.contracts`; do not edit by hand.
The build checks every file below before it writes anything, so a file that is published meets this.
Extra keys may appear (the files grow additively under the same `schema_version`), so read the keys
you need and ignore the rest. Inside a list, a path such as `board.departure.pct` means each item's `departure.pct`.

## data.json

| Key | Type |
|---|---|
| `schema_version` | one of 1 |
| `generated_at_utc` | text |
| `board` | list of objects |
| `board.hub` | text |
| `board.airline` | text |
| `board.local_hour` | number from 0 to 23 |
| `board.faa_program` | true or false |
| `board.departure` | object |
| `board.departure.pct` | number from 0 to 100 |
| `board.departure.level` | one of Low, Moderate, High |
| `board.arrival` | object |
| `board.arrival.pct` | number from 0 to 100 |
| `board.arrival.level` | one of Low, Moderate, High |
| `board.trend` | object |
| `board.trend.departure` | list of number from 0 to 100 |
| `board.trend.arrival` | list of number from 0 to 100 |
| `board.change_3h` | object |
| `board.change_3h.departure` | whole number or null |
| `board.change_3h.arrival` | whole number or null |
| `highest` | object or null |
| `highest.hub` | text |
| `highest.airline` | text |
| `highest.direction` | one of departure, arrival |
| `highest.pct` | number from 0 to 100 |
| `highest.level` | one of Low, Moderate, High |
| `network` | object or null |
| `network.average_pct` | number from 0 to 100 |
| `network.level` | one of Low, Moderate, High |
| `network.counts` | object |
| `network.counts.Low` | whole number |
| `network.counts.Moderate` | whole number |
| `network.counts.High` | whole number |
| `network.readings` | whole number |
| `network.calmest` | object |
| `network.calmest.hub` | text |
| `network.calmest.airline` | text |
| `network.calmest.direction` | one of departure, arrival |
| `network.calmest.pct` | number from 0 to 100 |
| `network.calmest.level` | one of Low, Moderate, High |
| `network.trend` | list of number from 0 to 100 |
| `hubs` | list of objects |
| `hubs.hub` | text |
| `hubs.city` | text |
| `hubs.lat` | number from -90 to 90 |
| `hubs.lon` | number from -180 to 180 |
| `hubs.airlines` | list of text |
| `hubs.pct` | number from 0 to 100 |
| `hubs.level` | one of Low, Moderate, High |
| `hubs.faa_program` | true or false |
| `outlook` | text or null |
| `bands` | object |
| `bands.low_below` | number from 0 to 100 |
| `bands.high_from` | number from 0 to 100 |
| `missing` | list of text |
| `live_model` | object |
| `live_model.auc` | number from 0 to 1 |
| `live_model.accuracy` | number from 0 to 100 |
| `live_model.always_on_time` | number from 0 to 100 |
| `live_model.n_test` | whole number |
| `conditions` | object keyed by name, each an object |
| `conditions.category` | text |
| `conditions.summary` | text |
| `conditions.watch` | list of text |
| `day_strip` | list of objects |
| `day_strip.hub` | text |
| `day_strip.airline` | text |
| `day_strip.hours` | list of objects |
| `day_strip.hours.start_utc` | text |
| `day_strip.hours.pct` | number from 0 to 100 or null |
| `day_strip.hours.level` | one of Low, Moderate, High or null |
| `scenarios` | list of objects |
| `scenarios.hub` | text |
| `scenarios.now_pct` | number from 0 to 100 |
| `scenarios.now_level` | one of Low, Moderate, High |
| `scenarios.cases` | list of objects |
| `scenarios.cases.key` | text |
| `scenarios.cases.label` | text |
| `scenarios.cases.pct` | number from 0 to 100 |
| `scenarios.cases.level` | one of Low, Moderate, High |
| `scenarios.cases.change` | whole number |
| `sensitivity` | list of objects |
| `sensitivity.key` | text |
| `sensitivity.label` | text |
| `sensitivity.unit` | text |
| `sensitivity.points` | list of objects |
| `sensitivity.points.x` | number from -1000 to 1e+06 |
| `sensitivity.points.pct` | number from 0 to 100 |
| `usual` | list of objects |
| `usual.hub` | text |
| `usual.now_pct` | number from 0 to 100 |
| `usual.usual_pct` | number from 0 to 100 |
| `usual.days` | whole number |
| `usual.change` | whole number |
| `usual.word` | text |
| `week` | list of objects |
| `week.hub` | text |
| `week.days` | whole number |
| `week.runs` | whole number |
| `week.mean_pct` | number from 0 to 100 |
| `week.max_pct` | number from 0 to 100 |
| `week.share_high_pct` | number from 0 to 100 |
| `week.calmest_hour_utc` | number from 0 to 23 |
| `week.busiest_hour_utc` | number from 0 to 23 |
| `streaks` | list of objects |
| `streaks.hub` | text |
| `streaks.level` | one of Low, Moderate, High |
| `streaks.pct` | number from 0 to 100 |
| `streaks.since_utc` | text |
| `streaks.hours` | number |
| `calibration` | list of objects |
| `calibration.predicted` | number from 0 to 100 |
| `calibration.observed` | number from 0 to 100 |
| `calibration.n` | whole number |
| `calibration_gap` | number from 0 to 100 or null |
| `per_flight` | object or null |
| `per_flight.data_to` | text |
| `per_flight.rows` | whole number |
| `per_flight.arrivals_after_takeoff` | object |
| `per_flight.arrivals_after_takeoff.accuracy` | number |
| `per_flight.arrivals_after_takeoff.always_on_time` | number |
| `per_flight.arrivals_after_takeoff.simple_rule` | number or null |
| `per_flight.departures_before_departure` | object |
| `per_flight.departures_before_departure.accuracy` | number |
| `per_flight.departures_before_departure.always_on_time` | number |
| `per_flight.departures_before_departure.simple_rule` | number or null |

## history.json

| Key | Type |
|---|---|
| `schema_version` | one of 1 |
| `generated_at_utc` | text |
| `hours` | whole number |
| `series` | list of objects |
| `series.hub` | text |
| `series.airline` | text |
| `series.direction` | one of departure, arrival |
| `series.readings` | list of objects |
| `series.readings.time_utc` | text |
| `series.readings.risk_pct` | number from 0 to 100 |

## status.json

| Key | Type |
|---|---|
| `schema_version` | one of 1 |
| `generated_at_utc` | text |
| `ok` | true or false |
| `level` | one of Low, Moderate, High or null |
| `average_pct` | number from 0 to 100 or null |
| `hubs_scored` | whole number |
| `readings` | whole number |
| `history_points` | whole number |
| `missing` | list of text |
| `skipped` | object keyed by name, each list of text |
| `build` | object |
| `build.commit` | text or null |

## quality.json

| Key | Type |
|---|---|
| `schema_version` | one of 1 |
| `generated_at_utc` | text |
| `ok` | true or false |
| `problems` | list of text |
| `log` | object |
| `log.rows` | whole number |
| `log.usable_rows` | whole number |
| `log.runs` | whole number |
| `log.first_utc` | text or null |
| `log.last_utc` | text or null |
| `log.gaps` | whole number |
| `drift` | object |
| `drift.verdict` | text |
| `drift.psi` | number or null |
| `drift.stuck` | list of text |
| `model` | object |
| `model.checksum_ok` | true or false or null |
| `sources` | list of objects |
| `sources.source` | text |
| `sources.checks` | whole number |
| `sources.ok` | whole number |
| `sources.uptime_pct` | number from 0 to 100 |
| `sources.slowest_seconds` | number |
| `sources.last_failure_utc` | text or null |
| `incidents` | list of objects |
| `incidents.opened_utc` | text |
| `incidents.closed_utc` | text or null |
| `incidents.minutes` | number or null |
| `incidents.problems` | list of text |
| `slo` | object |
| `slo.window_days` | whole number |
| `slo.expected_slots` | whole number |
| `slo.covered_slots` | whole number |
| `slo.coverage_pct` | number from 0 to 100 or null |
| `slo.longest_gap_hours` | number |
| `slo.met` | true or false |

## CSV files

The CSV files have a header row, `\n` line endings and values quoted only when they need it.

| File | Columns |
|---|---|
| `data.csv` | `generated_at_utc`, `hub`, `airline`, `local_hour`, `direction`, `risk_pct`, `level`, `faa_program` |
| `hubs/<HUB>.csv` | `hub`, `airline`, `direction`, `time_utc`, `risk_pct` |
