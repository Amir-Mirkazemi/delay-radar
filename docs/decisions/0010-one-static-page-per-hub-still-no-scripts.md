# 10. One static page per hub, still no scripts

Status: accepted

## Context

The board answers "where is it bad right now". Someone who flies out of one airport wants that airport:
its readings, weather, how it compares with its usual and the last day. A single page with a filter would
need JavaScript, which decision 2 rules out, and a link to "my airport" has nowhere to land on a page that
shows everything at once.

## Decision

Each build writes `hubs/<HUB>.html` beside `hubs/<HUB>.json`, rendered by `src/delay_radar/site_hub.py` from the
data already assembled for the board. The page reuses the board's own pieces (the row, the legend, the 24-hour
strip, the what-if table), adds a table of every reading behind the strip, and is one file with inline CSS, no
scripts and no outside requests. The board, the map and the footer link to it.

## Consequences

- A hub has an address that can be bookmarked, shared and found by a search engine, and the sitemap lists it.
- Each hub page is a separate file of about 28 KB, so the board does not get heavier and nothing is loaded that the reader did not ask for.
- `site_verify` checks each hub page like the board, and that every hub file has its page and the reverse, so a
  hub can never be half published.
- A hub with no weather report has no page this build. The old page is not kept (decision 9).
- Adding a hub to `config.yaml` adds its page with no further work.
