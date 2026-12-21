import pytest
import requests

from delay_radar.ingest import http


class Resp:
    def __init__(self, status=200, text="ok"):
        self.status_code, self.text = status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def script(*steps):
    """A fake requests.get that plays back responses or raises exceptions, and counts calls."""
    calls = []

    def get(url, params=None, timeout=None):
        calls.append((url, params, timeout))
        step = steps[min(len(calls), len(steps)) - 1]
        if isinstance(step, Exception):
            raise step
        return step
    return get, calls


def run(*steps, **kw):
    get, calls = script(*steps)
    sleeps = []
    return get, calls, sleeps, kw


def test_a_good_first_answer_makes_one_call_and_never_sleeps():
    get, calls, sleeps, _ = run(Resp(text="hello"))
    assert http.get_text("u", {"a": 1}, get=get, sleep=sleeps.append) == "hello"
    assert len(calls) == 1 and sleeps == [] and calls[0] == ("u", {"a": 1}, 30)


def test_retries_a_dropped_connection_then_succeeds_with_growing_waits():
    get, calls, sleeps, _ = run(requests.ConnectionError("x"), requests.Timeout("y"), Resp(text="fine"))
    assert http.get_text("u", get=get, sleep=sleeps.append, wait=2) == "fine"
    assert len(calls) == 3 and sleeps == [2, 4]


def test_retries_a_server_error_but_not_a_client_error():
    get, calls, sleeps, _ = run(Resp(503), Resp(text="back"))
    assert http.get_text("u", get=get, sleep=sleeps.append) == "back" and len(calls) == 2
    get, calls, sleeps, _ = run(Resp(404))
    with pytest.raises(requests.HTTPError):
        http.get_text("u", get=get, sleep=sleeps.append)
    assert len(calls) == 1 and sleeps == []


def test_raises_the_last_error_when_every_try_fails():
    get, calls, sleeps, _ = run(requests.ConnectionError("down"))
    with pytest.raises(requests.ConnectionError):
        http.get_text("u", get=get, sleep=sleeps.append, tries=3)
    assert len(calls) == 3 and len(sleeps) == 2          # no pointless wait after the last try


def test_a_persistent_server_error_ends_as_an_http_error():
    get, calls, sleeps, _ = run(Resp(502))
    with pytest.raises(requests.HTTPError):
        http.get_text("u", get=get, sleep=sleeps.append, tries=2)
    assert len(calls) == 2 and len(sleeps) == 1


def test_tries_below_one_is_rejected():
    with pytest.raises(ValueError):
        http.get_text("u", tries=0)


def test_metar_and_faa_fetches_go_through_the_retrying_helper(monkeypatch, tmp_path):
    from delay_radar.ingest import faa, metar
    seen = []
    monkeypatch.setattr(metar, "get_text", lambda url, params=None, **kw: seen.append((url, params)) or "[]")
    monkeypatch.setattr(faa, "get_text", lambda url, **kw: seen.append((url, None)) or "<x/>")
    monkeypatch.setattr(metar, "save_raw", lambda *a: None)
    monkeypatch.setattr(faa, "save_raw", lambda *a: None)
    assert metar.fetch(["KATL", "KSEA"]) == "[]" and faa.fetch() == "<x/>"
    assert seen[0] == (metar.URL, {"ids": "KATL,KSEA", "format": "json"}) and seen[1][0] == faa.URL


def test_the_weather_feed_waits_out_a_short_outage(monkeypatch):
    """A run on 2026-12-20 died on a single 504 episode; the feed now tries five times with growing waits."""
    from delay_radar.ingest import metar
    seen = {}

    def fake(url, params=None, timeout=30, tries=3, wait=2.0, **kw):
        seen.update(tries=tries, wait=wait)
        return "[]"
    monkeypatch.setattr(metar, "get_text", fake)
    monkeypatch.setattr(metar, "save_raw", lambda *a: None)
    metar.fetch(["KATL"])
    assert seen == {"tries": 5, "wait": 5.0}


def test_five_tries_with_five_second_wait_give_a_75_second_window():
    get, calls, sleeps, _ = run(*[Resp(504)] * 5)
    with pytest.raises(requests.HTTPError):
        http.get_text("u", get=get, sleep=sleeps.append, tries=5, wait=5.0)
    assert len(calls) == 5 and sleeps == [5.0, 10.0, 20.0, 40.0] and sum(sleeps) == 75
