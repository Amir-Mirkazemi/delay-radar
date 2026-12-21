"""Tell a person when the data goes unhealthy or a run fails, once per incident.

Run from the live workflow after the build:

    python -m delay_radar.alert site/public/quality.json     # compare with the published file
    python -m delay_radar.alert --failed <run url> [sources.csv]   # the job itself failed; names the last feed error

Two channels, both optional and never able to break the run that calls them:
  - GitHub Actions annotations (always): warnings show on the run page.
  - A Slack-style webhook, if DELAY_RADAR_ALERT_WEBHOOK is set (a repository secret).
The webhook only fires when the state CHANGES (healthy to unhealthy, or back), judged against the
quality.json that is currently published, so a problem lasting a day sends one message, not 48."""
import os
import re
import sys
from pathlib import Path

import requests

from delay_radar import sources

PUBLISHED = "https://amir-mirkazemi.github.io/delay-radar/quality.json"
PAGE = "https://amir-mirkazemi.github.io/delay-radar/"


def previous_ok(url: str = PUBLISHED, timeout: float = 15) -> bool | None:
    """Was the currently published data healthy? None when that cannot be told (first run, offline)."""
    try:
        reply = requests.get(url, timeout=timeout)
        reply.raise_for_status()
        return bool(reply.json()["ok"])
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return None


def decide(now_ok: bool, before: bool | None) -> str | None:
    """'problem' on a change to unhealthy (or when the past is unknown), 'recovered' on a change back,
    None when nothing changed."""
    if not now_ok:
        return None if before is False else "problem"
    return "recovered" if before is False else None


OUTSIDE = re.compile(r"\b5\d\d\b|Timeout|ConnectionError|timed out", re.I)


def last_feed_error(path: Path | None) -> str | None:
    """The newest failed call to an outside feed, as 'weather: <reason>', or None. When the reason looks like
    the other side being down (a 5xx, a timeout, a dropped connection) it says so."""
    if path is None:
        return None
    failed = [r for r in sources.read(path) if not r["ok"]]
    if not failed:
        return None
    r = failed[-1]
    why = " (looks like an outage at the source, not a code problem)" if OUTSIDE.search(r["error"]) else ""
    return f"{r['source']}: {r['error'] or 'failed'}{why}"


def text(kind: str, doc: dict | None = None, run_url: str | None = None, feed_error: str | None = None) -> str:
    if kind == "failed":
        out = f"Delay Radar: the live run failed. {run_url or ''}".strip()
        return out + (f"\nLast feed error, {feed_error}" if feed_error else "")
    if kind == "recovered":
        return f"Delay Radar: data quality is healthy again. {PAGE}quality.json"
    lines = [f"Delay Radar: data quality needs a look ({len(doc['problems'])} problem(s))."]
    lines += [f"- {p}" for p in doc["problems"]]
    lines.append(f"{PAGE}quality.json")
    return "\n".join(lines)


def annotations(doc: dict) -> list[str]:
    """GitHub Actions workflow commands; each shows as a warning on the run page."""
    return [f"::warning title=Data quality::{p}" for p in doc["problems"]]


def task_failure_text(context: dict) -> str:
    """One line for an Airflow task that has used up its retries: which DAG and task, the error, the log link."""
    ti = context.get("task_instance")
    where = f"{getattr(ti, 'dag_id', '?')}.{getattr(ti, 'task_id', '?')}"
    error = " ".join(str(context.get("exception") or "no error text").split())[:200]
    link = getattr(ti, "log_url", "") or ""
    return f"Delay Radar: Airflow task {where} failed after its retries. {error} {link}".strip()


def airflow_failure(context: dict, env: dict | None = None) -> bool:
    """Airflow's on_failure_callback: print the failure and, when a webhook is set, post it. Never raises, so an
    alerting problem cannot hide the task's own failure."""
    env = os.environ if env is None else env
    try:
        message = task_failure_text(context)
        print(message)
        hook = env.get("DELAY_RADAR_ALERT_WEBHOOK")
        return bool(hook) and post(hook, message)
    except Exception as e:                       # noqa: BLE001 - a callback must not raise
        print(f"Alert callback failed: {type(e).__name__}")
        return False


def post(webhook: str, message: str, timeout: float = 15) -> bool:
    """Send a Slack-style {"text": ...} message. True on success; any failure is reported, never raised."""
    try:
        requests.post(webhook, json={"text": message}, timeout=timeout).raise_for_status()
        return True
    except requests.RequestException as e:
        print(f"::warning title=Alert not sent::{type(e).__name__}")
        return False


def main(argv: list[str], env: dict | None = None) -> int:
    import json
    env = os.environ if env is None else env
    hook = env.get("DELAY_RADAR_ALERT_WEBHOOK")
    if argv[:1] == ["--failed"]:
        feeds = Path(argv[2]) if len(argv) > 2 else None
        message = text("failed", run_url=argv[1] if len(argv) > 1 else None, feed_error=last_feed_error(feeds))
        print(message)
        if hook:
            post(hook, message)
        return 0
    if not argv:
        print(__doc__)
        return 2
    doc = json.loads(open(argv[0]).read())
    for line in annotations(doc):
        print(line)
    kind = decide(doc["ok"], previous_ok())
    if kind and hook:
        post(hook, text(kind, doc))
    print(f"State: {'healthy' if doc['ok'] else 'unhealthy'}; alert: {kind or 'none needed'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
