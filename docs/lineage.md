# Where each number comes from

Every key in `data.json` traces back to one source and one step. If a number on the page looks wrong,
this says where to start looking. The shape of each file is in `docs/data-files.md`.

| Key in `data.json` | Comes from | Computed in |
|---|---|---|
| `board`, `highest`, `network`, `hubs` | The current METAR report at each hub, run through the saved live model | `src/delay_radar/live_score.py`, then `src/delay_radar/site_data.py` |
| `conditions` | The same METAR report, put into words | `src/delay_radar/weather_words.py` |
| `missing` | Hubs with no usable report (garbled, impossible or older than three hours) | `src/delay_radar/live_checks.py` |
| `day_strip`, and the trends inside `board` and `network` | The prediction log from the last 24 hours | `src/delay_radar/history.py` |
| `scenarios` | The saved model, asked about made-up weather | `src/delay_radar/scenarios.py` |
| `sensitivity` | The saved model, one weather input changed at a time | `src/delay_radar/sensitivity.py` |
| `usual` | The whole prediction log, same UTC hour on earlier days | `src/delay_radar/usual.py` |
| `streaks` | How long each hub has been in its current band: the band, the reading, when the streak began and how many hours it has lasted (a gap over 90 minutes between runs ends it) | `src/delay_radar/streaks.py` |
| `week` | The last seven days of the prediction log: each hub's average, peak, time spent high and calmest and busiest hours | `src/delay_radar/weekly.py` |
| `outlook` | The hubs in `hubs`, worded as one sentence about the worst band present | `src/delay_radar/site_data.py` |
| `live_model`, `calibration`, `calibration_gap` | `models/live.json`, saved when the model was last trained on past flights | `src/delay_radar/live_model.py` |
| `per_flight` | `models/latest.json`, saved by the monthly retrain | `src/delay_radar/retrain.py` |
| `bands` | Fixed lines at 15% and 30% | `src/delay_radar/site_data.py` |

Two sources are not run on every build. The training flights (BTS on-time data) and weather history
(Iowa Environmental Mesonet) are used only when the model is retrained; the live page reads their result
from the saved files above.

## The other published files

| File | Comes from |
|---|---|
| `history.json` | The last 24 hours of the prediction log (`src/delay_radar/site_data.py`) |
| `status.json` | The assembled data plus why any hub was skipped and the build's commit |
| `quality.json` | The log check, the drift check and the model checksum (`src/delay_radar/health.py`) |
| `hubs/<HUB>.json` | Pieces of `data.json` and `history.json` for one hub, plus a one-line summary (`src/delay_radar/site_data.py`) |
| `hubs/<HUB>.html` | The same hub as a page, rendered from `hubs/<HUB>.json` and `data.json` (`src/delay_radar/site_hub.py`) |
| `hubs/<HUB>.csv` | The `series` of `hubs/<HUB>.json` flattened to one row per airline, direction and half hour (`hub_csv` in `src/delay_radar/site_data.py`) |
| `feed.json` | The same single item as `feed.xml`, with the same id (`render_json_feed` in `src/delay_radar/site_render.py`) |
| `feed.xml` | The outlook sentence and each hub's worst reading, one entry per band pattern (`src/delay_radar/site_render.py`) |
| `data.csv`, `badge.json` | The board in other shapes |
| `quality-badge.json` | `quality.json` as a shields.io badge (`src/delay_radar/health.py`) |

## The warehouse

`make warehouse` rebuilds everything below from the prediction log, `config.yaml` and nothing else.

| Layer | Models | What it adds |
|---|---|---|
| `raw` | `prediction_log`, `source_checks`, `incidents`, `airports`, `airlines` | Nothing: the log, the feed-check log, the incident history and config exactly as they are, all text |
| staging | `stg_prediction_log`, `stg_source_checks`, `stg_incidents`, `stg_airports`, `stg_airlines` | Types, trimmed text, damaged rows dropped, repeats keep the last copy |
| intermediate | `int_hub_runs` | A hub's worst reading per run |
| marts | `fct_hub_runs`, `mart_daily_hub`, `mart_hub_vs_usual`, `mart_source_reliability`, `mart_incidents` | Bands, daily rollup, comparison with usual for this hour, daily feed uptime, incidents with their length |

The people and programs that read the marts are declared as dbt exposures (`warehouse/models/exposures.yml`: the API, the data-health reports and the usual-for-this-hour chips), so they appear at the end of the lineage graph from `make warehouse-docs`.

## What is stored between runs

The prediction log, `log.csv` on the `live-data` branch, plus two small files beside it: `sources.csv`
(one row per call to the weather and FAA feeds, kept 30 days) and `incidents.csv` (one row per time the
data was unhealthy). Each run reads them, appends and saves them back. Everything above can be rebuilt from the log, the saved model files and the live feeds.
