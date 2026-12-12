# Contributing

Thanks for taking a look. This is a small project, so the process is short.

## Set up

    python -m venv .venv && source .venv/bin/activate
    make install

Run the checks before you push:

    make test
    make lint

`make help` lists every shortcut. CI runs the same lint and tests, then the tests again inside the
Docker image.

## Ground rules

- **One change per commit**, with a message that says what changed and why. Small commits are easier
  to review and to revert.
- **Add a test with every change.** If the page, `data.json` or `data.csv` changes shape, the test
  that pins it should change in the same commit.
- **Do not bump the scientific stack on its own.** pandas, numpy, scipy, pyarrow and scikit-learn are
  pinned to the versions the saved model was trained with. Upgrade them together, retrain, and check
  the new model against the old one. Dependabot is set up to leave their major upgrades alone.
- **Keep the page self-contained**: inline CSS, no scripts, no external requests.
- **Say what you could not check.** If a result depends on data you could not download, write that in
  the README or the commit message instead of guessing.

## Common changes

- **A new airline** needs data and a retrain, not just a config line. Follow
  [docs/adding-an-airline.md](docs/adding-an-airline.md).
- **A new column in `data.json`** is fine. Renaming or removing one means bumping `SCHEMA_VERSION` in
  `src/delay_radar/site_data.py` and updating the table in the README.
- **A change to the model** goes through the strict future test described in the README, and the
  numbers in the README and `docs/how-it-works.md` must still match `models/latest.json`.

## Reporting a problem

Open an issue with what you saw, what you expected, and the time of the build if it is about the
live page. The "Is it still updating?" check in the README explains how to see when the page last
rebuilt.
