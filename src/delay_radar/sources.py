"""A small log of every call to an outside data source, and a summary of how reliable each one has been.

The live job depends on two feeds (NOAA weather and FAA airport status). When one is down the run fails,
and afterwards nobody can say how often that happens. Each call is written here as one CSV row:
when, which source, whether it worked, how long it took and, if it failed, a short reason.

    python -m delay_radar.sources [file]        # a one-line summary per source for the last 7 days
    python -m delay_radar.sources trim [file]   # drop rows older than 30 days
"""
import csv
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from delay_radar.config import log_path

COLS = ["logged_at_utc", "source", "ok", "seconds", "error"]
KEEP_DAYS = 30
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def sources_path() -> Path:
    """Next to the prediction log, so the workflow keeps both between runs."""
    import os
    return Path(os.environ.get("DELAY_RADAR_SOURCES", log_path().with_name("sources.csv")))


def record(path: Path, source: str, ok: bool, seconds: float, error: str = "",
           now: datetime | None = None) -> None:
    """Append one row. The error is cut to one short line so the file stays readable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists() or path.stat().st_size == 0
    stamp = (now or datetime.now(timezone.utc)).strftime(STAMP)
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if fresh:
            w.writerow(COLS)
        w.writerow([stamp, source, int(ok), f"{seconds:.2f}", " ".join(error.split())[:120]])


def timed(path: Path, source: str, fn, *args, **kwargs):
    """Call fn, record how it went, and pass its result or its error straight through."""
    start = time.monotonic()
    try:
        result = fn(*args, **kwargs)
    except Exception as exc:
        try:
            record(path, source, False, time.monotonic() - start, f"{type(exc).__name__}: {exc}")
        except OSError:
            pass                                   # keeping a log must never hide the real error
        raise
    try:
        record(path, source, True, time.monotonic() - start)
    except OSError:
        pass
    return result


def read(path: Path) -> list[dict]:
    """Every readable row. A missing file is no rows; a damaged row is skipped, not fatal."""
    if not path.exists():
        return []
    out = []
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            try:
                datetime.strptime(row["logged_at_utc"], STAMP)
                seconds = float(row["seconds"])
                if row["ok"] not in ("0", "1") or seconds < 0 or not row["source"].strip():
                    continue                       # the warehouse drops the same rows (stg_source_checks)
                out.append({"logged_at_utc": row["logged_at_utc"], "source": row["source"].strip().lower(),
                            "ok": row["ok"] == "1", "seconds": seconds, "error": row.get("error") or ""})
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
    return out


def summary(rows: list[dict], now: datetime | None = None, days: int = 7) -> list[dict]:
    """Per source, over the last `days`: checks, successes, uptime in percent, slowest call and the last failure."""
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(days=days)).strftime(STAMP)
    by: dict[str, list[dict]] = {}
    for r in rows:
        if r["logged_at_utc"] >= cutoff:
            by.setdefault(r["source"], []).append(r)
    out = []
    for name in sorted(by):
        rs = by[name]
        good = sum(r["ok"] for r in rs)
        bad = [r for r in rs if not r["ok"]]
        out.append({"source": name, "checks": len(rs), "ok": good, "uptime_pct": round(100 * good / len(rs), 1),
                    "slowest_seconds": round(max(r["seconds"] for r in rs), 1),
                    "last_failure_utc": max((r["logged_at_utc"] for r in bad), default=None)})
    return out


def trim(path: Path, now: datetime | None = None, keep_days: int = KEEP_DAYS) -> int:
    """Drop rows older than keep_days and return how many were dropped. Rewrites atomically."""
    rows = read(path)
    cutoff = ((now or datetime.now(timezone.utc)) - timedelta(days=keep_days)).strftime(STAMP)
    kept = [r for r in rows if r["logged_at_utc"] >= cutoff]
    if len(kept) == len(rows):
        return 0
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for r in kept:
            w.writerow([r["logged_at_utc"], r["source"], int(r["ok"]), f"{r['seconds']:.2f}", r["error"]])
    tmp.replace(path)
    return len(rows) - len(kept)


def format_summary(items: list[dict]) -> str:
    if not items:
        return "No source checks recorded yet."
    lines = []
    for s in items:
        last = f", last failure {s['last_failure_utc']}" if s["last_failure_utc"] else ""
        lines.append(f"{s['source']:<10} {s['uptime_pct']:>5}% of {s['checks']} checks, slowest {s['slowest_seconds']}s{last}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if argv[:1] == ["trim"]:
        path = Path(argv[1]) if len(argv) > 1 else sources_path()
        print(f"Dropped {trim(path)} row(s) older than {KEEP_DAYS} days from {path}")
        return 0
    print(format_summary(summary(read(Path(argv[0]) if argv else sources_path()))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
