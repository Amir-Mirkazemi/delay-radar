"""Check that the published page is still being rebuilt.

The live workflow runs every 30 minutes. If it stops (an expired token, a changed feed, Pages turned
off), the page keeps showing old numbers and nobody notices. This reads the published data.json and
exits non-zero when it is older than a limit, so a scheduled check can send a failure email.

    python -m delay_radar.freshness [URL] [--max-minutes 180]
"""
import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone

DEFAULT_URL = "https://amir-mirkazemi.github.io/delay-radar/data.json"
MAX_MINUTES = 180   # six missed 30-minute builds in a row


def age_minutes(generated_at_utc: str, now: datetime | None = None) -> float:
    """Minutes since a build stamp like '2026-12-08 18:05' (UTC)."""
    stamp = datetime.strptime(generated_at_utc, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    return ((now or datetime.now(timezone.utc)) - stamp).total_seconds() / 60


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)


def check(url: str = DEFAULT_URL, max_minutes: float = MAX_MINUTES, fetch=fetch_json,
          now: datetime | None = None) -> str:
    """Return a one-line status, or raise SystemExit with the reason it is stale or unreadable."""
    try:
        stamp = fetch(url)["generated_at_utc"]
        age = age_minutes(stamp, now)
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Cannot read the build time from {url}: {exc}")
    if age > max_minutes:
        raise SystemExit(f"Page is stale: last built {stamp} UTC, {age:.0f} minutes ago "
                         f"(limit {max_minutes:.0f}).")
    return f"Fresh: last built {stamp} UTC, {age:.0f} minutes ago."


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("url", nargs="?", default=DEFAULT_URL)
    ap.add_argument("--max-minutes", type=float, default=MAX_MINUTES)
    args = ap.parse_args(argv)
    print(check(args.url, args.max_minutes))


if __name__ == "__main__":
    main(sys.argv[1:])
