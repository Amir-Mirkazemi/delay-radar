"""Build the live page: score now, assemble the data, write site/public/index.html.

    PYTHONPATH=src python -m delay_radar.site_build
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from delay_radar import contracts, health, incidents
from delay_radar import history as hist
from delay_radar import live_model, live_score, scenarios, site_data, site_hub, site_render
from delay_radar.config import ROOT, load_config, log_path

OUT = ROOT / "site" / "public"
LIVE_METRICS = ROOT / "models" / "live.json"
PIPELINE_METRICS = ROOT / "models" / "latest.json"


def _read_json(path: Path) -> dict | None:
    return json.loads(path.read_text()) if path.exists() else None


def write_run_summary(data: dict, quality: dict | None = None) -> None:
    """On GitHub Actions, show the board on the run's summary page (the file named by
    GITHUB_STEP_SUMMARY). Does nothing when run anywhere else."""
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a") as f:
            f.write(site_data.summary_markdown(data, quality))


def read_history(now: datetime, path: Path | None = None) -> dict:
    """The last day of logged readings. The charts are a bonus: if the log is unreadable the page
    still builds, just without them."""
    try:
        return hist.series(hist.load(path or log_path()), now)
    except (OSError, ValueError, KeyError, pd.errors.ParserError):
        return {}


def read_quality(generated_at_utc: str, cfg: dict, path: Path | None = None) -> dict:
    """The data-quality file. If the log cannot be read at all, say so in it instead of stopping the build."""
    from delay_radar.config import hubs as config_hubs
    try:
        log = path or log_path()
        return health.document(generated_at_utc, log, config_hubs(cfg),
                                live_model.MODELS / "live.joblib", log.with_name("sources.csv"))
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as e:
        return {"schema_version": 1, "generated_at_utc": generated_at_utc, "ok": False,
                "problems": [f"quality check failed: {type(e).__name__}"],
                "log": {"rows": 0, "usable_rows": 0, "runs": 0, "first_utc": None, "last_utc": None, "gaps": 0},
                "drift": {"verdict": "not enough data", "psi": None, "stuck": []},
                "model": {"checksum_ok": None}, "sources": [], "incidents": [],
                "slo": {"window_days": 7, "expected_slots": 0, "covered_slots": 0, "coverage_pct": None,
                        "longest_gap_hours": 0.0, "met": False}}


def track_incidents(path: Path | None, quality_doc: dict, now: datetime) -> list:
    """Note whether the data is healthy in the incident history and return the recent incidents.
    Without a file (tests, one-off builds) nothing is written. A history that cannot be kept never stops a build."""
    if path is None:
        return []
    try:
        incidents.update(path, quality_doc["ok"], quality_doc["problems"], now)
        return incidents.recent(path)
    except OSError:
        return []


def read_usual(path: Path | None = None) -> list:
    """Each hub's reading against its own usual for this hour. A bonus: any failure gives none."""
    try:
        from delay_radar import usual
        return usual.compare(hist.load(path or log_path()))
    except (OSError, ValueError, KeyError, pd.errors.ParserError):
        return []


def read_week(path: Path | None = None) -> list:
    """Each hub's last seven days from the log. A bonus like the usual chips: any failure gives none."""
    try:
        from delay_radar import weekly
        return weekly.summarize(hist.load(path or log_path()))
    except (OSError, ValueError, KeyError, pd.errors.ParserError):
        return []


def read_streaks(path: Path | None = None) -> list:
    """How long each hub has been in its band, from the log. A bonus like the week: any failure gives none."""
    try:
        from delay_radar import streaks
        log = hist.load(path or log_path())
        return streaks.streaks(log) if len(log) else []
    except (OSError, ValueError, KeyError, pd.errors.ParserError):
        return []


def read_sensitivity(scored: pd.DataFrame) -> list:
    """The how-the-model-reacts curves. A bonus like the what-if table: any failure gives none."""
    try:
        from delay_radar import live_model, sensitivity
        return sensitivity.curves(live_model.load_bundle(), scored)
    except Exception:  # noqa: BLE001 - a bonus section must never stop the build
        return []


def read_what_if(scored: pd.DataFrame) -> list:
    """The made-up-weather table. A bonus like the charts: if the saved model cannot be loaded or
    scored here, the page still builds, just without it."""
    try:
        return scenarios.for_scored(live_model.load_bundle(), scored)
    except Exception:       # noqa: BLE001 - any failure here must never stop the page being published
        return []


def write_atomic(path: Path, text: str) -> None:
    """Write `text` so a reader never sees half a file: write beside it, then rename over it."""
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def commit_id(env=os.environ) -> str | None:
    """The short id of the code that is building, from GitHub Actions' GITHUB_SHA; None when run locally."""
    sha = (env.get("GITHUB_SHA") or "").strip()
    return sha[:7] if sha and all(c in "0123456789abcdef" for c in sha.lower()) else None


def build(scored: pd.DataFrame, cfg: dict, live_metrics: dict, pipeline_metrics: dict | None,
          out_dir: Path = OUT, now: datetime | None = None, history: dict | None = None,
          what_if: list | None = None, skipped: dict | None = None,
          commit: str | None = None, sensitivity: list | None = None, usual: list | None = None,
          log: Path | None = None, incident_log: Path | None = None, week: list | None = None,
          streaks: list | None = None) -> Path:
    now = now or datetime.now(timezone.utc)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = site_data.assemble(scored, cfg["airlines"], live_metrics, pipeline_metrics,
                              now.strftime("%Y-%m-%d %H:%M"), history, cfg.get("airports"), what_if, sensitivity, usual, week, streaks)
    history_doc = site_data.history_doc(history, data["generated_at_utc"])
    status = site_data.status(data, skipped, commit)
    quality_doc = read_quality(data["generated_at_utc"], cfg, log)
    quality_doc["incidents"] = track_incidents(incident_log, quality_doc, now)
    hubs = site_data.hub_docs(data, history_doc)
    # Check every JSON file before writing any of them, so a bad build leaves the old site alone.
    contracts.require({"data.json": json.loads(json.dumps(data)),
                       "history.json": json.loads(json.dumps(history_doc)),
                       "status.json": json.loads(json.dumps(status)),
                       "quality.json": json.loads(json.dumps(quality_doc)),
                       **{n: json.loads(json.dumps(d)) for n, d in hubs.items()}})
    # Render everything first, then write: a failure while rendering must not leave a half-new site.
    files = {"data.json": json.dumps(data, indent=2),
             "history.json": json.dumps(history_doc, separators=(",", ":")),
             "data.csv": site_data.board_csv(data),
             "badge.json": json.dumps(site_data.badge(data)),
             "quality-badge.json": json.dumps(health.badge(quality_doc)),
             "status.json": json.dumps(status, indent=1),
             "quality.json": json.dumps(quality_doc, indent=1),
             **{n: json.dumps(d, separators=(",", ":")) for n, d in hubs.items()},
             **{n.replace(".json", ".html"): site_hub.render(data, d, commit) for n, d in hubs.items()},
             **{n.replace(".json", ".csv"): site_data.hub_csv(d) for n, d in hubs.items()},
             "index.html": site_render.render(data, commit, quality_doc),
             "404.html": site_render.render_404(data.get("hubs")),
             "feed.xml": site_render.render_feed(data),
             "feed.json": site_render.render_json_feed(data),
             "manifest.webmanifest": site_render.render_manifest(),
             "icon.svg": site_render.ICON_SVG,
             "security.txt": site_render.render_security(now),
             "robots.txt": site_render.ROBOTS,
             "sitemap.xml": site_render.render_sitemap(now.strftime("%Y-%m-%d"), [n[5:-5] for n in hubs])}
    if hubs:
        (out_dir / "hubs").mkdir(exist_ok=True)
    for name, text in files.items():
        write_atomic(out_dir / name, text)
    page = out_dir / "index.html"
    write_run_summary(data, quality_doc)
    return page


def main() -> Path:
    live_metrics = _read_json(LIVE_METRICS)
    if live_metrics is None:
        raise SystemExit("models/live.json is missing. Run: python -m delay_radar.live_model")
    scored = live_score.run()
    if scored.empty:
        # Fail the run so the previously published page stays up instead of being replaced by a blank one.
        why = "; ".join(f"{h}: {'; '.join(r)}" for h, r in sorted(scored.attrs.get("skipped", {}).items()))
        raise SystemExit("No current weather for any hub; keeping the previous page."
                         + (f" Left out: {why}." if why else ""))
    now = datetime.now(timezone.utc)
    return build(scored, load_config(), live_metrics, _read_json(PIPELINE_METRICS), OUT, now,
                 read_history(now), read_what_if(scored), scored.attrs.get("skipped"), commit_id(), read_sensitivity(scored), read_usual(),
                 incident_log=incidents.incidents_path(), week=read_week(), streaks=read_streaks())


if __name__ == "__main__":
    print(f"Wrote {main()}")
