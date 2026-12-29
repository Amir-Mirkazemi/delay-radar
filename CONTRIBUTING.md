# Contributing

Thanks for taking a look. This is a small project, so the process is short.

## Set up

    make setup                      # a Python 3.12 .venv with the pinned packages
    source .venv/bin/activate
    make doctor                     # says what to fix if anything is off

Use Python 3.12 (see `.python-version`): the pinned pandas, numpy and pyarrow have no builds for newer
Pythons yet. Use a virtual environment so installs never touch your global Python. If `make doctor`
reports a problem, fix that first; it is faster than reading a pip traceback. `make install` alone installs the
pinned packages into whichever environment is active.

Run the checks before you push:

    make test
    make lint

`make site-check` builds the page and checks the built files, and `make demo` builds a sample site with invented weather when you have no network. `make help` lists every shortcut. CI runs the same lint and tests, then the tests again inside the
Docker image.

## Ground rules

- **One change per commit**, with a message that says what changed and why. Small commits are easier
  to review and to revert.
- **Add a test with every change.** If the page, `data.json` or `data.csv` changes shape, the test
  that pins it should change in the same commit.
- **A red "Dependency audit" run is a reason to read, not to bump.** It runs weekly against the pinned
  packages. Read the advisory, check whether it applies to how the project uses the package, and if a
  bump is right, do it with the retrain-and-compare steps below.
- **Do not bump the scientific stack on its own.** pandas, numpy, scipy, pyarrow and scikit-learn are
  pinned to the versions the saved model was trained with. Upgrade them together, retrain, and check
  the new model against the old one. Dependabot is set up to leave their major upgrades alone.
- **Keep the page self-contained**: inline CSS, no scripts, no external requests.
- **Say what you could not check.** If a result depends on data you could not download, write that in
  the README or the commit message instead of guessing.

## Common changes

- **A new airline** needs data and a retrain, not just a config line. Follow
  [docs/adding-an-airline.md](docs/adding-an-airline.md).
- **A new column in `data.json`** is fine. Add it to `src/delay_radar/contracts.py`, regenerate
  `docs/data-files.md` with `python -m delay_radar.contracts`, and add a row to the README table
  (a test fails if any of them is stale). Renaming or removing one means bumping `SCHEMA_VERSION` in
  `src/delay_radar/site_data.py`.
- **A new published file** (anything `site_build.py` writes) needs a row in
  [docs/site-files.md](docs/site-files.md), an entry in `REQUIRED` in `src/delay_radar/site_verify.py` so a
  missing or broken one stops a publish, and a line in the list in `tests/test_site_build.py`. A test builds the
  whole site and fails if the catalogue and the folder disagree. A file that exists once per hub (like
  `hubs/<HUB>.csv`) is written from the hub document in `site_data.hub_docs`, so it cannot disagree with the JSON.
- **A change to the page's markup or CSS** shows up as a diff in `tests/fixtures/golden_page.html`. Regenerate it
  with `UPDATE_GOLDEN=1 python -m pytest tests/test_golden_page.py`, then read the diff before committing.
- **A new API endpoint** needs a response model, a test, and `make openapi` to rewrite `docs/openapi.json` (a test
  fails if it is stale).
- **A new command-line tool** is one module with a `main` and a docstring whose first line says what it does. Add
  it to `COMMANDS` in `src/delay_radar/__main__.py` so `python -m delay_radar` lists it (a test checks the list is
  alphabetical and every entry runs), and name the module in `docs/architecture.md`.
- **Not sure which generated doc is stale?** `make docs` rewrites `docs/openapi.json`, `docs/cli.md` and
  `docs/data-files.md` in one go; then `git diff docs` shows what changed. Run it before you push a change to a tool,
  an endpoint or a data file.
- **A new module** under `src/delay_radar` must be named in `docs/architecture.md`; a test checks.
- **A choice that shapes the project** gets a short record in [docs/decisions](docs/decisions/README.md).
- **After retraining the model**, run `python -m delay_radar.registry` (training does it for you) so the
  recorded checksum matches the new file.
- **A change to the model** goes through the strict future test described in the README, and the
  numbers in the README and `docs/how-it-works.md` must still match `models/latest.json`.

## Reporting a problem

Open an issue with what you saw, what you expected, and the time of the build if it is about the
live page. The "Is it still updating?" check in the README explains how to see when the page last
rebuilt.
