# Shortcuts for the commands in the README. Run `make help` to list them.
PY ?= python
export PYTHONPATH := src

PYTHON312 ?= python3.12
COVERAGE_MIN ?= 90

.PHONY: help setup doctor install test lint coverage check live-model live-compare what-if log-check log-drift log-compact export-log site site-check demo demo-check run status digest slo streaks movers runs api openapi cli-docs data-docs docs warehouse warehouse-freshness warehouse-docs warehouse-tables serve freshness clean

help:
	@grep -E "^[a-z-]+:.*##" $(MAKEFILE_LIST) | awk -F":.*## " "{printf \"  %-12s %s\\n\", \$$1, \$$2}"

setup:  ## Create .venv with Python 3.12 and install the pinned dependencies
	$(PYTHON312) -m venv .venv
	.venv/bin/python -m pip install -r requirements.txt
	@echo "Done. Next: source .venv/bin/activate && make doctor"

doctor:  ## Check this machine can run the project (Python version, pinned packages, saved model)
	$(PY) -m delay_radar.doctor

install:  ## Install the pinned dependencies
	$(PY) -m pip install -r requirements.txt

test:  ## Run the test suite
	$(PY) -m pytest -q

lint:  ## Check for syntax errors and unused or undefined names (needs: pip install ruff)
	$(PY) -m ruff check src tests dags

coverage:  ## Run the tests and show which lines of src/ they never reach (needs requirements-dev.txt)
	$(PY) -m pytest -q --cov=delay_radar --cov-report=term-missing:skip-covered --cov-fail-under=$(COVERAGE_MIN)

check: lint test  ## Everything CI runs: lint, then the tests

live-model:  ## Retrain the weather-only model used by the live page
	$(PY) -m delay_radar.live_model

live-compare:  ## Test whether the extra weather features help (needs the training table)
	$(PY) -m delay_radar.live_compare

what-if:  ## Show the live model's answer for each hub under made-up weather (ARGS="ATL --hour 8")
	$(PY) -m delay_radar.scenarios $(ARGS)

log-check:  ## Check the prediction log for bad rows, gaps and silent hubs (ARGS=path/to/log.csv)
	$(PY) -m delay_radar.log_check $(ARGS)

log-drift:  ## Check whether the model's recent outputs shifted or froze (ARGS=path/to/log.csv)
	$(PY) -m delay_radar.log_drift $(ARGS)

log-compact:  ## Write a cleaned copy of the prediction log (ARGS="path --keep-days 90")
	$(PY) -m delay_radar.log_compact $(ARGS)

export-log:  ## Write the log as Parquet plus a daily rollup into exports/ (ARGS=path/to/log.csv)
	$(PY) -m delay_radar.log_export $(ARGS)

site:  ## Score now and build site/public/index.html
	$(PY) -m delay_radar.site_build

site-check: site  ## Build the page, then check the built files (links, ids, no outside requests)
	$(PY) -m delay_radar.site_verify

demo:  ## Build a SAMPLE site (invented weather, real model) into site/demo with no network
	$(PY) -m delay_radar.demo

demo-check: demo  ## Build the sample site, then check it like the real one (no network)
	$(PY) -m delay_radar.site_verify site/demo

run:  ## Run any tool by its short name (CMD=digest ARGS=...); `make run` alone lists them
	$(PY) -m delay_radar $(CMD) $(ARGS)

status:  ## How is the live page doing? Reads the published quality.json (ARGS=folder-or-url)
	$(PY) -m delay_radar.status $(ARGS)

digest:  ## The board as plain text: outlook, a line per hub, highest and calmest (ARGS=folder-or-url)
	$(PY) -m delay_radar.digest $(ARGS)

streaks:  ## How long each hub has been in its current band (ARGS="path/to/log.csv --hub ATL")
	$(PY) -m delay_radar.streaks $(ARGS)

movers:  ## The biggest three-hour rises and falls on the board (ARGS="folder-or-url --n 5")
	$(PY) -m delay_radar.movers $(ARGS)

slo:  ## Did the page get a fresh reading in 95% of the last week's half-hour slots, with no gap over 3 hours? (ARGS=path/to/log.csv)
	$(PY) -m delay_radar.slo $(ARGS)

runs:  ## Compare past training runs (ARGS=changes shows what changed; ARGS="mlflow [uri]" copies them to MLflow)
	$(PY) -m delay_radar.tracking $(ARGS)

openapi:  ## Rewrite docs/openapi.json from the API code (a test fails when it is out of date)
	$(PY) -m delay_radar.api

data-docs:  ## Rewrite docs/data-files.md from the contracts (a test fails when it is out of date)
	$(PY) -m delay_radar.contracts

docs: openapi cli-docs data-docs  ## Rewrite every generated doc that needs no network: the OpenAPI file, the CLI list and the data files

cli-docs:  ## Rewrite docs/cli.md from the table of tools (a test fails when it is out of date)
	$(PY) -m delay_radar.cli_reference

api:  ## Run the read-only HTTP API on http://localhost:8000 (docs at /docs; needs requirements-api.txt)
	$(PY) -m uvicorn delay_radar.api:app --port 8000 --reload

warehouse:  ## Load the log into DuckDB and run every dbt model and test (needs requirements-warehouse.txt; ARGS=path/to/log.csv)
	$(PY) -m delay_radar.warehouse build $(ARGS)

warehouse-freshness:  ## Is the newest reading in the warehouse recent? (warns after 3 hours, errors after 12)
	DBT_SEND_ANONYMOUS_USAGE_STATS=False DELAY_RADAR_WAREHOUSE=warehouse/target/delay_radar.duckdb dbt source freshness --project-dir warehouse --profiles-dir warehouse

warehouse-tables:  ## Rewrite docs/warehouse.md (every table and column) from a real build
	$(PY) -m delay_radar.warehouse_docs

warehouse-docs: warehouse  ## Build the dbt docs site (model descriptions, tests, lineage graph) into warehouse/target/docs
	DBT_SEND_ANONYMOUS_USAGE_STATS=False DELAY_RADAR_WAREHOUSE=warehouse/target/delay_radar.duckdb dbt docs generate --project-dir warehouse --profiles-dir warehouse --target-path target/docs

serve: site  ## Build the page and serve it at http://localhost:8000
	$(PY) -m http.server 8000 --directory site/public

freshness:  ## Check that the published page was rebuilt recently
	$(PY) -m delay_radar.freshness

clean:  ## Remove build output and caches
	rm -rf site/public .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
