"""The order of steps in the scheduled workflow matters: the built site must be checked after it is built
and before it is uploaded, or a bad build would still be published."""
from pathlib import Path

import pytest
import yaml

LIVE = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "live.yml"
if not LIVE.exists():
    pytest.skip("workflows are not in this layout", allow_module_level=True)


def steps():
    job = next(iter(yaml.safe_load(LIVE.read_text())["jobs"].values()))
    return [(s.get("name") or s.get("uses") or "", s.get("run", "")) for s in job["steps"]]


def index_of(text):
    return next(i for i, (n, r) in enumerate(steps()) if text in n or text in r)


def test_the_site_is_checked_after_it_is_built_and_before_it_is_uploaded():
    assert index_of("delay_radar.site_build") < index_of("delay_radar.site_verify") < index_of("upload-pages-artifact")


def test_the_check_looks_at_the_folder_that_is_uploaded():
    run = next(r for n, r in steps() if "site_verify" in r)
    assert "site/public" in run
    upload = yaml.safe_load(LIVE.read_text())["jobs"]
    assert any(s.get("with", {}).get("path") == "site/public" for j in upload.values() for s in j["steps"])


def test_the_history_is_saved_only_after_the_build_and_check_passed():
    assert index_of("site_verify") < index_of("live-data branch")


def raw_steps():
    job = next(iter(yaml.safe_load(LIVE.read_text())["jobs"].values()))
    return job["steps"]


def test_alert_steps_can_never_stop_a_publish_and_take_the_webhook_from_a_secret():
    alerts = [s for s in raw_steps() if "delay_radar.alert" in s.get("run", "")]
    assert len(alerts) == 2
    for step in alerts:
        assert step["continue-on-error"] is True
        assert step["env"]["DELAY_RADAR_ALERT_WEBHOOK"] == "${{ secrets.DELAY_RADAR_ALERT_WEBHOOK }}"
    assert "hooks.slack.com" not in LIVE.read_text()


def test_the_unhealthy_alert_runs_before_history_is_saved_and_the_failure_alert_comes_last():
    assert index_of("alert site/public/quality.json") < index_of("live-data branch")
    last = raw_steps()[-1]
    assert last["if"] == "failure()" and "--failed" in last["run"]


def test_the_build_step_is_retried_before_the_run_is_given_up():
    build = dict(steps())["Score now and build the page"]
    assert "for attempt in 1 2 3" in build and "delay_radar.site_build && exit 0" in build
    assert "exit 1" in build            # still fails when all three tries fail, so the alert fires


def test_the_source_log_travels_with_the_prediction_log():
    load = dict(steps())["Load prediction history"]
    save = dict(steps())["Save prediction history to the live-data branch"]
    assert "sources.csv" in load and "sources.csv" in save and "delay_radar.sources trim" in save
    assert "|| true" in load            # the very first run has no source log yet


def test_the_incident_history_travels_with_the_prediction_log_too():
    load = dict(steps())["Load prediction history"]
    save = dict(steps())["Save prediction history to the live-data branch"]
    assert "incidents.csv" in load and "incidents.csv" in save


def test_the_failure_alert_gets_the_source_log_so_it_can_name_the_feed_that_failed():
    text = LIVE.read_text()
    assert "delay_radar.alert --failed" in text and "history/sources.csv" in text.split("delay_radar.alert --failed")[1]


def test_the_job_timeout_leaves_room_for_every_retry_in_the_worst_case():
    """Five tries of a 30-second request plus the waits between them, repeated for three attempts with a
    minute and two minutes of rest, must fit inside the job's own timeout together with the setup steps."""
    from delay_radar.ingest import metar
    one_attempt = metar.TRIES * 30 + sum(metar.WAIT * 2 ** i for i in range(metar.TRIES - 1))
    worst = 3 * one_attempt + 60 + 120
    job = next(iter(yaml.safe_load(LIVE.read_text())["jobs"].values()))
    assert worst + 3 * 60 <= job["timeout-minutes"] * 60          # three more minutes for checkout, pip and deploy
    assert job["timeout-minutes"] < 30                            # and still ends before the next 30-minute run
