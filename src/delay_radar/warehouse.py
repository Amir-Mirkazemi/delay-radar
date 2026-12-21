"""A small warehouse over the prediction log: load it into DuckDB, then let dbt clean and model it.

The layers are the usual ones:

    raw.*           the log, the airports and the airlines, loaded as they are (all text)
    staging         clean, typed, de-duplicated rows (views)
    intermediate    one worst reading per hub and run (view)
    marts           tables the page, notebooks and BI tools can read: fct_hub_runs,
                    mart_daily_hub, mart_hub_vs_usual

dbt owns the cleaning and the modelling (`warehouse/`), with tests on every layer. DuckDB is a single
local file, so there is nothing to install beyond `pip install -r requirements-warehouse.txt`.

    python -m delay_radar.warehouse load [log.csv]     # raw tables only
    python -m delay_radar.warehouse build [log.csv]    # load, then dbt build (models and tests)
    python -m delay_radar.warehouse query "select * from analytics.mart_daily_hub"
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from delay_radar.config import ROOT, load_config, log_path

PROJECT = ROOT / "warehouse"
DB = PROJECT / "target" / "delay_radar.duckdb"
LOG_TEXT_COLUMNS = ["logged_at_utc", "hub", "airline", "direction", "risk"]
SOURCE_COLUMNS = ["logged_at_utc", "source", "ok", "seconds", "error"]
INCIDENT_COLUMNS = ["opened_utc", "closed_utc", "problems"]
TABLES = ("prediction_log", "airports", "airlines", "source_checks", "incidents")


def read_text_table(path: Path, columns: list[str]) -> pd.DataFrame:
    """A small CSV kept next to the log, every column as text. Missing file or columns give empty text columns."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False) if path.exists() else pd.DataFrame(columns=columns)
    for c in columns:
        if c not in frame.columns:
            frame[c] = ""
    return frame[columns]


def connect(db: Path = DB):
    import duckdb
    db.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db))


def load(log: Path | None = None, db: Path = DB, cfg: dict | None = None) -> dict:
    """Replace the raw tables with the current log and config. Every log column is kept as text.

    Returns the number of rows loaded into each table. A missing log gives an empty table, not an error."""
    cfg = cfg or load_config()
    log = log or log_path()
    if log.exists():
        raw = pd.read_csv(log, dtype=str, keep_default_na=False)
    else:
        raw = pd.DataFrame(columns=LOG_TEXT_COLUMNS)
    for c in LOG_TEXT_COLUMNS:
        if c not in raw.columns:
            raw[c] = ""
    raw = raw[LOG_TEXT_COLUMNS]
    airports = pd.DataFrame([{"hub": h, **{k: v for k, v in a.items() if k in ("city", "lat", "lon")}}
                             for h, a in cfg["airports"].items()])
    airlines = pd.DataFrame([{k: a[k] for k in ("name", "hub", "bts_code")} for a in cfg["airlines"]])
    con = connect(db)
    try:
        con.execute("create schema if not exists raw")
        feeds = read_text_table(log.with_name("sources.csv"), SOURCE_COLUMNS)
        incidents = read_text_table(log.with_name("incidents.csv"), INCIDENT_COLUMNS)
        for name, frame in (("prediction_log", raw), ("airports", airports), ("airlines", airlines),
                            ("source_checks", feeds), ("incidents", incidents)):
            con.register("frame", frame)
            # Cast every column to text, so an empty table still has typed columns (a bare empty frame is NULL-typed).
            text_cols = ", ".join(f'cast("{c}" as varchar) as "{c}"' for c in frame.columns)
            con.execute(f"create or replace table raw.{name} as select {text_cols} from frame")
            con.unregister("frame")
        return {n: con.execute(f"select count(*) from raw.{n}").fetchone()[0]
                for n in TABLES}
    finally:
        con.close()


def dbt_command(*args: str) -> list[str]:
    # DELAY_RADAR_DBT lets dbt live in its own virtualenv (as in docker-compose.yaml), away from the
    # scheduler's packages, which is how dbt is usually run next to Airflow.
    exe = os.environ.get("DELAY_RADAR_DBT") or shutil.which("dbt") or str(Path(sys.executable).with_name("dbt"))
    return [exe, *args, "--project-dir", str(PROJECT), "--profiles-dir", str(PROJECT)]


def dbt(*args: str, db: Path = DB) -> subprocess.CompletedProcess:
    env = {**os.environ, "DELAY_RADAR_WAREHOUSE": str(db), "DBT_SEND_ANONYMOUS_USAGE_STATS": "False"}
    return subprocess.run(dbt_command(*args), env=env, capture_output=True, text=True, cwd=ROOT)


def build(log: Path | None = None, db: Path = DB) -> subprocess.CompletedProcess:
    """Load the raw tables, then run every model and every test. Raises if dbt fails."""
    load(log, db)
    done = dbt("build", db=db)
    if done.returncode:
        raise RuntimeError("dbt build failed:\n" + done.stdout[-3000:] + done.stderr[-1000:])
    return done


def query(sql: str, db: Path = DB) -> pd.DataFrame:
    con = connect(db)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("load", "build", "query"):
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "query":
        print(query(" ".join(rest)).to_string(index=False))
        return 0
    log = Path(rest[0]) if rest else None
    if cmd == "load":
        print(load(log))
        return 0
    done = build(log)
    print(done.stdout[-1500:])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
