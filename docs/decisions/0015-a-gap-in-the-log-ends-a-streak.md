# 15. A gap in the log ends a streak

Status: accepted

## Context

"Seattle has been High for 6 hours" is useful, and it is easy to get wrong. The log has one row per run, and runs
fail: a weather feed times out, a build is skipped, the schedule is delayed. If the streak simply counted back
through every earlier row in the same band, a hub that was High at 02:00, unknown until 08:00 and High again at
08:30 would read as High for six and a half hours, and the page would claim more than it knows.

## Decision

`src/delay_radar/streaks.py` walks back from a hub's newest run while the band is the same **and** the time between
two runs is 90 minutes or less (three half-hour slots). Anything longer ends the streak at the later run. A streak
of one run is "just now" and the page leaves the sentence out. The band is worked out from the rounded percentage
with the page's own `level_of_pct`, so a reading that shows as 30% counts as High, as it does everywhere else.

## Consequences

- A streak can be shorter than the truth after an outage, never longer. That is the safe direction (decision 9:
  the page does not make old or missing data look better than it is).
- The same rule applies to the board, the hub files, the API and the terminal tool, because they share one
  function and one constant (`MAX_GAP`).
- A hub with no logged runs has no streak at all: `null` in its hub file and a 404 from `/v1/hubs/{hub}/streak`.
