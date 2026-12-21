import json

import pytest
import requests

from delay_radar import alert

BAD = {"ok": False, "problems": ["2 gaps between runs", "silent hubs: LAS"]}
GOOD = {"ok": True, "problems": []}


@pytest.mark.parametrize("now_ok, before, kind", [
    (False, True, "problem"), (False, None, "problem"), (False, False, None),
    (True, False, "recovered"), (True, True, None), (True, None, None),
])
def test_an_alert_fires_only_when_the_state_changes(now_ok, before, kind):
    assert alert.decide(now_ok, before) == kind


def test_messages_name_each_problem_and_link_the_file():
    msg = alert.text("problem", BAD)
    assert "2 problem(s)" in msg and "- silent hubs: LAS" in msg and msg.endswith("quality.json")
    assert "healthy again" in alert.text("recovered")
    assert alert.text("failed", run_url="https://github.com/x/actions/runs/1").endswith("/runs/1")
    assert alert.annotations(BAD) == ["::warning title=Data quality::2 gaps between runs",
                                      "::warning title=Data quality::silent hubs: LAS"]


class Reply:
    def __init__(self, body=None, status=200):
        self.body, self.status = body, status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(str(self.status))

    def json(self):
        return self.body


def test_previous_state_is_read_from_the_published_file_and_unknown_when_it_cannot_be(monkeypatch):
    monkeypatch.setattr(alert.requests, "get", lambda url, timeout: Reply({"ok": True}))
    assert alert.previous_ok() is True
    monkeypatch.setattr(alert.requests, "get", lambda url, timeout: Reply({"ok": False}))
    assert alert.previous_ok() is False
    monkeypatch.setattr(alert.requests, "get", lambda url, timeout: Reply(status=404))
    assert alert.previous_ok() is None
    monkeypatch.setattr(alert.requests, "get", lambda url, timeout: Reply({"unexpected": 1}))
    assert alert.previous_ok() is None

    def boom(url, timeout):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(alert.requests, "get", boom)
    assert alert.previous_ok() is None


def test_a_failed_webhook_is_reported_but_never_raises(monkeypatch, capsys):
    def boom(url, json, timeout):
        raise requests.Timeout()
    monkeypatch.setattr(alert.requests, "post", boom)
    assert alert.post("https://hooks.example/x", "hi") is False
    assert "Alert not sent" in capsys.readouterr().out


def run_main(monkeypatch, tmp_path, doc, before, hook="https://hooks.example/x"):
    sent = []
    monkeypatch.setattr(alert, "previous_ok", lambda: before)
    monkeypatch.setattr(alert.requests, "post", lambda url, json, timeout: sent.append((url, json["text"])) or Reply())
    path = tmp_path / "quality.json"
    path.write_text(json.dumps(doc))
    code = alert.main([str(path)], {"DELAY_RADAR_ALERT_WEBHOOK": hook} if hook else {})
    return code, sent


def test_main_posts_once_on_a_new_problem_and_not_again_while_it_lasts(monkeypatch, tmp_path, capsys):
    code, sent = run_main(monkeypatch, tmp_path, BAD, before=True)
    assert code == 0 and len(sent) == 1 and "silent hubs" in sent[0][1]
    assert "::warning title=Data quality::" in capsys.readouterr().out
    _, again = run_main(monkeypatch, tmp_path, BAD, before=False)
    assert again == []


def test_main_posts_when_things_recover_and_stays_quiet_when_all_is_well(monkeypatch, tmp_path):
    assert "healthy again" in run_main(monkeypatch, tmp_path, GOOD, before=False)[1][0][1]
    assert run_main(monkeypatch, tmp_path, GOOD, before=True)[1] == []


def test_main_without_a_webhook_only_annotates(monkeypatch, tmp_path, capsys):
    code, sent = run_main(monkeypatch, tmp_path, BAD, before=True, hook=None)
    assert code == 0 and sent == [] and "alert: problem" in capsys.readouterr().out


def test_failed_runs_are_announced_and_missing_arguments_print_the_help(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(alert.requests, "post", lambda url, json, timeout: sent.append(json["text"]) or Reply())
    assert alert.main(["--failed", "https://github.com/x/runs/9"], {"DELAY_RADAR_ALERT_WEBHOOK": "https://h/x"}) == 0
    assert sent and sent[0].endswith("/runs/9")
    assert alert.main([], {}) == 2 and "once per incident" in capsys.readouterr().out


def test_a_failed_run_alert_names_the_last_feed_error_and_says_when_it_looks_like_an_outage(tmp_path):
    from delay_radar import sources
    p = tmp_path / "sources.csv"
    sources.record(p, "weather", False, 31, "HTTPError: 504 Server Error: Gateway Time-out")
    sources.record(p, "faa", True, 0.4)
    msg = alert.text("failed", run_url="http://run", feed_error=alert.last_feed_error(p))
    assert msg.splitlines()[0] == "Delay Radar: the live run failed. http://run"
    assert "Last feed error, weather: HTTPError: 504" in msg and "outage at the source" in msg


def test_a_code_error_is_not_called_an_outage_and_no_feed_error_adds_nothing(tmp_path):
    from delay_radar import sources
    p = tmp_path / "sources.csv"
    assert alert.last_feed_error(None) is None and alert.last_feed_error(p) is None
    sources.record(p, "faa", False, 1, "KeyError: 'airport'")
    assert "outage" not in alert.last_feed_error(p)
    assert alert.text("failed", run_url="u") == "Delay Radar: the live run failed. u"


def test_the_failed_command_reads_the_source_log(tmp_path, capsys):
    from delay_radar import sources
    p = tmp_path / "sources.csv"
    sources.record(p, "weather", False, 5, "ConnectionError: reset")
    assert alert.main(["--failed", "http://run", str(p)], env={}) == 0
    assert "Last feed error, weather: ConnectionError" in capsys.readouterr().out


class FakeTask:
    dag_id, task_id, log_url = "delay_radar_daily", "warehouse", "http://airflow/log?id=7"


def test_an_airflow_failure_names_the_dag_the_task_the_error_and_the_log():
    msg = alert.task_failure_text({"task_instance": FakeTask(), "exception": RuntimeError("dbt build failed:\n  3 errors")})
    assert msg == ("Delay Radar: Airflow task delay_radar_daily.warehouse failed after its retries. "
                   "dbt build failed: 3 errors http://airflow/log?id=7")
    assert "no error text" in alert.task_failure_text({"task_instance": FakeTask()})


def test_the_airflow_callback_posts_when_a_webhook_is_set_and_never_raises(monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(alert, "post", lambda hook, message: sent.append((hook, message)) or True)
    assert alert.airflow_failure({"task_instance": FakeTask()}, env={"DELAY_RADAR_ALERT_WEBHOOK": "http://hook"}) is True
    assert sent[0][0] == "http://hook" and "delay_radar_daily.warehouse" in sent[0][1]
    assert alert.airflow_failure({"task_instance": FakeTask()}, env={}) is False and len(sent) == 1
    monkeypatch.setattr(alert, "task_failure_text", lambda c: 1 / 0)
    assert alert.airflow_failure({}, env={"DELAY_RADAR_ALERT_WEBHOOK": "http://hook"}) is False
    assert "Alert callback failed: ZeroDivisionError" in capsys.readouterr().out
