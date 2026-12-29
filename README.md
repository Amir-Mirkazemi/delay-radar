# Delay Radar

[![CI](https://github.com/Amir-Mirkazemi/delay-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/Amir-Mirkazemi/delay-radar/actions/workflows/ci.yml)
[![Data quality](https://img.shields.io/endpoint?url=https%3A%2F%2Famir-mirkazemi.github.io%2Fdelay-radar%2Fquality-badge.json)](https://amir-mirkazemi.github.io/delay-radar/quality.json)
[![Highest risk now](https://img.shields.io/endpoint?url=https%3A%2F%2Famir-mirkazemi.github.io%2Fdelay-radar%2Fbadge.json)](https://amir-mirkazemi.github.io/delay-radar/)

Predicts whether a flight at a major US hub will be 15+ minutes late. It covers 5 airlines at their main hubs and is trained on 3 years of BTS on-time data (3.6 million flights) joined with hourly hub weather.

![The Delay Radar page, rendered from sample data](docs/page-preview.png)

*The page as it looks with a full day of history. This image is made from the fixed sample data used by the tests (`tests/fixtures/golden_page.html`), not from live readings; the live page is linked in the badge above.*

| Airline | Hub |
|---|---|
| Delta | ATL |
| American | DFW |
| United | IAH |
| Southwest | LAS |
| Alaska | SEA |

New here? Start with [how it works, in plain words](docs/how-it-works.md).

## Results

Evaluated on a strict future test: the model trains on everything before the last 61 days and is scored on those 61 days, which it has never seen. "Late" means 15 or more minutes late at the hub, which is the BTS definition.

| Forecast | When it is made | Accuracy | AUC | Simple-rule baseline |
|---|---|---|---|---|
| Arrivals | After the plane has taken off | **94.7%** | 0.979 | 90.9% |
| Departures | Before departure, once the previous leg has landed | **84.6%** | 0.874 | 70.3% |
| All flights | Mixes the two above | 89.6% | 0.937 | 72.7% (always "on time") |

How to read this:
- **The two forecasts answer different questions.** After takeoff, we know the departure delay and taxi-out time, so arrivals are easy. Before departure we only know the schedule, the weather, the aircraft's previous leg and what is happening at the hub. The blended number mixes the two, so the per-forecast rows are the honest ones.
- **Accuracy alone flatters rare events.** About 27% of flights are late, so always guessing "on time" scores about 73%. The baseline column shows what a simple rule with no model achieves, and the model's gain is measured against that.
- **Departures are the hard problem.** The rest of the delay is driven by events no public dataset records before they happen: mechanical issues, crew timing, gate conflicts.

## What drives the prediction

- **The aircraft's previous leg.** Delay propagates along a tail number's day: previous arrival delay, turnaround slack, how many legs it has flown today, and its average delay so far.
- **Weather at the hub.** Worst-in-hour temperature, visibility, wind, gusts, precipitation, ceiling and thunder from NOAA ASOS archives.
- **Recent hub delays.** Late rates over the last completed hours, split by departures and arrivals.
- **Schedule and route.** Hour, day of week, month, distance and scheduled elapsed time.
- **In flight (arrivals only).** The flight's own departure delay and taxi-out time.

## What did not help

Each of these was tested on the same strict future split and kept out of the final model:

- **Hyperparameter search** (random search with a separate validation set): no gain over sensible defaults beyond the saved parameters in `models/best_params.json`.
- **All-airline hub congestion** (every carrier's recent delays at the hub): identical to the baseline to three decimals. Features vary and correlate with delays (0.37), but they duplicate what the per-direction recent-delay feature already captures.
- **Separate departure and arrival models** and **a blend of three settings**: +0.1 to +0.2 points. Not worth the extra complexity, so the single model stays.

## Assumptions and limits

- **Prediction time matters.** Departure forecasts assume the previous leg has landed. In-flight features are used only for arrivals after takeoff. No feature uses information from after the forecast moment.
- **Weather is at the hub only.** Weather at the other end of the route is not included.
- **Live scoring is limited.** Free live feeds (NOAA METAR, FAA airport status, OpenSky) do not include per-flight schedules, so a live page can use the weather-level model only (AUC about 0.725). Per-flight live scoring needs a paid schedule feed such as FlightAware AeroAPI.
- **Scope is five airlines at five hubs.** The model has not been validated on other airports.

## How it is built

    BTS monthly zips ─┐
    IEM weather      ─┼─> build_dataset ─> training.parquet ─> train_baseline / tune / improve
    (raw saved first) ┘

Every source saves its raw response before parsing, so any parser bug can be fixed and replayed without downloading again. The dataset build runs month by month with a 2-day carryover so aircraft chains that cross a month boundary stay intact.

## Pipeline

A monthly Airflow DAG (`dags/delay_radar_monthly.py`) keeps the model current:

    download_new -> refresh_weather -> build_training -> validate -> retrain_model

- **download_new** looks for BTS months not yet on disk. BTS publishes about 6-8 weeks late, so a missing month is normal. If nothing new is found, the rest of the run is skipped.
- **validate** stops the run if the data looks wrong: missing columns, a truncated month, an implausible late rate, rows with the wrong hub, future dates. Nothing downstream runs, so the previous model stays in place.
- **retrain_model** scores the new model on the strict future test, writes the metrics to `models/runs/`, and replaces the current model only if neither forecast's AUC dropped by more than 0.01.

Each step is a plain function in `src/delay_radar/pipeline.py`, so it runs and is tested without Airflow. `docker compose up` starts a local Airflow with the DAG loaded. CI (GitHub Actions) runs the tests and builds the Docker image on every push.

## Architecture

```mermaid
flowchart LR
    subgraph Monthly["Monthly (Airflow): train"]
        A[BTS monthly zips] --> B[Quality checks]
        W[IEM weather archive] --> B
        B --> C[Training table]
        C --> D[Retrain + strict future test]
        D --> E[(models/latest.json + runs/)]
    end
    subgraph Live["Every 30 minutes (GitHub Actions): score and publish"]
        M[NOAA METAR] --> S[Live scorer]
        F[FAA status] --> S
        S --> P[Static page + JSON on GitHub Pages]
        S --> L[(live-data branch: prediction log)]
        S --> H{Healthy?}
        H -- state changed --> AL[Alert webhook]
    end
    subgraph Daily["Daily (Airflow): warehouse"]
        L --> FE[Fetch + validate log]
        FE --> DW[(DuckDB + dbt models and tests)]
        FE --> PQ[Parquet partitions dt=day]
    end
    DW --> API[FastAPI: /v1/hubs, /v1/model]
    P --> API
    C --> LM[Weather-only live model]
    LM --> S
    L --> MON[Monitor vs BTS actuals]
    C --> MON
```

The monthly side trains on history. The live side only needs current weather, so it runs on a free schedule with no server. Its prediction log is kept on a separate `live-data` branch, which keeps the main branch history free of bot commits. The daily side loads that log into a DuckDB warehouse, builds and tests the models with dbt, and writes one idempotent Parquet partition per day. The API reads the warehouse and the published files. Terraform for running the daily job and the API on Google Cloud is in `infra/gcp/`; it has not been applied.

## How this would scale 100x

Today it handles about 5 hubs, 48 readings a day each and a log in the tens of thousands of rows. These are the parts that would change at 100 times that, and why most would not:

- **Scoring** stays a single process: one batch of weather rows per run, the model loads in memory. The first real limit is the 30-minute schedule and the upstream weather and FAA rate limits, not compute. More hubs mean more calls, so requests would be batched and cached with a per-source budget.
- **The prediction log** is one CSV on a branch. That works to a few hundred thousand rows and then git becomes the wrong store. The move is to append Parquet partitions to object storage (the `dt=<day>` export already is that shape) and keep `log.csv` as a small recent window.
- **The warehouse** is DuckDB on one machine, which handles hundreds of millions of rows from Parquet. Past that, the dbt models port to BigQuery or Snowflake by changing the adapter; the SQL is plain and the tests come with it.
- **Orchestration** is already retried, idempotent per day and safe to backfill, which is what makes running more of it safe. Many hubs would become dynamic task mapping, one task per hub.
- **The API** is stateless with a 60-second cache, so it scales by adding instances (`api_max_instances` in the Terraform), with the warehouse file or a managed database behind it.
- **Training** is the part that needs real change: 3.6 million rows fit in memory on one machine today; 100 times that would need chunked or distributed feature building and a model that can train incrementally.
- **Observability** would move from a quality badge and one webhook to per-source freshness, latency and failure-rate metrics with alert routing.

## Live scoring

`live_model.py` trains a weather-only model on the same history (airline, direction, month, weekday, hour, and the weather fields a live METAR can provide). `live_score.py` pulls current METAR and FAA status for the five hubs, scores a typical flight of each airline in each direction for the hub's current local hour, and appends every prediction to `data/predictions/log.csv`.

**Live page:** https://amir-mirkazemi.github.io/delay-radar/ shows the current risk for each airline at its hub, plus a table of how well the model's predicted risk matched what happened. A scheduled GitHub Actions workflow (`.github/workflows/live.yml`) rescores and republishes it every 30 minutes. The page is one self-contained HTML file built by `site_build.py`.

**One page per hub.** Every hub also has its own page, for example [hubs/ATL.html](https://amir-mirkazemi.github.io/delay-radar/hubs/ATL.html): its readings and weather, whether it is higher than usual, the last 24 hours with a table of every reading behind the strip, its last 7 days, the what-if answers and the other hubs. They come from the same data as the board (`src/delay_radar/site_hub.py`), have no scripts, and a build checks each one. The site also publishes an Atom feed (`feed.xml`, one new item when a hub changes band), a web app manifest and `security.txt`; [docs/site-files.md](docs/site-files.md) lists every file and who reads it.

It answers "how likely is a typical Delta departure at ATL this hour to be 15+ minutes late?", not "will flight DL123 be late?". Per-flight scoring needs per-flight schedules, which free feeds do not provide. FAA programs are shown next to the score but are not a model input, since the training history has none.

**What would change the number?** `src/delay_radar/scenarios.py` holds everything about a reading fixed (airline, direction, hour, weekday) and swaps in made-up weather: clear and calm, dense fog, strong gusts, a thunderstorm. The page shows the result as a table; `make what-if ARGS="ATL SEA --hour 8"` prints it in a terminal. It is the saved model's own answer, not a forecast, and it needs no training data, so it is a way to see what the model has learned about weather.

**How does the model react to weather?** `src/delay_radar/sensitivity.py` changes one weather input at a time (visibility, wind, gusts, cloud ceiling, temperature) and records how the saved model's average answer moves; the page draws one small chart per input on a shared scale. It shows what the model learned, not cause and effect, and it needs no training data. `src/delay_radar/usual.py` compares each hub with its own median for the same hour on earlier days in the prediction log.

**Which model file is it?** `models/registry.json` records the model file's SHA-256, size and headline metrics. `live_model.load_bundle` checks the file against it before loading, and `python -m delay_radar.registry --check` does the same by hand. After a deliberate retrain, `train_and_save` writes the new record itself.

**Can I compare training runs?** `make runs` prints one row per past run from `models/runs/` (data size, feature count, accuracy against always-on-time, AUC, whether it was promoted and why). `make runs ARGS=changes` shows what changed between neighbours: features added or removed, settings and metric moves. `make runs ARGS="mlflow file:///path/to/mlruns"` copies the runs into an MLflow experiment (`pip install mlflow` first), skipping runs already there.

**Is there a cloud setup?** Optional: `infra/gcp` is Terraform for Google Cloud (the API on Cloud Run, the daily pipeline as a Cloud Run job started by Cloud Scheduler, and a private versioned bucket that archives its Parquet files). Three service accounts with one job each, no stored keys, and a cap on how far the API can scale. The live page does not use it; see `infra/gcp/README.md` for the first-time steps and the cost.

**Is there an API?** `make api` serves `src/delay_radar/api.py` (FastAPI) at http://localhost:8000/docs: `/v1/summary` (the outlook sentence, the average and the highest reading), `/v1/hubs` (every hub now; `?level=High` keeps one band), `/v1/hubs/ATL` (one hub's airlines, what-if answers and 24 hours), `/v1/hubs/ATL/readings` (the logged readings behind that day), `/v1/hubs/ATL/week` (its last 7 days; the full list of endpoints is in [docs/api.md](docs/api.md)), `/v1/hubs/ATL/daily` (daily history from the warehouse), `/v1/model` (the model's metrics and checksum), `/v1/version` (which build and model file) and `/health`. Answers carry an `ETag` (send `If-None-Match` for a 304) and an `X-Request-ID`; browser access is off until `DELAY_RADAR_CORS_ORIGINS` names who may call. It never scores anything itself: it serves the files the live build already published, cached for a minute, and every response is checked by a response model, so the OpenAPI document is exactly what comes back. `docker/api.Dockerfile` makes it a small container for Cloud Run or similar.

**Can I read it in a terminal?** `python -m delay_radar` lists every tool by a short name. `python -m delay_radar hub SEA` prints one hub (each airline, how it compares with usual, the week and the what-if answers) from the published `hubs/SEA.json`, and `python -m delay_radar diff old/data.json new/data.json` shows which hubs changed band or moved 3 points or more between two copies of the board. `pip install -e .` also gives a `delay-radar` command that does the same. `python -m delay_radar movers` ranks the biggest three-hour rises and falls, `streaks` says how long each hub has been in its current band (from the log), and `eval "$(python -m delay_radar completion bash)"` adds tab completion. Every tool and its usage line is listed in [docs/cli.md](docs/cli.md), which is generated from the code.

**How long has a hub been High?** Each hub page says how long the hub has been in its current band ("Seattle has been in the High band for 5.5 hours, since 13:10 UTC"), and `data.json` has the same in `streaks`. It is counted back through the page's own log, and a gap of more than 90 minutes between runs ends it, so after an outage it can be shorter than the truth but never longer ([decision 15](docs/decisions/0015-a-gap-in-the-log-ends-a-streak.md)). `python -m delay_radar streaks` prints it from a local log and the API has `/v1/streaks`.

**What does each part of a hub page mean?** [docs/reading-a-hub-page.md](docs/reading-a-hub-page.md) goes through a hub page from the headline to the files, in plain words.

**Is there a warehouse?** Yes, a small one. `make warehouse` loads the prediction log, the feed-check log, the incident history, airports and airlines into a local DuckDB file and runs the dbt project in `warehouse/`: staging views that clean and type the data, an intermediate view, and mart tables (`fct_hub_runs`, `mart_daily_hub`, `mart_hub_vs_usual`, `mart_source_reliability`, `mart_incidents`) with 29 data tests and 4 unit tests (fixed rows in, fixed rows out: the cleaning rules and exactly where each band starts). The tests include one that requires the SQL results to match the Python tools (`log_export`, `usual`), so the two implementations cannot drift apart. `make warehouse-docs` builds the dbt docs site with the lineage graph, and [docs/warehouse.md](docs/warehouse.md) lists every table and column. Install `requirements-warehouse.txt` first; the page itself never needs it.

**Is the built site sound?** `make site-check` builds the page and runs `src/delay_radar/site_verify.py` over the files it wrote: every file present and valid (including each hub page beside its JSON file), in-page and on-site links that land, no repeated ids, one h1 with no skipped heading level, and no scripts or outside requests. The workflow runs the same check before publishing. Design decisions are written up in `docs/decisions/`.

**Can the live model get better?** `live_features.py` has 13 extra weather features (flight category, low-visibility and low-ceiling flags, gust spread, a count of weather troubles, hour and month as cycles) that need no new feed. `make live-compare` (`src/delay_radar/live_compare.py`) trains the shipped model with and without them on the strict future test and bootstraps the AUC difference. It recommends them only if the gain is at least 0.003, its 95% range stays above zero and the probabilities are not worse; it saves its result next to the models and never replaces the shipped model. Until that has been run on the real training table, the live model is unchanged and no accuracy gain is claimed.

**Is it up, and how do I know?** Every fetch of the weather and FAA feeds is timed and written to `sources.csv` (kept 30 days on the `live-data` branch), and every stretch of failing runs is written to `incidents.csv`. `quality.json` carries both, plus one objective: at least 95% of the half-hour slots in the last 7 days scored, with no gap over 3 hours. `make status` reads the published page and exits non-zero if it is unhealthy or stale, `make slo` prints the objective from a local log, and `make doctor` checks your Python version, pinned packages and data files before you start. When a run fails, the alert names the feed that broke, and both Airflow DAGs send the same kind of message. The weather fetch now retries five times over about 75 seconds and the build step up to three times, because an upstream 504 was what failed the 2026-12-20 runs. The page never shows old weather to hide an outage ([decision 9](docs/decisions/)); the runbook has the steps for a failed run.

The scheduled workflow appends every prediction to `log.csv` on the `live-data` branch. `monitor.py` checks those predictions against BTS once the month is published (6-8 weeks later; point `DELAY_RADAR_LOG` at a downloaded copy of the log): bias, mean absolute error and correlation against each hour's observed late share, next to the error of always guessing the overall late rate.

## Use the data

Every page build also writes `data.json` next to the page: https://amir-mirkazemi.github.io/delay-radar/data.json. It has the same numbers the page shows, so you can read them from a script or a spreadsheet.

| Key | Meaning |
|---|---|
| `schema_version` | Increases when a key is renamed or removed (currently 1) |
| `generated_at_utc` | When this build scored the weather, `YYYY-MM-DD HH:MM` in UTC |
| `board` | One entry per airline at its hub: `hub`, `airline`, `local_hour`, `faa_program`, and `departure` / `arrival` each with `pct` and `level`, plus `trend` (the last 24 hours of readings for each direction, oldest first, whole percents; empty until the log has history), and `change_3h` (points up or down against the reading about three hours earlier, per direction; `null` when the log has none that close) |
| `highest` | The single riskiest hub and direction right now |
| `outlook` | One plain sentence on the whole board: which hubs are in the worst band present and how many are calmer. `null` when no hub could be scored |
| `bands` | The risk-level edges in percent (`low_below`, `high_from`) |
| `missing` | Hubs with no current weather report, left off the board |
| `live_model` | The weather-only model's tested `auc`, `accuracy`, `always_on_time` and `n_test` |
| `network` | The whole picture: `average_pct` across every hub and direction, its `level`, `counts` per band, `readings`, the `calmest` reading and `trend` (the network average at each logged moment, newest 48). `null` when no hub could be scored |
| `hubs` | One entry per scored hub for the map: `hub`, `city`, `lat`, `lon`, `airlines`, its worst `pct` and `level`, and `faa_program`. Needs the `airports` section of `config.yaml` |
| `conditions` | Current weather per hub in plain words: `category` (VFR, MVFR, IFR or LIFR), `summary`, up to three `watch` items and the raw `temp_f`, `vis_mi`, `wind_kt`, `gust_kt`, `ceiling_ft`, `thunder`, and `observed_utc` (when the weather report was made; `null` when unknown). Empty when the scored table has no weather |
| `day_strip` | One entry per hub with 24 hourly cells (`start_utc`, `pct`, `level`): the worst reading logged in that hour, `null` for an hour with no reading; empty until the log has history |
| `usual` | Each hub's worst reading now against its own median for the same UTC hour on earlier days in the log (`usual_pct`, `days` of history, `change` in points, `word`: higher than usual, about usual or lower than usual). Only hubs with 3 or more earlier days appear; empty while the log is young |
| `week` | Each hub's last 7 days from the prediction log: `days`, `runs`, `mean_pct`, `max_pct`, `share_high_pct` (share of runs in the high band) and the UTC hours it was calmest and busiest (`calmest_hour_utc`, `busiest_hour_utc`). Only hubs with 2 or more days and a day of runs appear; empty while the log is young |
| `sensitivity` | How the model reacts: one curve per weather input (`key`, `label`, `unit`, `points` of `x` and average `pct`), made by changing only that input and averaging the model's answer over the current readings. Not a forecast. Empty when the model cannot be loaded |
| `scenarios` | The what-if table: per hub, its worst reading `now_pct` and the model's answer under made-up weather (`cases`: `clear`, `fog`, `gusts`, `storm`, each with `pct`, `level` and `change` in points). Not a forecast. Empty when the model cannot be loaded |
| `calibration` | Predicted against observed late share, with the number of flights |
| `calibration_gap` | How far off the readings were on average, in percentage points, weighted by flights per bin (`null` when unknown) |
| `per_flight` | The sharper model's tested accuracies (null if not available) |

The shape is covered by a test, so it only changes on purpose.

The board is also published as a spreadsheet-friendly CSV, one row per airline, hub and direction: https://amir-mirkazemi.github.io/delay-radar/data.csv. Its columns are `generated_at_utc`, `hub`, `airline`, `local_hour`, `direction`, `risk_pct`, `level` and `faa_program`.

The last 24 hours of readings are published too, for anyone who wants to draw their own chart: https://amir-mirkazemi.github.io/delay-radar/history.json. It has `schema_version`, `generated_at_utc`, `hours` and `series`, a list with one entry per hub, airline and direction holding `readings` (`time_utc` in ISO 8601 UTC and `risk_pct`, oldest first). It is empty until the prediction log has history.

Each hub's last day of readings is also a CSV, for example https://amir-mirkazemi.github.io/delay-radar/hubs/ATL.csv, with the columns `hub`, `airline`, `direction`, `time_utc` and `risk_pct` (oldest first, header only while there is no history). The feed that announces a hub changing band comes in two forms with the same item id: `feed.xml` (Atom) and https://amir-mirkazemi.github.io/delay-radar/feed.json (JSON Feed).

Each hub also has its own small file, for example https://amir-mirkazemi.github.io/delay-radar/hubs/ATL.json, so you can read one airport without parsing all of `data.json`. It has `hub`, `city`, `pct`, `level`, `airlines` (that hub's board rows), `what_if` (the made-up-weather answers, or null), `usual` (the comparison with its usual for this hour, or null) and `series` (its last 24 hours of readings). Each is checked against its own contract on every build.

https://amir-mirkazemi.github.io/delay-radar/quality.json says whether the data behind the page looks healthy: `ok`, a list of `problems` in words, the log's size and span, the drift verdict and whether the model file matches its checksum. A monitor can alert on `ok` being false. `make log-check` and `make log-drift` give the long versions.

The build also writes `status.json`, a tiny health summary (`ok` is false when no hub could be scored, plus the hubs and readings scored, how many history points the trend has, and `skipped`: why any hub was left off the board, such as a report older than three hours or an impossible value), and `build.commit`: the short id of the code that made the build (GitHub's `GITHUB_SHA`; `null` when built locally), and `badge.json`, a [shields.io endpoint](https://shields.io/badges/endpoint-badge) file that feeds the live "highest risk now" badge at the top of this README.

Each scheduled run also prints the board on its GitHub Actions summary page, so you can read the latest scores without opening the site.

**Is the log healthy?** `make log-check` (or `python -m delay_radar.log_check path/to/log.csv`) reads the prediction log and reports unusable rows, repeated readings, gaps of more than 90 minutes between runs and hubs missing from the newest run. It exits 1 when it finds a problem and never changes the file.

**Did the outputs change shape?** `make log-drift` compares the last 24 hours of logged risks with earlier ones (a population-stability index: under 0.10 stable, over 0.25 moved) and flags any hub that gave the same number for the last twelve runs. It looks only at what the model said, not at what happened, so it can point to a stuck weather feed but cannot say the model is wrong.

**Is it still updating?** `.github/workflows/freshness.yml` runs hourly and checks the published `data.json`. If the last build is more than three hours old it fails, and GitHub emails the repo owner. The same check runs locally with `PYTHONPATH=src python -m delay_radar.freshness`.

## Layout

- `config.yaml` airlines, hubs, delay threshold
- `src/delay_radar/ingest/` one module per source: `bts`, `iem` (weather archive), `metar`, `faa`, `opensky`, `raw`
- `src/delay_radar/build_dataset.py` tail-number chains, previous-leg features, hub filtering
- `src/delay_radar/train_baseline.py` features, splits, model, evaluation
- `src/delay_radar/tune.py` hyperparameter search with a 3-way split
- `src/delay_radar/hub_traffic.py`, `improve.py` the congestion, separate-model and blend experiments
- `src/delay_radar/quality.py` data quality checks that gate the pipeline
- `src/delay_radar/ingest/bts_download.py` monthly BTS download with zip validation
- `src/delay_radar/retrain.py` retraining, metrics per run, promotion gate
- `src/delay_radar/pipeline.py` the pipeline steps; `dags/` the Airflow DAG
- `src/delay_radar/live_model.py`, `live_score.py`, `monitor.py` weather-only model, live scoring with prediction log, accuracy monitor
- `src/delay_radar/site_data.py`, `site_render.py`, `site_build.py` the live page
- `src/delay_radar/log_check.py` check the prediction log for damage and gaps
- `src/delay_radar/log_drift.py` flag shifted or frozen model outputs
- `src/delay_radar/contracts.py` the promised shape of data.json, history.json and status.json, checked on every build; `docs/data-files.md` is generated from it
- `src/delay_radar/model_card.py` writes `docs/model-card.md`: what the live model is, how it was tested and its limits, from `models/live.json`
- `docs/runbook.md` what to check when the page is old, a run fails or the numbers look odd
- `docs/architecture.md` a diagram and a one-line description of every module
- `src/delay_radar/freshness.py` check that the published page was rebuilt recently
- `.github/workflows/ci.yml` lint, tests, the optional-parts tests, a coverage floor and the Docker build on every push; `audit.yml` checks the pinned packages for known vulnerabilities every week; `live.yml` rebuilds the page every 30 minutes; `freshness.yml` checks it hourly; `.github/dependabot.yml` weekly update PRs, `.github/ISSUE_TEMPLATE/` a bug-report form and `.github/pull_request_template.md` a checklist
- `docs/` a plain-words explanation of the model and a how-to guide, `CHANGELOG.md` what changed and when, `Makefile` shortcuts for the common commands, `CONTRIBUTING.md` how to work on it
- `tests/` over 150 tests covering parsers, the chain logic (including month boundaries), splits, tuning, data quality, downloads, the pipeline, live scoring, the monitor, the page (content, markup, contrast) and this README's links

## Run

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    pytest

Shortcuts: `make setup` (a Python 3.12 environment with the pinned packages), `make doctor` (check this machine can run it), `make check` (lint and tests, what CI runs), `make test`, `make lint`, `make coverage` (which lines the tests never reach; `pip install -r requirements-dev.txt`), `make site` (build the page), `make serve` (build it and open it at http://localhost:8000), `make live-model`, `make live-compare`, `make what-if`, `make log-check`, `make log-drift`, `make log-compact`, `make export-log`, `make site-check` (build, then check the built files), `make status` (how is the live page doing), `make digest` (the board as plain text), `make slo` (did the page stay fresh), `make streaks` (how long each hub has been in its band), `make movers` (the biggest three-hour changes), `make runs` (compare past training runs), `make api` (a read-only HTTP API with OpenAPI docs), `make openapi` (rewrite `docs/openapi.json`), `make cli-docs` (rewrite `docs/cli.md`), `make data-docs` (rewrite `docs/data-files.md`), `make docs` (all three generated docs at once), `make warehouse` (load the log into DuckDB and run the dbt models and tests), `make warehouse-freshness`, `make warehouse-tables` (rewrite `docs/warehouse.md`), `make warehouse-docs`, `make demo` (a sample site with invented weather, no network needed), `make demo-check` (build the sample site and check it the way CI checks the real one), `make run` (any tool by its short name: `make run CMD=digest`, or `python -m delay_radar` to list them all; installing the package also gives a `delay-radar` command), `make freshness`, `make clean`. `make help` lists them all.

Data downloads (BTS zips go in `data/raw/`; weather via `fetch_weather.py`), then:

    PYTHONPATH=src python -m delay_radar.build_dataset
    PYTHONPATH=src python -m delay_radar.train_baseline

Adding an airline needs a retrain, not just a config line: see [docs/adding-an-airline.md](docs/adding-an-airline.md).

## Next

- Apply the Terraform in `infra/gcp/` to a real project and publish the API
- Run the monitor once the first logged month appears in BTS, and publish the live-versus-actual result on the page

## Data sources

BTS Reporting Carrier On-Time Performance, Iowa Environmental Mesonet ASOS archive, NOAA Aviation Weather Center METAR, FAA NAS Status, OpenSky Network.
