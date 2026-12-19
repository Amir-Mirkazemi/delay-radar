# Adding an airline

The page and the live scorer read their list of airlines from `config.yaml`. The models, though, only
know the airlines they were trained on. Adding a row to the config **without retraining** would put a
number on the page that the model never learned, so do all four steps.

## 1. Add it to `config.yaml`

    - {name: JetBlue, bts_code: B6, callsign_prefix: JBU, hub: JFK}

- `name` is the label on the page and in the training data.
- `bts_code` is the carrier code in the BTS on-time files (`Reporting_Airline`).
- `callsign_prefix` is the three-letter ICAO prefix used to match live aircraft.
- `hub` is the airport where the airline is measured. If it is a new airport, also add it to
  `HUB_TZ` in `src/delay_radar/ingest/iem.py` (its time zone). Airports are US ICAO codes
  of the form `K` plus the IATA code.

`tests/test_config.py` checks that every entry has these fields, that names, carrier codes and prefixes
are unique, and that every hub has a time zone.

The file is checked every time it loads (`python -c "from delay_radar.config import load_config; load_config()"`). A missing field, a code that is not the right shape, a repeated name or code, or a hub without a city and coordinates stops with one message that lists every problem.

## 2. Get the weather and flights for the new hub

    PYTHONPATH=src python -m delay_radar.fetch_weather        # weather for any new hub
    # BTS monthly files already contain every carrier; the DAG or bts_download re-reads them

Rebuild the training table from the saved BTS months (`build_dataset`). The quality checks in
`quality.py` will reject the build if the new airline has rows at the wrong hub.

## 3. Retrain both models

    PYTHONPATH=src python -m delay_radar.retrain              # per-flight model, with the promotion gate
    PYTHONPATH=src python -m delay_radar.live_model           # weather-only model used by the page

Check `models/latest.json` and `models/live.json` for the new tested numbers, and update the README
results table with them. Commit `models/live.json` and `models/live.joblib`.

## 4. Look at the page

    PYTHONPATH=src python -m delay_radar.site_build

Open `site/public/index.html`. The new airline should appear as its own row. If its hub has no weather
report at that moment, it is listed under "No current weather report" instead of showing a made-up value.

## Why this is not automatic

A model's accuracy for an airline is only known once it has been tested on that airline's history. The
steps above produce that test; the page then reports it honestly, like the five existing airlines.
