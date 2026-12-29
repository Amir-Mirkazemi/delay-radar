# Architecture

How the pieces fit, from raw feeds to the published page. Every module is named once below;
a test checks that each file mentioned exists and that no module in `src/delay_radar` is left out.

```mermaid
flowchart LR
  subgraph feeds[Live feeds]
    M[NOAA METAR]
    F[FAA airport status]
  end
  subgraph live[Every 30 minutes, GitHub Actions]
    G[live_checks: drop garbled or stale reports]
    S[live_score: score each hub, airline and direction]
    W[scenarios: what-if weather]
    N[sensitivity: how the model reacts]
    B[site_build: assemble, check the contract, write files]
    V[site_verify: check the built files]
  end
  subgraph out[Published to GitHub Pages]
    P[index.html]
    D[data.json, history.json, status.json, data.csv, badge.json]
  end
  L[(history/log.csv on the live-data branch)]
  M --> G --> S
  F --> S
  S --> B
  S --> L
  W --> B
  B --> V
  V --> P
  B --> D
  L --> B
```

## Feeds and cleaning

- `src/delay_radar/ingest/metar.py` current weather per hub; `faa.py` airport programs and closures.
- `src/delay_radar/ingest/http.py` one GET helper that retries dropped connections and 5xx answers.
- `src/delay_radar/ingest/raw.py` saves each raw response; `iem.py`, `bts.py`, `bts_download.py` and `opensky.py` feed training and research, not the live page.
- `src/delay_radar/live_checks.py` rejects impossible or old weather so a hub is left off rather than scored on bad input.

## Scoring

- `src/delay_radar/live_features.py` extra weather features tested as candidates for the model.
- `src/delay_radar/live_model.py` trains and loads the weather-only model; `live_compare.py` tests candidate features on a future test set.
- `src/delay_radar/live_score.py` turns the feeds into one risk per hub, airline and direction, and appends to the log.
- `src/delay_radar/registry.py` records the saved model's checksum, size and headline metrics in `models/registry.json`, and `live_model.load_bundle` refuses a file that no longer matches.
- `src/delay_radar/scenarios.py` asks the same model the same question under made-up weather.
- `src/delay_radar/__main__.py` is the front door: `python -m delay_radar <command>` runs any of the tools below by a short name and lists them when run with none.
- `src/delay_radar/digest.py` prints the board as plain text (the outlook, a line per hub, the highest and calmest readings) from the published data.json.
- `src/delay_radar/cli_reference.py` writes `docs/cli.md`, the list of tools with their usage lines, from the front door's own table.
- `src/delay_radar/completion.py` prints a bash or zsh completion script built from the front door's own table of tools.
- `src/delay_radar/streaks.py` says how long each hub has been in its current band, from the log (a gap over 90 minutes ends a streak).
- `src/delay_radar/movers.py` ranks the biggest three-hour rises and falls among the board's readings.
- `src/delay_radar/week_report.py` writes the last seven days as a short Markdown note from the prediction log, with each hub's calmest and busiest hour on its own clock.
- `src/delay_radar/board_diff.py` compares two copies of `data.json` and prints each hub that changed band or moved by 3 points or more.
- `src/delay_radar/localtime.py` turns a UTC hour into the clock on the wall at a hub (daylight saving included), for the hub pages.
- `src/delay_radar/hub_text.py` prints one hub in plain text (its airlines, usual, week and what-if answers) from the published `hubs/<HUB>.json`.
- `src/delay_radar/status.py` prints how the live page is doing from the published quality.json: health, age, objective, feeds, incidents.
- `src/delay_radar/slo.py` measures how many half-hour slots in the last week got a run, against a written objective.
- `src/delay_radar/warehouse_docs.py` writes docs/warehouse.md, every table and column with its type, from a real build.
- `src/delay_radar/doctor.py` checks the Python version, the pinned packages and the saved model, and says what to fix.
- `src/delay_radar/incidents.py` remembers when the data was unhealthy: one row per incident, opened and closed.
- `src/delay_radar/sources.py` logs every call to an outside data source and summarises how reliable each has been.
- `src/delay_radar/tracking.py` reads the saved training-run records in `models/runs`, compares them and can copy them to MLflow.
- `src/delay_radar/api.py` is a read-only FastAPI service over the published files and the warehouse's daily history (OpenAPI docs at /docs).
- `src/delay_radar/alert.py` sends a Slack-style message (and Actions warnings) when the data goes unhealthy, recovers or a run fails, once per incident.
- `src/delay_radar/daily.py` holds the steps of the daily pipeline (fetch the log, validate, build the warehouse, export the day, report) that `dags/delay_radar_daily.py` wires together.
- `src/delay_radar/warehouse.py` loads the prediction log and config into a local DuckDB file and runs the dbt project in `warehouse/` (staging, intermediate and mart models with tests).
- `src/delay_radar/demo.py` builds a clearly marked SAMPLE site from invented weather and the real saved model, with no network, for trying the page and the tools.
- `src/delay_radar/log_compact.py` writes a cleaned copy of the prediction log (bad and repeated rows dropped, optionally only recent days) and leaves the original alone.
- `src/delay_radar/log_export.py` writes the prediction log as a typed Parquet file and a daily per-hub rollup for analysis outside the page.
- `src/delay_radar/health.py` folds the log check, the drift check and the model checksum into the published `quality.json`.
- `src/delay_radar/site_verify.py` checks the built site folder (files, JSON, in-page links, ids, no outside requests) before it is published.
- `src/delay_radar/usual.py` compares each hub's reading with the median of the same hour on earlier days in the prediction log.
- `src/delay_radar/sensitivity.py` sweeps one weather input at a time and records how the model's average risk moves (a partial-dependence curve).
- `src/delay_radar/train_baseline.py` and `build_dataset.py` the offline per-flight model and its training table; `retrain.py` retrains it and records how good it is; `improve.py` and `tune.py` compare ideas on a strict future test.
- `src/delay_radar/pipeline.py` the monthly refresh as plain functions that the Airflow DAG wires together.
- `src/delay_radar/fetch_weather.py` downloads a year of hourly weather per hub; `hub_traffic.py` builds hub-wide congestion from all airlines; `quality.py` runs data checks before any model is trained.

## The page and its data

- `src/delay_radar/site_data.py` builds `data.json` and its small companions from the scored table.
- `src/delay_radar/contracts.py` the promised shape of those files; `site_build.py` checks it before writing anything.
- `src/delay_radar/site_render.py`, `site_visuals.py`, `us_map.py` and `weather_words.py` turn the data into one self-contained HTML page with no scripts, plus the feed, manifest, icon, `security.txt` and sitemap.
- `src/delay_radar/site_hub.py` renders one page per hub (`hubs/ATL.html`) from the same data: that hub's readings, weather, what-if answers, comparison with its usual and the last day.
- `src/delay_radar/weekly.py` summarizes each hub's last seven days from the prediction log: average, peak, time spent high and the calmest and busiest UTC hours.
- `src/delay_radar/history.py` reads the log into the 24-hour trends.
- `src/delay_radar/config.py` loads `config.yaml`: hubs, airlines and where the log lives.

## Watching it

- `src/delay_radar/freshness.py` fails when the published page is old.
- `src/delay_radar/log_check.py` and `log_drift.py` check the log and the model's outputs.
- `src/delay_radar/monitor.py` compares logged predictions with what happened.
- `src/delay_radar/model_card.py` writes `docs/model-card.md` from the model's own metrics.

## Automation

- `.github/workflows/live.yml` score and publish every 30 minutes; `freshness.yml` hourly staleness check; `ci.yml` lint, tests and Docker build.
- `dags/delay_radar_monthly.py` the monthly refresh as an Airflow DAG (the 15th of each month).
- `dags/delay_radar_daily.py` the daily data pipeline as an Airflow DAG (07:00 UTC): fetch the log, validate, rebuild the warehouse, export the day, write a report.
