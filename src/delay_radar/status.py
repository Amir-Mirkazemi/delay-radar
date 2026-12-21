"""One screen that says how the live page is doing, read from the published files.

    python -m delay_radar.status [site url or folder]

It reads `quality.json` and `status.json` (so it needs no log, no model and no tools beyond Python) and prints:
whether the data is healthy, how old the page is, the freshness objective, each feed's uptime and any open
incident. The exit code is 1 when the data is unhealthy or the page is stale, so a script or a cron job can use it.
"""
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from delay_radar import freshness

SITE = "https://amir-mirkazemi.github.io/delay-radar"


def fetch(site: str, name: str) -> dict:
    if "://" in site:
        with urllib.request.urlopen(f"{site.rstrip('/')}/{name}", timeout=30) as resp:
            return json.load(resp)
    return json.loads((Path(site) / name).read_text())


def report(quality: dict, status: dict | None, now: datetime | None = None) -> tuple[str, bool]:
    """(text, ok). ok is False when the data is unhealthy or the page is older than the freshness limit."""
    now = now or datetime.now(timezone.utc)
    stamp = (status or quality)["generated_at_utc"]
    age = freshness.age_minutes(stamp, now)
    stale = age > freshness.MAX_MINUTES
    lines = [f"Page built {stamp} UTC, {age:.0f} minutes ago" + (" (STALE)" if stale else ""),
             "Data: " + ("healthy" if quality["ok"] else "needs a look")]
    lines += [f"  - {p}" for p in quality.get("problems", [])]
    objective = quality.get("slo")
    if objective and objective.get("coverage_pct") is not None:
        lines.append(f"Freshness objective (7 days): {objective['coverage_pct']}% of slots, longest gap "
                     f"{objective['longest_gap_hours']} h, " + ("met" if objective["met"] else "NOT met"))
    for f in quality.get("sources", []):
        last = f", last failure {f['last_failure_utc'][:16]} UTC" if f["last_failure_utc"] else ""
        lines.append(f"Feed {f['source']}: {f['uptime_pct']}% of {f['checks']} calls worked{last}")
    open_now = [i for i in quality.get("incidents", []) if i["closed_utc"] is None]
    if open_now:
        lines.append(f"Incident open since {open_now[0]['opened_utc'][:16]} UTC: " + "; ".join(open_now[0]["problems"]))
    elif quality.get("incidents"):
        last = quality["incidents"][0]
        lines.append(f"Last incident: {last['opened_utc'][:16]} UTC, {last['minutes']:g} minutes")
    return "\n".join(lines), bool(quality["ok"]) and not stale


def main(argv: list[str], now: datetime | None = None, get=fetch) -> int:
    site = argv[0] if argv else SITE
    try:
        quality = get(site, "quality.json")
        try:
            status = get(site, "status.json")
        except (OSError, ValueError):
            status = None
    except (OSError, ValueError, KeyError) as e:
        print(f"Cannot read {site}/quality.json: {e}")
        return 1
    text, ok = report(quality, status, now)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
