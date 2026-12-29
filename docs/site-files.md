# Every file the site publishes

One build writes everything below into `site/public/`, and GitHub Pages serves that folder. Nothing here is
a script: the pages are plain HTML with inline CSS, and `python -m delay_radar.site_verify` fails the build
if a page loads anything from another site or contains a script. The shape of the JSON files is in
[data-files.md](data-files.md).

| File | What it is | Who reads it |
|---|---|---|
| `index.html` | The board: outlook, map, radar, readings, the last 24 hours and 7 days, what-if table, how the model reacts, how far to trust it, questions | People |
| `hubs/<HUB>.html` | One page per hub (for example `hubs/ATL.html`): that hub's readings, weather, usual, the last day with a table behind it, the week, what-if answers and the other hubs | People, search engines |
| `hubs/<HUB>.json` | The same hub as data: airlines, what-if, usual, week and the day's readings | Scripts, the API |
| `hubs/<HUB>.csv` | The same hub's last day of readings as a table: one row per airline, direction and half hour | Spreadsheets |
| `data.json` | The whole board as data, including the outlook sentence and the weekly summary | Scripts, the API, the pages |
| `data.csv` | The board as a table, one row per airline, hub and direction | Spreadsheets |
| `history.json` | The last day of logged readings for every hub, airline and direction | Scripts |
| `status.json` | Did this build score anything, how much, and which code built it | Monitors |
| `quality.json` | Data health: log checks, drift, feed uptime, incidents and the freshness objective | Monitors, the API, the alert |
| `badge.json` | A shields.io badge for the highest reading now | The README |
| `quality-badge.json` | A shields.io badge for data health | The README |
| `feed.xml` | An Atom feed: one new item when a hub changes band | Feed readers |
| `feed.json` | The same single item as `feed.xml`, as a [JSON Feed](https://www.jsonfeed.org/version/1.1/), with the same item id | Feed readers, scripts |
| `manifest.webmanifest` | The web app manifest, so a phone can add the board to its home screen | Browsers |
| `icon.svg` | The radar icon the manifest points to | Browsers |
| `security.txt` | Where to report a problem and when this file goes stale ([RFC 9116](https://www.rfc-editor.org/rfc/rfc9116)). It is at the root because the artifact upload skips hidden folders such as `.well-known` | Researchers |
| `robots.txt` | Lets crawlers in and points at the sitemap | Crawlers |
| `sitemap.xml` | The board and every hub page, with the build date | Crawlers |
| `404.html` | What GitHub Pages shows for an address that does not exist, with a link to each hub | People |

## Rules every file follows

- **Written together.** A build renders and checks every file before it writes any of them, so a bad build leaves the
  previous site up (decision 4).
- **Written atomically.** Each file is written beside its final name and renamed, so a reader never sees half a file.
- **Linked only to itself.** The pages link to these files and to the repository, and to nothing else.
- **Never stale weather.** A hub with no recent weather report is left out of every file rather than filled in (decision 9).
