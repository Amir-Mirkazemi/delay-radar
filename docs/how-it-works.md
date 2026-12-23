# How Delay Radar works, in plain words

This page explains the project without assuming you know machine learning. The [README](../README.md)
has the full tables and the commands.

## The question

"Will this flight land or leave 15 or more minutes late?" That is the definition the US government
(BTS) uses for a late flight. About 27% of flights at these five hubs are late by that definition.

## What the model learns from

- **Three years of real flights**: 3.6 million flights from BTS, for five airlines at their main hubs.
- **Weather at the hub, hour by hour**: temperature, visibility, wind, gusts, rain or snow, cloud
  ceiling, thunder.
- **What the aircraft did earlier that day**: a plane that landed 40 minutes late is likely to leave
  late again. Delay travels along the aircraft's day, so this is the strongest signal.
- **How the hub is doing right now**: the late rate over the last few hours.

## Two forecasts, because they answer different questions

| Forecast | When it is made | Accuracy | Guessing "on time" every time |
|---|---|---|---|
| Arrivals | After the plane has taken off | 94.7% | 77.4% |
| Departures | Before departure | 84.6% | 67.9% |

Arrivals are easier because by takeoff we already know how late the plane left. Departures are
harder because the cause of a delay (a mechanical issue, a late crew) often is not recorded anywhere
until after it happens.

## How it was tested without cheating

The model is trained on everything **before** the last 61 days, then scored on those 61 days, which it
has never seen. That mimics real use: you only ever forecast the future. A model that was shown the
test flights while it learned would look better than it is.

## Why the live page uses a simpler model

The sharper model needs each flight's schedule and aircraft history. Free live feeds do not include
that. So the live page uses a **weather-only model** for "a typical flight of this airline at this hub
this hour". It is much weaker as a yes-or-no call (AUC 0.725), but its probabilities are honest: when
it says 40%, about 4 in 10 such flights really were late. The page shows that check as a table.

Could it be better? Probably a little: there are weather clues the model is not given yet, such as
how bad the visibility is as a category, or whether gusts are far above the steady wind. A separate
check (`make live-compare`) tests those ideas on the same never-seen days and only recommends them if
they clearly help, so a change has to earn its place with a measurement. Until it has been run, the
live model is exactly the one described above.

## How to read a number on the page

- **12% Low** means: out of 100 typical flights like this one, about 12 would be late.
- It is a gauge of the conditions, not a promise about your flight.
- Colors: under 15% is low, 15% to 29% moderate, 30% or more high.

## What would change the number?

The what-if table keeps everything about a reading the same (airline, direction, hour of day) and swaps
in made-up weather: clear and calm, dense fog, strong gusts, a thunderstorm. It shows the model's own
answer, so you can see what it has learned. It is not a forecast of any of those.

## How does the model react to weather?

A second set of small charts changes one input at a time (visibility, wind, gusts, cloud ceiling,
temperature) and shows how the model's average answer moves across today's readings. All charts share
one scale, so a steeper line means that input matters more to the model. This shows what the model
learned. It is not proof that, say, low visibility causes delays: weather inputs travel together in real
life, and the model only knows the patterns.

Next to the board, a chip per hub says whether its number is higher than usual, about usual or lower than
usual for this hour of the day. "Usual" is the median of the same hour on earlier days in the page's own
prediction log, so it only appears once a hub has three or more earlier days.

## One page for each airport

Each hub has its own page (for example `hubs/ATL.html`), linked from the board, the map and the footer. It
shows only that airport: the readings for its airline, the weather behind them, whether the number is higher
than usual, the last 24 hours with a table of every reading, the what-if answers and the other hubs. It is the
same data as the board, shown for one place, and it is just as plain a page: no scripts, nothing loaded from
anywhere else.

## The last 7 days

Once the page's log has two days of readings, a table and each hub page say how the week went: the average
reading, the peak, how often the hub sat in the high band and which hours (in UTC) it tended to be calmest
and busiest. Each reading is the hub's worst departure or arrival risk in one run. With fewer than two days
the section is left out, because a week made of a few readings is a guess.

## What keeps it running

- The page is rebuilt every 30 minutes by a scheduled GitHub Actions workflow.
- A second workflow checks every hour that the page really was rebuilt, and fails (so GitHub emails
  the owner) if it is more than three hours old.
- A monthly Airflow pipeline downloads new BTS data, checks it, retrains the model, and only replaces
  the current model if the new one is not worse.
- Before a number is scored, its weather report is checked: an impossible value or a report more than
  three hours old leaves that hub off the page rather than giving it a made-up number.
- Before the files are published, they are checked against a written contract. If anything is wrong the
  run fails and the previous page stays up.
- The tests check the parsers, the data checks, the page and the README itself.
