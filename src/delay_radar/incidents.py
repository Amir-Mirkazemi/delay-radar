"""A history of when the data was unhealthy: when each incident opened, what was wrong and when it closed.

quality.json says whether things are fine right now. This remembers the past, so "was it down last night,
and for how long" has an answer. It is one CSV row per incident, kept on the live-data branch.

    python -m delay_radar.incidents [file]     # the recent incidents, newest first
"""
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from delay_radar.config import log_path

COLS = ["opened_utc", "closed_utc", "problems"]
STAMP = "%Y-%m-%dT%H:%M:%SZ"
SEP = "; "


def incidents_path() -> Path:
    import os
    return Path(os.environ.get("DELAY_RADAR_INCIDENTS", log_path().with_name("incidents.csv")))


def read(path: Path) -> list[dict]:
    """Every readable incident, oldest first. A missing file is no incidents; a damaged row is skipped."""
    if not path.exists():
        return []
    out = []
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            try:
                datetime.strptime(row["opened_utc"], STAMP)
                if row["closed_utc"]:
                    datetime.strptime(row["closed_utc"], STAMP)
                out.append({"opened_utc": row["opened_utc"], "closed_utc": row["closed_utc"] or None,
                            "problems": [p for p in (row["problems"] or "").split(SEP) if p]})
            except (KeyError, TypeError, ValueError):
                continue
    return out


def _write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for r in rows:
            w.writerow([r["opened_utc"], r["closed_utc"] or "", SEP.join(r["problems"])])
    tmp.replace(path)


def update(path: Path, ok: bool, problems: list[str], now: datetime | None = None) -> str | None:
    """Open an incident when the data turns unhealthy, keep its problem list current while it lasts and close
    it when the data is healthy again. Returns 'opened', 'closed' or None (nothing changed)."""
    stamp = (now or datetime.now(timezone.utc)).strftime(STAMP)
    rows = read(path)
    open_row = next((r for r in reversed(rows) if r["closed_utc"] is None), None)
    if not ok and open_row is None:
        rows.append({"opened_utc": stamp, "closed_utc": None, "problems": list(problems)})
        _write(path, rows)
        return "opened"
    if not ok and open_row is not None and open_row["problems"] != problems:
        merged = open_row["problems"] + [p for p in problems if p not in open_row["problems"]]
        if merged != open_row["problems"]:
            open_row["problems"] = merged           # an incident keeps every problem seen while it lasted
            _write(path, rows)
        return None
    if ok and open_row is not None:
        open_row["closed_utc"] = stamp
        _write(path, rows)
        return "closed"
    return None


def minutes(row: dict) -> float | None:
    if not row["closed_utc"]:
        return None
    a = datetime.strptime(row["opened_utc"], STAMP)
    b = datetime.strptime(row["closed_utc"], STAMP)
    return round((b - a).total_seconds() / 60, 1)


def recent(path: Path, n: int = 10) -> list[dict]:
    """The last n incidents, newest first, with how long each lasted (None while still open)."""
    rows = read(path)[-n:][::-1]
    return [{**r, "minutes": minutes(r)} for r in rows]


def format_recent(items: list[dict]) -> str:
    if not items:
        return "No incidents recorded."
    lines = []
    for r in items:
        span = f"closed {r['closed_utc']} after {r['minutes']:g} min" if r["closed_utc"] else "still open"
        lines.append(f"{r['opened_utc']}  {span}: {SEP.join(r['problems']) or 'no detail'}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_recent(recent(Path(sys.argv[1]) if len(sys.argv) > 1 else incidents_path())))
