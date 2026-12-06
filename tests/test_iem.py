from delay_radar.ingest import iem

CSV = """station,valid,tmpf,vsby,sknt,gust,p01i,skyl1,wxcodes
ATL,2026-08-01 19:00,85,10,8,,0,,
ATL,2026-08-01 19:30,82,2,22,35,0.12,1500,+TSRA
ATL,2026-08-01 20:00,80,10,5,,0,,
"""


def test_hourly_takes_worst_case_and_uses_local_time():
    h = iem.hourly(CSV, "ATL")  # ATL is UTC-4 in August: 19:xx UTC = 15:xx local
    row = h[h.sched_hour == 15].iloc[0]
    assert row.thunder == 1 and row.vis_mi == 2 and row.gust_kt == 35 and row.ceiling_ft == 1500
    assert round(row.precip_in, 2) == 0.12
    assert h[h.sched_hour == 16].iloc[0].thunder == 0


def test_fetch_downloads_in_chunks_and_keeps_one_header(tmp_path, monkeypatch):
    calls = []

    def fake_get(params, attempts=4):
        d = dict(params)
        calls.append((d["sts"], d["ets"]))
        return "station,valid,tmpf,vsby,sknt,gust,p01i,skyl1,wxcodes\nATL,%s,80,10,5,,0,,\n" % d["sts"][:10]

    monkeypatch.setattr(iem, "_get", fake_get)
    monkeypatch.setattr(iem, "raw_path", lambda hub: tmp_path / f"{hub}.csv")
    monkeypatch.setattr(iem.time, "sleep", lambda s: None)
    iem.fetch("ATL", "2024-01-01", "2024-08-01", chunk_days=90)
    assert len(calls) == 3 and calls[0][0].startswith("2024-01-01") and calls[-1][1].startswith("2024-08-01")
    text = (tmp_path / "ATL.csv").read_text()
    assert text.count("station,valid") == 1 and text.count("ATL,2024") == 3


def test_get_retries_then_succeeds(monkeypatch):
    import requests
    n = {"k": 0}

    class R:
        text = "ok"
        def raise_for_status(self): pass

    def flaky(*a, **kw):
        n["k"] += 1
        if n["k"] < 3:
            raise requests.ConnectionError("dropped")
        return R()

    monkeypatch.setattr(iem.requests, "get", flaky)
    monkeypatch.setattr(iem.time, "sleep", lambda s: None)
    assert iem._get([("station", "ATL")]) == "ok" and n["k"] == 3
