import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from delay_radar import live_model as lm
from delay_radar import live_score as ls
from delay_radar.config import load_config
from tests.test_live_model import fake

CFG = load_config()


@pytest.mark.parametrize("raw,expected", [("10+", 10.0), ("3", 3.0), ("1/2", 0.5),
                                          ("1 1/2", 1.5), (None, None), ("garbage", None)])
def test_visibility_parsing(raw, expected):
    assert ls.parse_visibility(raw) == expected


def test_ceiling_takes_lowest_broken_or_overcast_layer():
    raw = "KATL 071753Z 18010KT 10SM FEW040 BKN025 OVC080 12/05 A3012 RMK AO2"
    assert ls.parse_ceiling(raw) == 2500.0
    assert ls.parse_ceiling("KLAS 071753Z 22009KT 10SM CLR 14/M02 A3004") == 30000.0
    assert ls.parse_ceiling("KSEA 071753Z 00000KT 1/4SM FG VV002 05/05 A3001") == 200.0


def test_ceiling_ignores_remarks():
    assert ls.parse_ceiling("KDFW 071753Z 36008KT 10SM CLR 20/10 A3010 RMK BKN010") == 30000.0


def test_thunder_detected_in_weather_but_not_in_station_id_or_remarks():
    assert ls.has_thunder("KIAH 071753Z 20015G25KT 3SM +TSRA BKN020 22/20 A2995 RMK AO2") == 1
    assert ls.has_thunder("KIAH 071753Z 20005KT 10SM CLR 22/20 A2995 RMK AO2 TSNO") == 0
    assert ls.has_thunder("KTSP 071753Z 20005KT 10SM CLR 22/20 A2995") == 0


def test_weather_features_converts_units_and_defaults():
    row = {"temp": 14, "wspd": 9, "wgst": None, "visib": "10+",
           "rawOb": "KLAS 071753Z 22009KT 10SM CLR 14/M02 A3004"}
    f = ls.weather_features(row)
    assert f["temp_f"] == pytest.approx(57.2) and f["gust_kt"] == 0
    assert f["vis_mi"] == 10.0 and f["ceiling_ft"] == 30000.0 and f["thunder"] == 0


def test_faa_programs_ignore_general_aviation_only_closures():
    events = [{"airport": "LAS", "affects_airlines": False},
              {"airport": "ATL", "affects_airlines": True}]
    assert ls.faa_programs(events, ["ATL", "LAS", "SEA"]) == {"ATL": True, "LAS": False, "SEA": False}


def bundle(tmp_path):
    import joblib
    lm.train_and_save(fake(), tmp_path)
    return joblib.load(tmp_path / "live.joblib")


def test_score_uses_each_hubs_local_hour_and_covers_every_airline(tmp_path):
    wx = {a["hub"]: {"temp_f": 60, "vis_mi": 10, "wind_kt": 5, "gust_kt": 0,
                     "ceiling_ft": 30000, "thunder": 0} for a in CFG["airlines"]}
    now = datetime(2026, 12, 7, 18, 30, tzinfo=timezone.utc)   # 10:30 Pacific, 13:30 Eastern
    out = ls.score(bundle(tmp_path), wx, {h: False for h in wx}, CFG, now)
    assert len(out) == 10 and out["risk"].between(0, 1).all()
    assert out.loc[out.hub == "SEA", "local_hour"].iloc[0] == 10
    assert out.loc[out.hub == "ATL", "local_hour"].iloc[0] == 13


def test_thunder_raises_risk(tmp_path):
    b = bundle(tmp_path)
    base = {"temp_f": 60, "vis_mi": 10, "wind_kt": 5, "gust_kt": 0, "ceiling_ft": 30000, "thunder": 0}
    now = datetime(2026, 12, 7, 18, 30, tzinfo=timezone.utc)
    calm = ls.score(b, {"ATL": base}, {"ATL": False}, CFG, now)
    storm = ls.score(b, {"ATL": {**base, "thunder": 1}}, {"ATL": False}, CFG, now)
    assert storm["risk"].mean() > calm["risk"].mean() + 0.2


def test_log_appends_with_a_single_header(tmp_path):
    df = pd.DataFrame([{c: 0 for c in ls.LOG_COLS}])
    p = tmp_path / "sub" / "log.csv"
    ls.append_log(df, p)
    ls.append_log(df.assign(logged_at_utc=1), p)
    lines = p.read_text().strip().splitlines()
    assert len(lines) == 3 and lines[0].startswith("logged_at_utc")


def run_rows(stamp, hubs=("ATL", "SEA")):
    return pd.DataFrame([{**{c: 0 for c in ls.LOG_COLS}, "logged_at_utc": stamp, "hub": h, "airline": "A",
                          "direction": d} for h in hubs for d in ("departure", "arrival")])


def test_running_the_same_step_twice_does_not_double_count(tmp_path):
    p = tmp_path / "log.csv"
    assert ls.append_log(run_rows("2026-12-18T10:00:00Z"), p) == 4
    assert ls.append_log(run_rows("2026-12-18T10:00:00Z"), p) == 0
    assert len(p.read_text().strip().splitlines()) == 5


def test_only_the_rows_not_already_there_are_added(tmp_path):
    p = tmp_path / "log.csv"
    ls.append_log(run_rows("2026-12-18T10:00:00Z", ("ATL",)), p)
    assert ls.append_log(run_rows("2026-12-18T10:00:00Z"), p) == 2      # SEA is new, ATL is a repeat
    assert ls.append_log(run_rows("2026-12-18T10:30:00Z"), p) == 4      # a later run is never a repeat


def test_a_damaged_log_does_not_stop_a_new_row_being_added(tmp_path):
    p = tmp_path / "log.csv"
    p.write_text("")                                   # exists but empty: no header to read
    assert ls.append_log(run_rows("2026-12-18T10:00:00Z", ("ATL",)), p) == 2
    assert p.read_text().startswith("logged_at_utc,")        # and the header was written


def test_snapshot_writes_rows_and_timestamp_as_plain_json(tmp_path):
    import json
    df = pd.DataFrame([{"logged_at_utc": "2026-12-08T18:00:00Z", "hub": "ATL", "airline": "Delta",
                        "direction": "departure", "local_date": "2026-12-08", "local_hour": 13,
                        "risk": 0.21, "faa_program": False}])
    p = ls.snapshot(df, tmp_path / "out" / "latest.json")
    data = json.loads(p.read_text())
    assert data["logged_at_utc"] == "2026-12-08T18:00:00Z"
    assert data["rows"][0]["risk"] == 0.21 and data["rows"][0]["faa_program"] is False


def test_score_with_no_weather_returns_empty_table_instead_of_crashing(tmp_path):
    out = ls.score(bundle(tmp_path), {}, {}, CFG, datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc))
    assert out.empty and list(out.columns) == ls.LOG_COLS


def test_hub_missing_from_the_weather_feed_is_skipped_others_scored(tmp_path):
    wx = {"ATL": {"temp_f": 60, "vis_mi": 10, "wind_kt": 5, "gust_kt": 0, "ceiling_ft": 30000, "thunder": 0}}
    out = ls.score(bundle(tmp_path), wx, {"ATL": False}, CFG, datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc))
    assert set(out["hub"]) == {"ATL"} and len(out) == 2


def test_observation_time_comes_from_epoch_seconds_or_text():
    epoch = int(datetime(2026, 12, 16, 19, 53, tzinfo=timezone.utc).timestamp())
    assert ls.observed_at({"obsTime": epoch}) == "2026-12-16T19:53:00Z"
    assert ls.observed_at({"obsTime": "2026-12-16T11:53:00-08:00"}) == "2026-12-16T19:53:00Z"
    assert ls.observed_at({"obsTime": None}) is None and ls.observed_at({}) is None
    assert ls.observed_at({"obsTime": True}) is None and ls.observed_at({"obsTime": "soon"}) is None


def test_weather_features_carry_the_observation_time_but_the_model_ignores_it():
    row = {"temp": 14, "wspd": 9, "wgst": None, "visib": "10+", "obsTime": 1765914780,
           "rawOb": "KLAS 071753Z 22009KT 10SM CLR 14/M02 A3004"}
    f = ls.weather_features(row)
    assert f["obs_utc"] == "2025-12-16T19:53:00Z"
    assert "obs_utc" not in lm.FEATURES


def _metar_feed(now):
    def row(station, temp, age_min):
        t = int((now - timedelta(minutes=age_min)).timestamp())
        return {"icaoId": station, "obsTime": t, "temp": temp, "wspd": 6, "visib": "10+",
                "rawOb": f"{station} 071753Z 18006KT 10SM CLR 12/05 A3012"}
    return json.dumps([row("KATL", 12, 20), row("KDFW", 999, 20), row("KSEA", 10, 600)])


def test_run_scores_only_hubs_whose_weather_passes_the_checks(monkeypatch, tmp_path, capsys):
    from delay_radar.ingest import faa, metar
    lm.train_and_save(fake(), tmp_path)
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(metar, "fetch", lambda ids: _metar_feed(now))
    monkeypatch.setattr(faa, "fetch", lambda: "<AIRPORT_STATUS_INFORMATION></AIRPORT_STATUS_INFORMATION>")
    out = ls.run(tmp_path / "live.joblib", tmp_path / "log.csv")
    assert set(out["hub"]) == {"ATL"}
    assert set(out.attrs["skipped"]) == {"DFW", "SEA"}
    err = capsys.readouterr().err
    assert "Not scoring DFW" in err and "temp_f" in err and "Not scoring SEA" in err and "hours old" in err
    assert set(pd.read_csv(tmp_path / "log.csv")["hub"]) == {"ATL"}      # nothing bad reaches the log


def test_each_run_records_how_the_two_feeds_answered(monkeypatch, tmp_path):
    from delay_radar import sources
    from delay_radar.ingest import faa, metar
    lm.train_and_save(fake(), tmp_path)
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(metar, "fetch", lambda ids: _metar_feed(now))
    monkeypatch.setattr(faa, "fetch", lambda: "<AIRPORT_STATUS_INFORMATION></AIRPORT_STATUS_INFORMATION>")
    ls.run(tmp_path / "live.joblib", tmp_path / "log.csv")
    rows = sources.read(tmp_path / "sources.csv")
    assert [(r["source"], r["ok"]) for r in rows] == [("weather", True), ("faa", True)]


def test_a_weather_outage_is_recorded_before_the_run_fails(monkeypatch, tmp_path):
    from delay_radar import sources
    from delay_radar.ingest import metar

    def down(ids):
        raise RuntimeError("504 Server Error: Gateway Time-out")
    monkeypatch.setattr(metar, "fetch", down)
    with pytest.raises(RuntimeError):
        ls.run(tmp_path / "live.joblib", tmp_path / "log.csv")
    row = sources.read(tmp_path / "sources.csv")[0]
    assert row["source"] == "weather" and row["ok"] is False and "504" in row["error"]
