# Changelog

Notable changes, newest first. Dates are when the change was made.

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
