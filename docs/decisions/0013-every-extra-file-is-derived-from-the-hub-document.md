# 13. Every extra file is derived from data the build already assembled

Status: accepted

## Context

People asked for the data in other shapes: a spreadsheet-friendly file per hub, a JSON feed alongside the Atom
feed, local clock times next to UTC. Each could be produced by a new query or a new fetch, but the build is
meant to be one pass over one assembled board (decisions 2 and 4).

## Decision

`hubs/<HUB>.csv` is written from the same hub document as `hubs/<HUB>.json`. `feed.json` is written from the
same board data and item id as `feed.xml`. Local hours come from a pure function of the UTC hour, the hub and
the date (`src/delay_radar/localtime.py`). None of them reads the log, the model or the network again, and the
site check (`site_verify`) fails a build in which a hub's CSV is missing beside its JSON.

## Consequences

- A new view of the data costs one small function and a catalogue row in `docs/site-files.md`, which a test
  insists on.
- The CSV, the JSON and the page cannot disagree, because they come from one document.
- Local time depends on daylight saving, so the same UTC hour is worded differently in summer; the UTC time is
  always shown next to it.
- Hubs whose time zone is not in the table simply show UTC.
