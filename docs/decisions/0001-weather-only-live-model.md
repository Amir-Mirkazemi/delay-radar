# 1. The live model uses weather only

Status: accepted

## Context

The monthly model can use schedule, route and aircraft data, but none of that is known for a flight
that has not been booked in the feeds Delay Radar reads. What is public, free and current is airport
weather (NOAA METAR) and FAA airport status. The page has to be scored every 30 minutes without
any account or key.

## Decision

The live page uses a weather-only model (airline, direction, month, weekday, scheduled hour and the
latest weather). It reports a risk for a typical flight of each airline at its hub, not for a flight number.

## Consequences

- It is only modestly better than always guessing "on time" as a yes/no call (accuracy 74.7% against 72.7%,
  AUC 0.725), so the page calls it a risk gauge and shows the calibration chart beside it.
- Its probabilities are well calibrated (about 0.6 points off on average), which is what the number on
  the page relies on.
- Nothing on the page may suggest more accuracy than that. New views of the model (what-if table,
  sensitivity charts) only ask the saved model questions; they never claim a better model.
