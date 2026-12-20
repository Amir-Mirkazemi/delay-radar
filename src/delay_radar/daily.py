"""The daily data pipeline, as plain functions the Airflow DAG (dags/delay_radar_daily.py) calls.

    fetch_log -> validate -> build_warehouse -> export_day -> report

Each step takes and returns simple values (paths and dicts), does one thing, and is safe to run again
for the same day, so Airflow can retry it or backfill old days without double-counting. Keeping the logic
here and only the wiring in the DAG means everything can be tested without Airflow."""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

from delay_radar import health, log_check, log_export, warehouse
from delay_radar.config import ROOT, hubs, load_config

LOG_URL = os.environ.get("DELAY_RADAR_LOG_URL",
                         "https://raw.githubusercontent.com/Amir-Mirkazemi/delay-radar/live-data/log.csv")
WORK = Path(os.environ.get("DELAY_RADAR_WORK", ROOT / "data" / "daily"))
HEADER = "logged_at_utc,hub,airline,direction"


class DailyError(RuntimeError):
    """A step found something that should stop the run (and leave yesterday's outputs as they were)."""


def fetch_log(url: str = LOG_URL, work: Path = WORK) -> str:
    """Download the prediction log to work/log.csv (through a temporary file) and return its path.

    `url` may also be a local path, which is how tests and local runs avoid the network."""
    work.mkdir(parents=True, exist_ok=True)
    target, tmp = work / "log.csv", work / "log.csv.tmp"
    if "://" in url:
        reply = requests.get(url, timeout=60)
        reply.raise_for_status()
        tmp.write_bytes(reply.content)
    else:
        tmp.write_bytes(Path(url).read_bytes())
    if not tmp.read_text().startswith(HEADER):
        tmp.unlink()
        raise DailyError(f"{url} does not look like the prediction log (its first line is not {HEADER}...).")
    tmp.replace(target)
    return str(target)


def validate(path: str, max_bad_share: float = 0.01) -> dict:
    """Check the downloaded log. Stops the run when it has no usable rows or more than `max_bad_share`
    of its rows are damaged; smaller problems (a gap, a repeated row) are reported, not fatal."""
    facts = log_check.inspect(Path(path), hubs=hubs(load_config()))
    if not facts["valid_rows"]:
        raise DailyError("The log has no usable rows.")
    bad_share = facts["bad_rows"] / max(facts["rows"], 1)
    if bad_share > max_bad_share:
        raise DailyError(f"{facts['bad_rows']} of {facts['rows']} log rows are damaged ({bad_share:.1%}); "
                         f"the limit is {max_bad_share:.0%}. Run `make log-compact` and look at what was dropped.")
    return {"rows": facts["rows"], "usable_rows": facts["valid_rows"], "bad_rows": facts["bad_rows"],
            "duplicate_rows": facts["duplicate_rows"], "gaps": len(facts["gaps"]), "runs": facts["runs"]}


def build_warehouse(path: str, db: Path = warehouse.DB) -> dict:
    """Reload the raw tables and run every dbt model and test. A failing test raises and stops the run."""
    counts = warehouse.load(Path(path), db)
    done = warehouse.dbt("build", db=db)
    if done.returncode:
        raise DailyError("dbt build failed:\n" + done.stdout[-2500:])
    return counts


def export_day(path: str, day: str, out_dir: Path | None = None) -> dict:
    """Write the given UTC day's readings as one Parquet partition. Re-running replaces it."""
    date.fromisoformat(day)                      # a typo in a backfill date should fail loudly
    return log_export.export_day(Path(path), day, out_dir or WORK / "exports")


def report(path: str, day: str, work: Path = WORK, db: Path = warehouse.DB) -> dict:
    """Write work/report-<day>.json: the data-health document plus what this day's run did."""
    doc = health.document(f"{day}T23:59:59Z", Path(path), hubs(load_config()))
    daily = warehouse.query(f"select * from analytics.mart_daily_hub where date_utc = '{day}' order by hub", db)
    doc["day"] = day
    doc["warehouse_daily"] = json.loads(daily.to_json(orient="records", date_format="iso"))
    work.mkdir(parents=True, exist_ok=True)
    out = work / f"report-{day}.json"
    out.write_text(json.dumps(doc, indent=1, default=str) + "\n")
    return {"path": str(out), "ok": doc["ok"], "problems": doc["problems"]}


def run(day: str | None = None, url: str = LOG_URL, work: Path = WORK) -> dict:
    """The whole pipeline once, for one UTC day (default: yesterday), without Airflow. This is what the
    container job runs. Stops at the first failing step; every step is safe to run again."""
    day = day or (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    path = fetch_log(url, work)
    checks = validate(path)
    counts = build_warehouse(path, work / "warehouse.duckdb")
    exported = export_day(path, day, work / "exports")
    summary = report(path, day, work, work / "warehouse.duckdb")
    return {"day": day, "checks": checks, "loaded": counts, "exported": exported, "report": summary}


def main(argv: list[str]) -> int:
    result = run(argv[0] if argv else None)
    print(json.dumps(result, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
