# Model card: the live delay model

Generated from `models/live.json` by `python -m delay_radar.model_card`; do not edit by hand.

## What it is

A gradient-boosted classifier (scikit-learn `HistGradientBoostingClassifier`) that gives the chance a flight is late, from the current weather report at the hub and the time of day, week and year. "Late" means 15 or more minutes behind schedule, the US government (BTS) definition. It is scored every 30 minutes by GitHub Actions and published as one static page.

## Inputs

- Calendar and flight type: `airline`, `direction`, `month`, `day_of_week`, `sched_hour`
- Weather at the hub: `temp_f`, `vis_mi`, `wind_kt`, `gust_kt`, `ceiling_ft`, `thunder`

## How it was tested

Trained on earlier flights and tested on the most recent flights it never saw (219,927 flights). The late rate in that test was 27.3%.

| Measure | Model | Do-nothing guess |
|---|---|---|
| Accuracy | 74.7% | 72.7% (always "on time") |
| Brier score (lower is better) | 0.173 | 0.202 (always the average) |
| AUC | 0.725 | 0.500 |

The Brier score is 0.029 lower than the constant guess.

## Does a reading mean what it says?

| Model said | Actually late | Flights |
|---|---|---|
| 9.6% | 9.1% | 43,983 |
| 16.2% | 15.3% | 43,972 |
| 24.4% | 25.0% | 43,997 |
| 35.1% | 34.9% | 43,967 |
| 52.3% | 52.4% | 44,008 |

On average the readings were 0.5 points away from what happened, weighted by flights.

## How to look inside it

These views only ask the saved model questions. None of them measures how good it is.

- The what-if table (`src/delay_radar/scenarios.py`) re-scores each hub under made-up weather: clear, dense fog, strong gusts, a thunderstorm.
- The reaction charts (`src/delay_radar/sensitivity.py`) change one weather input at a time and show how the model's average answer moves. They show what the model learned, which is not always cause and effect: weather inputs travel together in the real world.
- The "usual for this hour" chips (`src/delay_radar/usual.py`) compare a hub with its own past readings from the log.

## Which file is it?

`models/registry.json` records the model file's SHA-256, size and headline metrics (`src/delay_radar/registry.py`). The file is checked against that record before it is loaded, so a swapped or damaged model is refused rather than used.

## Limits

- It sees weather and the calendar only. It does not know about the aircraft, the crew, the schedule or the flight's inbound leg, so it cannot see delays that start there.
- As a yes-or-no call it is only modestly better than always guessing "on time". Use it as a risk gauge.
- It was trained on past US flights from the five hubs in config.yaml and says nothing about other airports.
- Weather it has rarely seen (a major snowstorm, a hurricane) may get a less reliable number; the test above does not isolate those cases.
- The test is on the most recent 61 days of data it was fit without. Conditions that change later, such as a new schedule or a new airline operating pattern, are not tested.
- A reading is the chance a typical flight at that hub, airline and hour is late. It is not a statement about any one flight.

## Bands used on the page

Low is under 15%, Moderate is 15% to 29%, High is 30% and above, judged on the rounded number the page shows.

The data files that carry these numbers are described in `docs/data-files.md` (data.json, history.json, status.json, quality.json).
