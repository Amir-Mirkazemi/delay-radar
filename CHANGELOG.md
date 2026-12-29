# Changelog

Notable changes, newest first. Dates are when the change was made.

## 2026-12-29: how long a hub has been in its band, the biggest movers, and a tidier command line

**New**
- **Streaks.** Each hub page says how long the hub has been in its current band ("Seattle has been in the High band for 5.5 hours, since 13:10 UTC"). `data.json` has `streaks`, each hub file has `streak`, the API has `/v1/streaks` and `/v1/hubs/{hub}/streak`, and the digest, the terminal view and the weekly note show it too. A gap of more than 90 minutes between runs ends a streak, so an outage can only make it shorter than the truth (decision 15).
- **Movers.** `python -m delay_radar movers` and `/v1/movers` rank the biggest three-hour rises and falls; the digest says which rose and fell most.
- Hours on hub pages and in the terminal carry the zone name beside the clock ("8 p.m. PST"), daylight saving included.

**Command line and API**
- `python -m delay_radar help <command>`, `--version`, `completion bash|zsh`, `--n` for movers, `--hub` for streaks, `--json` for the hub view; `make streaks`, `make movers` and `make docs`. Every tool and its usage line is in the generated `docs/cli.md`.
- The API describes itself better (tags, summaries, contact, a `Link` header to its docs) and its schema is tested. `docs/data-files.md` now lists the columns of the CSV files.
- The version is written once, in the package, and `pyproject.toml` reads it from there.

**Docs and checks**
- New guide to reading a hub page; README entries for streaks; CONTRIBUTING says to run `make docs`.
- New checks: every module has a docstring and no leftover markers, every document has one top heading, every decision has a status and its sections, every make target is declared phony, and the CSV and sitemap shapes. A cross-check makes the site check fail when a hub file and the board disagree about the build time.
- CI installs ruff from `requirements-dev.txt` instead of a second hard-coded version, so a dependabot bump of that file passes.
- Fixed: `docs/cli.md` was missing the newest options, and the `docs` targets were not declared phony.

## 2026-12-28: one front door for the tools, more of the data as files, and a bigger API

**Tools**
- `python -m delay_radar` lists every tool by a short name and runs one (`python -m delay_radar status`); `make run CMD=digest` does the same, and `pip install -e .` adds a `delay-radar` command. `pyproject.toml` also offers the API, warehouse and dev packages as pip extras, read from the same pinned requirements files (decision 12).
- New: `hub` prints one hub in plain text (or lists them all), `diff` shows which hubs changed band or moved 3 points between two copies of the board (`--json` for scripts), and `week-report` writes the last seven days as Markdown (`--hub` for one hub). Hours are shown on each hub's own clock as well as in UTC, daylight saving included.
- `make demo-check` builds the sample site and runs the site check on it, and CI does the same in a new job.

**Files the site publishes**
- `hubs/<HUB>.csv`: each hub's last day of readings as a table, linked from its page. `feed.json`: the same single item as `feed.xml`, as a JSON Feed with the same id. Both come from data the build already has (decision 13), are in `docs/site-files.md` and `docs/lineage.md`, and the site check fails a build with a missing or malformed one.
- Each hub page gives the calmest and busiest hours on the hub's own clock beside the UTC time.

**API**
- New: `/`, `/v1/bands`, `/v1/network`, `/v1/compare?hubs=ATL,SEA`, and per hub `/airlines`, `/usual` and `/what-if`. `/v1/hubs` can be sorted (`?sort=risk`) and filtered (`?min_pct=20`), and `/readings` takes `?airline=` and `?hours=`.
- Every answer says `X-Content-Type-Options: nosniff`; a 503 says `Retry-After`. `docs/api.md` lists every endpoint and header, and a test fails if it drifts from `docs/openapi.json` (decision 14).

**Repository**
- Decisions 12 to 14, a glossary, an index of the docs, runbook entries, an issue form for "a number looks wrong", a `.gitattributes` that marks generated files, and tests that check every relative link in every Markdown file.
- The model itself is unchanged. Nothing here claims it predicts better. The new files and endpoints appear on the live site after the next scheduled build.

## 2026-12-22: a page for every hub, a week view, a feed and a bigger API

**The site**
- Every hub has its own page (`hubs/ATL.html` and so on): its readings and weather, whether it is higher than usual, the last 24 hours with a table of every reading, its week, the what-if answers and the other hubs. The board, the map, the strips and the footer link to them. Still one file each, no scripts, no outside requests (decision 10).
- The board opens with one plain sentence about which hubs are in the worst band, and ends with six short questions and answers.
- A new "last 7 days" table (average, peak, time in the high band, calmest and busiest UTC hour per hub) from the page's own log; it appears once the log has two days (decision 11).
- New published files: `feed.xml` (an Atom item when a hub changes band), `manifest.webmanifest` and `icon.svg` (add to a phone's home screen), `security.txt`. The sitemap lists every hub page and the not-found page links to each hub. `docs/site-files.md` lists every file.
- Windows high-contrast mode and the more-contrast setting are handled; the section you jump to flashes briefly unless motion is reduced.

**API and tools**
- New: `/v1/summary`, `/v1/hubs?level=`, `/v1/hubs/{hub}/readings`, `/v1/hubs/{hub}/week` and `/v1/version`. Answers carry an `ETag` (and a 304 on a repeat request) and an `X-Request-ID`; browser access is opt-in with `DELAY_RADAR_CORS_ORIGINS`.
- `make digest` prints the board as plain text. The Actions run summary opens with the outlook sentence.
- `data.json` gains `outlook` and `week`; each hub file gains `week` and a one-line `summary`.

**Checks**
- The site check also covers each hub page, the feed, the manifest and the icon, and says how many hub pages it saw. A build of everything switched on is tested end to end, and the hub pages, outlook and feed are tested on forty seeded random boards.
- The sample site (`make demo`) carries its "Sample data" banner on every page it writes, hub pages included, and builds the week too. The coverage floor is now 90%.
- The model itself is unchanged. Nothing here claims it predicts better. The new pages, the feed and the week appear on the live site after the next scheduled build.

## 2026-12-20: a failed run, and the tools to see the next one coming

**Reliability**
- Two live runs failed because aviationweather.gov answered with a 504 and the old retries gave up after 6 seconds. The weather and FAA fetches now wait up to about 75 seconds over five tries, the build step is retried up to three times, and the job's time limit was raised to fit.
- The page still never shows old weather to cover an outage (decision 9).

**Observability**
- Each feed call is timed and logged (`sources.csv`); runs of failures are kept as incidents (`incidents.csv`); `quality.json` gains `sources`, `incidents` and `slo` (95% of half-hour slots scored over 7 days, no gap over 3 hours). The run summary and the page footer say how the feeds are doing.
- Failure alerts name the feed that broke; both Airflow DAGs alert on failure. `make status` and `make slo` check the live page and the objective from a terminal.
- The API gains `/v1/sources`, `/v1/incidents`, `/v1/slo` and `/livez`, with cache headers; `docs/openapi.json` is generated.

**Warehouse**
- Feed checks and incidents load into the warehouse with two new staging views and two marts, a test that the counts add up, freshness on the feed log, three exposures, 4 dbt unit tests and a description for every column (`docs/warehouse.md` is generated).
- Fixed: empty raw tables were loaded untyped, and a log with no readings wrote a Parquet file with a different schema from a full day.

**Developer experience and tests**
- `make setup` and `make doctor`, a `.python-version`, a pre-push hook, a coverage floor (`make coverage`, a CI job) and a weekly dependency audit. Dependabot groups its GitHub Actions updates and skips Airflow major versions.
- More tests: seeded property tests, ingest and command-line edge cases.
- The model itself is unchanged. Nothing here claims it predicts better. The coverage and audit workflows have not yet run on GitHub.

## 2026-12-19: a warehouse, a daily pipeline, an API and cloud code

**Data engineering**
- A dbt project on DuckDB (`warehouse/`) models the prediction log into daily and hub-versus-usual tables with 25 tests, plus a freshness check. `make warehouse` builds it; the SQL is checked against the Python code that computes the same numbers.
- A daily Airflow DAG fetches and validates the log, rebuilds the warehouse and writes one Parquet partition per day; it is safe to retry and backfill. `python -m delay_radar.daily` runs the same steps without Airflow. Docker images for Airflow, the API and the pipeline are included.
- `quality-badge.json` feeds a data-quality badge in the README, and a webhook alert (optional secret `DELAY_RADAR_ALERT_WEBHOOK`) fires once when health changes and when a run fails.
- `make runs` compares past training runs and can copy them to MLflow.

**API and cloud**
- A small read-only FastAPI service (`make api`) serves hubs, daily history and the model summary.
- Terraform in `infra/gcp/` describes a Cloud Run service and job, a private bucket and a scheduler. It has not been applied.

**Docs**
- The README has a fuller architecture diagram and a section on how this would scale 100x; three new decision records.
- The model itself is unchanged. Nothing here claims it predicts better.

## 2026-12-18: a new look, a look inside the model and sturdier data files

**Page**
- A new deep-blue palette in dark and light, a new header with a live status line, a callout for the highest reading and a radar chart of the hubs (the dots pop in one after another). It replaces the landing plane from 2026-12-14.
- Restyled summary card, delay board, map (on a faint grid), 24-hour strips and what-if table, a sticky section bar, and sections that fade in as they scroll into view. Every animation stops under reduced motion, which a test now enforces for all of them. On phones the title comes first and the section bar scrolls sideways.
- New: small charts of how the model's answer moves with each weather input, and a chip per hub saying whether its reading is higher than usual for this hour (once the log has three or more earlier days).
- Keyboard focus is visible, and the what-if table can be scrolled with the keyboard. The browser's address bar and the favicon follow the new palette. The footer links the files behind the page.

**Data**
- `data.json` gains `sensitivity` and `usual`. New files: `quality.json` (log health, drift and the model checksum in one place) and one small file per hub (`hubs/ATL.json` and so on). All are checked against contracts before anything is written.
- `models/registry.json` records the model file's checksum; a file that does not match is refused. `make export-log` writes the prediction log as Parquet plus a daily per-hub rollup.
- Logging a run twice no longer double-counts it, and `config.yaml` is checked when it loads, with every problem listed at once.

**Checks and docs**
- `make site-check` (and the workflow) verifies the built folder: files, links, ids, headings, no scripts or outside requests.
- A security policy, code owners, a feature-request form, four short decision records, a longer model card and new seeded property tests.
- The model itself is unchanged. Nothing here claims it predicts better; the new model views only ask the saved model questions.

## 2026-12-16: a what-if table, safer builds and more checks

**Page and data**
- A what-if table: each hub's reading now, and what the live model says under calm weather, fog, strong gusts and a thunderstorm. These are made-up situations, not forecasts. `make what-if` shows the same table in a terminal.
- Each weather note says when the report was made. `data.json` gains `scenarios`, `calibration_gap` (how far off the readings were on average, in points) and `observed_utc` inside `conditions`.
- Each hub's 24-hour strip ends with its peak in words, and Moderate and High map pins carry a bar or an exclamation mark, so neither depends on color alone.
- The footer links the commit that built the page. `status.json` gains `skipped` (why a hub was left out) and `build.commit`.

**Safer builds**
- A hub whose weather report is garbled, impossible or more than three hours old is left off the board instead of being scored on bad input, and the reason is printed and recorded.
- Weather and FAA requests retry dropped connections and 5xx answers with growing waits.
- `data.json`, `history.json` and `status.json` are checked against a written contract before anything is written; a violation fails the run and the old page stays up. Files are written atomically after everything has rendered.
- Every workflow job has a timeout.

**Checks and docs**
- `make log-check` finds bad rows, duplicates, gaps and silent hubs in the prediction log; `make log-drift` flags shifted or frozen model outputs; `make check` runs what CI runs.
- Generated and tested documents: `docs/data-files.md` (from the contract), `docs/model-card.md` (from the model's metrics, with its limits), plus `docs/architecture.md` and `docs/runbook.md`, whose file and command names are checked against the repo.
- The page-size test now includes the what-if table; the worst case is about 46 KB of the 48 KB budget.
- The model itself is unchanged. Nothing here claims it predicts better.

## 2026-12-14: a map, a landing plane and weather in words

**Page and data**
- An animated plane lands under the headline; the sky behind it follows the network's mood (sun, clouds or a storm). It is decorative, stops for reduced motion and is hidden in print.
- A one-glance summary (average risk, readings per band, calmest reading, its own 24-hour line) and a map of the five hubs with a colored pin each. Busy pins pulse.
- Each airline row says what the weather is: the flight category (VFR to LIFR), a summary line and what to watch.
- The link preview quotes today's numbers. `status.json` is a tiny health file for monitors.
- `data.json` gains `network`, `hubs` and `conditions`.
- Fixed: the pulse kept running for visitors who asked for reduced motion (a CSS specificity slip); map labels were unreadable on phones.

**Model tooling**
- 13 candidate weather features and `make live-compare`, which tests them on the strict future split and recommends them only on a clear, measured gain. The shipped model is unchanged and no gain is claimed until that has been run on the real data.

**Tests**
- Every new part is also checked on the 40 seeded random boards; page-size, gzip and contrast budgets cover the new parts; the snapshot and README preview include them.

## 2026-12-12: a day of history, charts and stricter tests

**Page and data**
- Each risk bar has a 24-hour trend line and a note saying how far it moved in the last three hours.
- A 24-hour heat strip per hub, and the reliability check is now a chart (the table is one click away).
- Bars compare the sharper per-flight model with the do-nothing guesses on one scale.
- `history.json` publishes the last day of readings; `data.json` gains `change_3h` and `day_strip`.
- Fixed: a reading such as 29.99% showed as "30%" but was labeled Moderate. The label now follows the number shown.

**Tests**
- 40 seeded random boards check the invariants (CSV matches the board, highest is the maximum, badge color matches the level).
- Page size and self-containment budgets, contrast checks for the charts, and a golden-file snapshot of the whole page.
- The README shows a preview image made from the sample data.

## 2026-12-11: easier to use, read and contribute to

**Page and data**
- The board is a proper ARIA table, with a skip link for keyboard users.
- Printing the page gives clean black-on-white output with the risk bars kept.
- `data.csv` (spreadsheet-friendly board), `badge.json` (feeds the live badge in the README) and `sitemap.xml` are published with every build.

**Docs and tooling**
- `docs/how-it-works.md` explains the model in plain words; a test keeps its numbers equal to the saved metrics.
- `CONTRIBUTING.md`, a bug-report form and a pull request checklist.
- README gets a CI badge and a live "highest risk now" badge.
- Plain `pytest` works without setting `PYTHONPATH` (`pytest.ini`).
- `.editorconfig`, plus a test that keeps text files free of tabs, trailing spaces and missing final newlines.

## 2026-12-09: the live page and its safety nets

**Page**
- Shows the single riskiest hub and direction above the board, or says everything is calm.
- Color legend under the board; light color scheme for visitors who ask for it (contrast checked in tests).
- Rows and bars animate in with CSS only, switched off for reduced-motion settings.
- Favicon, link-preview tags, a 404 page and `robots.txt`. An open tab reloads every 15 minutes.

**Data**
- `data.json` is documented and its shape is pinned by a test (`schema_version` 1).
- Each scheduled run prints the board on its GitHub Actions summary page.

**Automation and checks**
- Hourly freshness check fails (and emails the owner) if the page has not been rebuilt in three hours.
- Dependabot opens weekly update PRs, but not major upgrades of pandas, numpy, scipy, pyarrow or scikit-learn: they must move together with the saved model.
- CI runs ruff for syntax errors and unused or undefined names, then the tests, then the same tests inside the Docker image.
- New tests check the page markup is well formed, the README's links point at real files, and the airline config is complete.

**Docs and tooling**
- `docs/adding-an-airline.md` explains why a new airline needs a retrain, not just a config line.
- `Makefile` shortcuts: `make test`, `lint`, `site`, `serve`, `live-model`, `freshness`.

## 2026-12-08: reproducible installs

- Dependencies pinned to the versions the model was trained with.
- The live model records its scikit-learn version and refuses to load under a different one, with a message that says how to fix it.
- Architecture diagram added; the `live-data` branch that keeps the prediction log is documented.

## Earlier

- Monthly Airflow pipeline: download, weather refresh, data checks, retrain with a promotion gate.
- Live scoring from NOAA METAR and FAA status, published as a static page every 30 minutes.
- Per-flight model tuned and tested on a strict future split (see Results in the README).
