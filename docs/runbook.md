# Runbook: when something looks wrong

Start with what you can see, then follow the matching section. Commands run from the repo root;
`make help` lists the shortcuts.

## The page looks old

1. Open `status.json` next to the page. `generated_at_utc` is the last good build; `build.commit` is the code that made it.
2. In GitHub, open Actions, then the workflow "Live page". A red run says which step failed. The freshness workflow also emails the owner when the page is more than three hours old.
3. Run `make freshness` to see the same check the hourly job runs.

A failed run leaves the previous page up on purpose. A stale page is better than a blank or wrong one.

## A run failed with "No current weather for any hub"

The build found no usable weather. The message ends with `Left out:` and the reason for each hub.
`report is N hours old` means NOAA stopped updating that station; `outside` means a value that cannot be real.
Both usually fix themselves. If one hub stays out for a day, check its station on aviationweather.gov.

## A run failed with a 504, a timeout or "Connection reset"

That is the weather or FAA server being down, not a bug here. The run already tried five times over about
75 seconds and then repeated the whole step up to three times, so it only fails when the outage lasts several
minutes. The next scheduled run (30 minutes later) tries again by itself.

To confirm, run `python -m delay_radar.sources` (or read the "Feed" lines at the bottom of the run's summary
page): a feed with a few failures in 7 days and a failure at the time of the red run is an outside outage. The
failed-run alert also names the feed and says so. GitHub sometimes skips or delays scheduled runs under load,
so a gap of an hour or two with no failure at all is not a bug either; `make freshness` only complains after
three hours.

Act when the same feed fails for many runs in a row, or when the error is not a 5xx or a timeout (for example a
`KeyError`): then the feed's format changed, and the parser in `src/delay_radar/ingest/` needs a look.

To see what happened over time, `python -m delay_radar.incidents` lists the recent times the data was unhealthy,
and `quality.json` carries the same list (`incidents`) next to the feed uptime (`sources`).

## A run failed with "Refusing to publish"

A file broke its contract (`src/delay_radar/contracts.py`, described in `docs/data-files.md`). The message gives the path of each
problem, for example `data.json.board[0].departure.pct: 250 is outside 0 to 100`. Nothing was written, so the live site is untouched.
Reproduce locally with `make site`.

## A hub page is missing, or the check says "hubs/ATL.html is missing"

A hub gets a page only when it was scored in that build: `hubs/<HUB>.html` and `hubs/<HUB>.json` are written together,
and `python -m delay_radar.site_verify` fails the run if one is there without the other. If a hub has no page, it
had no current weather report in the last build (the run log names it after "Left out:"; see the weather section
above). The page comes back on the first build that scores it. `make site-check` reproduces the check, and
`make digest` prints the hubs the published `data.json` has. The week on a hub page and in `data.json` is empty
until the log has two days of runs, which is normal on a young log.

## A hub's CSV or the JSON feed is missing or fails the check

`hubs/<HUB>.csv` is written beside `hubs/<HUB>.json` from the same document, and `feed.json` beside `feed.xml` from
the same board, so a missing one means the build did not finish rendering, not that a source failed. The check names
the file ("hubs/ATL.csv is missing", "the first line should be hub,airline,..." or "feed.json is not a JSON Feed").
Run `make demo-check` to reproduce it without a network: if the sample site passes, the code is fine and the failed
run is about the data (see "The page looks old" above). A CSV with only its header line is normal for a hub with no
logged readings yet.

## A streak looks too short

"Seattle has been High for 20 minutes" when you know it was High all morning means the log has a hole: a run that
failed or was skipped. A gap of more than 90 minutes between two runs ends a streak on purpose (decision 15).
`python -m delay_radar log-check` lists the gaps, and `python -m delay_radar streaks` shows what the log says right
now. A streak of one run is shown as "just now" on the terminal and left out of the page.

## What changed between two builds?

Save `data.json` before a run (or take the published one), build again, then
`python -m delay_radar diff old/data.json new/data.json`. It names each hub that changed band or moved 3 points or
more, and each hub that appeared or vanished, which is the first thing to look at when a page "jumped".
`python -m delay_radar hub SEA` prints one hub from the published page, and
`python -m delay_radar week-report` writes the last seven days as Markdown from the log.

## Numbers look odd

- `make what-if` shows what the model says for each hub under calm, fog, gusty and storm weather. A hub whose answer does not move is a hint that its weather input is stuck.
- `make site-check` builds the page and then checks the built files: every file present and valid, in-page links that land, no repeated ids, no scripts or outside requests. The workflow runs the same check (`python -m delay_radar.site_verify`) before publishing.
- `make demo` builds a sample site into `site/demo` with invented weather and the real model, no network needed. The page carries a "Sample data" banner and the folder a `DEMO.txt`; never publish it.
- `make warehouse` rebuilds the DuckDB warehouse from the log and runs all dbt tests; a failing test names the model and stops the build. Query it with `python -m delay_radar.warehouse query "select * from analytics.mart_daily_hub"`. The database is `warehouse/target/delay_radar.duckdb` (not committed); delete it any time, it is rebuilt from the log.
- `python -m delay_radar.log_export` writes the whole log; `delay_radar.log_export.export_day(path, "2026-12-18")` writes one UTC day as `dt=2026-12-18/readings.parquet`, replacing that partition, so any day can be re-run or backfilled safely.
- `make log-compact` writes a cleaned copy of the log next to it (`log.cleaned.csv`): damaged and repeated rows dropped, oldest first, optionally only the last N days with `ARGS="path --keep-days 90"`. It never changes the original; compare, then swap it yourself on the `live-data` branch.
- `make export-log` writes the prediction log as `exports/readings.parquet` (typed, compressed) and `exports/daily.csv` (one row per day and hub: runs, readings, mean, max and share of High readings) for notebooks or DuckDB. The `exports/` folder is not committed.
- `make log-drift` flags a hub that gave the same number for twelve runs and compares recent outputs with earlier ones.
- `make log-check` finds bad rows, gaps between runs and hubs missing from the newest run. Pass `ARGS=path/to/log.csv` to check a copy.

The log lives on the `live-data` branch as `log.csv`; copy it down to check it locally.

## The daily pipeline (Airflow)

`docker compose up --build` starts Airflow at http://localhost:8080 with both DAGs. `delay_radar_daily` runs at
07:00 UTC: fetch the log from the `live-data` branch, validate it, rebuild the warehouse (a failing dbt test stops
the day), write that day's readings as `data/daily/exports/dt=<day>/readings.parquet` and a `report-<day>.json`.

- **A task failed:** open its log in the Airflow UI. A download problem retries by itself (3 times, growing waits). "does not look like the prediction log" means the URL returned something else; "damaged" means more than 1% of rows are bad, so run `make log-compact`; "dbt build failed" names the failing test.
- **Rebuild old days:** `docker compose exec airflow airflow dags backfill delay_radar_daily -s 2026-12-15 -e 2026-12-17`. Every step replaces its own output for the day, so running a day twice is safe.
- **Without Airflow:** `python -m delay_radar.daily [YYYY-MM-DD]` runs every step once for that UTC day (default: yesterday), and `docker/pipeline.Dockerfile` packages it as a one-shot container. It stops at the first failing step, and running it again for the same day is safe.

## Getting alerts

Optional, and free: create a Slack (or Discord, with `/slack` added to its webhook URL) incoming webhook, then add it
as a repository secret named `DELAY_RADAR_ALERT_WEBHOOK` (Settings, Secrets and variables, Actions). The live run then
posts once when the data turns unhealthy, once when it recovers and once when a run fails. A problem that lasts a day
sends one message, because each run compares itself with the `quality.json` already published. Without the secret, the
same problems still show as warnings on the run page. A failed run names the feed that failed last (for example "weather: HTTPError: 504 ... looks like an outage at the source").

The Airflow pipelines use the same webhook: when a task fails after its last retry, the message says which DAG and task and links its log. For the local Airflow in `docker-compose.yaml`, export `DELAY_RADAR_ALERT_WEBHOOK` in your shell before `docker compose up`; the file only passes the variable through and never contains it. The README's "data quality" badge shows the current state.

## `quality.json` says `ok: false`

`problems` lists what it found, in these words:

- **bad log rows** or **repeated log rows**: some rows have a damaged time, hub, direction or risk, or repeat an earlier reading. The page ignores them. `make log-compact` writes a cleaned copy.
- **gaps between runs**: a scheduled run was missed (more than 90 minutes with no reading). Look at the Actions history for failed runs; the log itself is fine.
- **silent hubs**: a hub is missing from the newest run, usually a stale or garbled weather report. The run's output says why (`Not scoring ...`).
- **stuck readings**: a hub gave the same number for twelve runs, which usually means a frozen feed rather than calm weather.
- **model outputs moved**: recent risks look different from earlier ones (`make log-drift` has the detail). Weather really can change; it is a prompt to look, not proof the model is wrong.
- **model file does not match its checksum**: `models/live.joblib` is not the file recorded in `models/registry.json`. Restore it from git. If you retrained on purpose, run `python -m delay_radar.registry`.

## The model needs retraining

`make live-model` retrains the weather-only model from the training table and rewrites `models/live.json`.
Then run `python -m delay_radar.model_card` so `docs/model-card.md` matches, and `python -m delay_radar.contracts` if the data files changed.
`make live-compare` tests whether extra weather features help before you adopt them.

## Before you push

`make test` and `make lint` are what CI runs. The golden page test fails when the page's markup or styles change on purpose; regenerate it
with `UPDATE_GOLDEN=1 make test` and read the diff before committing.
