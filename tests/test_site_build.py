import pytest
import json
from datetime import datetime, timezone

from delay_radar import site_build as sb
from delay_radar.config import load_config
from tests.test_site_data import LIVE, PIPE, scored


def test_build_writes_page_and_data_files(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}, {"name": "Alaska", "hub": "SEA"}]}
    now = datetime(2026, 12, 8, 18, 5, tzinfo=timezone.utc)
    page = sb.build(scored(), cfg, LIVE, PIPE, tmp_path / "public", now)
    html = page.read_text()
    assert page.name == "index.html" and "Delay Radar" in html and "2026-12-08 18:05" in html
    data = json.loads((tmp_path / "public" / "data.json").read_text())
    assert [r["hub"] for r in data["board"]] == ["ATL", "SEA"]


def test_build_works_without_pipeline_metrics(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    page = sb.build(scored(), cfg, LIVE, None, tmp_path)
    assert "isn&rsquo;t live" not in page.read_text()


def test_missing_metrics_file_reads_as_none(tmp_path):
    assert sb._read_json(tmp_path / "nope.json") is None


def test_real_config_airlines_have_the_fields_the_page_needs():
    for a in load_config()["airlines"]:
        assert {"name", "hub"} <= set(a)


def test_main_fails_loudly_when_no_hub_has_weather(monkeypatch, tmp_path):
    import pandas as pd
    import pytest
    from delay_radar import live_score
    (tmp_path / "live.json").write_text(json.dumps(LIVE))
    monkeypatch.setattr(sb, "LIVE_METRICS", tmp_path / "live.json")
    monkeypatch.setattr(live_score, "run", lambda: pd.DataFrame(columns=live_score.LOG_COLS))
    with pytest.raises(SystemExit, match="keeping the previous page"):
        sb.main()


def test_run_summary_is_written_only_on_github_actions(monkeypatch, tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    target = tmp_path / "summary.md"
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path / "a")
    assert not target.exists()
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(target))
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path / "b")
    assert "| ATL | Delta |" in target.read_text()


def test_build_also_writes_404_and_robots(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert "Page not found" in (tmp_path / "404.html").read_text()
    assert (tmp_path / "robots.txt").read_text().startswith("User-agent: *")


def test_build_also_writes_the_csv(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    lines = (tmp_path / "data.csv").read_text().splitlines()
    assert lines[0].startswith("generated_at_utc,hub,airline")
    assert len(lines) == 3   # header plus departure and arrival for Delta at ATL


def test_build_also_writes_the_badge_file(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    badge = json.loads((tmp_path / "badge.json").read_text())
    assert badge["schemaVersion"] == 1 and badge["message"].startswith("Delta ATL")


def test_build_also_writes_the_sitemap_dated_from_the_build_time(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, datetime(2026, 12, 11, 23, 59, tzinfo=timezone.utc))
    assert "<lastmod>2026-12-11</lastmod>" in (tmp_path / "sitemap.xml").read_text()


def test_build_writes_a_feed_with_the_current_outlook(tmp_path):
    import xml.etree.ElementTree as ET
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}, {"name": "Alaska", "hub": "SEA"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4},
                        "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    feed = ET.fromstring((tmp_path / "feed.xml").read_text())
    title = feed.find("{http://www.w3.org/2005/Atom}entry").find("{http://www.w3.org/2005/Atom}title").text
    assert title.startswith("Seattle is in the high band")


def _log_rows(now, hub="ATL", airline="Delta", count=4):
    from datetime import timedelta
    header = "logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program\n"
    lines = []
    for i in range(count):
        t = (now - timedelta(minutes=30 * (count - i))).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(f"{t},{hub},{airline},departure,2026-12-12,14,{0.10 + 0.02 * i:.2f},False\n")
    return header + "".join(lines)


def test_build_puts_the_history_into_data_json_and_draws_the_chart(tmp_path):
    from delay_radar import history as hist
    now = datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc)
    log = tmp_path / "log.csv"
    log.write_text(_log_rows(now))
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    page = sb.build(scored(), cfg, LIVE, PIPE, tmp_path / "out", now, hist.series(hist.load(log), now))
    data = json.loads((tmp_path / "out" / "data.json").read_text())
    assert data["board"][0]["trend"]["departure"] == [10, 12, 14, 16]
    assert '<svg class="spark' in page.read_text()


def test_read_history_uses_the_log_named_by_the_environment(monkeypatch, tmp_path):
    now = datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc)
    log = tmp_path / "somewhere" / "log.csv"
    log.parent.mkdir()
    log.write_text(_log_rows(now))
    monkeypatch.setenv("DELAY_RADAR_LOG", str(log))
    assert len(sb.read_history(now)[("ATL", "Delta", "departure")]) == 4


def test_read_history_never_breaks_the_build(tmp_path):
    now = datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc)
    assert sb.read_history(now, tmp_path / "missing.csv") == {}
    garbage = tmp_path / "garbage.csv"
    garbage.write_bytes(b"\xff\xfe\x00not,a,csv\n\x00\x01")
    assert sb.read_history(now, garbage) == {}


def test_main_builds_the_page_with_charts_from_the_logged_history(monkeypatch, tmp_path):
    from delay_radar import live_score
    now = datetime.now(timezone.utc)
    log = tmp_path / "log.csv"
    log.write_text(_log_rows(now))
    (tmp_path / "live.json").write_text(json.dumps(LIVE))
    monkeypatch.setattr(sb, "LIVE_METRICS", tmp_path / "live.json")
    monkeypatch.setattr(sb, "PIPELINE_METRICS", tmp_path / "none.json")
    monkeypatch.setattr(sb, "OUT", tmp_path / "public")
    monkeypatch.setenv("DELAY_RADAR_LOG", str(log))
    monkeypatch.setattr(live_score, "run", lambda: scored())
    page = sb.main()
    assert page == tmp_path / "public" / "index.html"
    data = json.loads((tmp_path / "public" / "data.json").read_text())
    delta = next(r for r in data["board"] if r["airline"] == "Delta")
    assert delta["trend"]["departure"] == [10, 12, 14, 16]


def test_build_publishes_history_json_with_the_logged_readings(tmp_path):
    from delay_radar import history as hist
    now = datetime(2026, 12, 12, 20, 7, tzinfo=timezone.utc)
    log = tmp_path / "log.csv"
    log.write_text(_log_rows(now))
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path / "out", now, hist.series(hist.load(log), now))
    doc = json.loads((tmp_path / "out" / "history.json").read_text())
    assert doc["series"][0]["readings"][-1]["risk_pct"] == 16 and len(doc["series"][0]["readings"]) == 4


def test_build_still_writes_history_json_when_there_is_no_history(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert json.loads((tmp_path / "history.json").read_text())["series"] == []


def test_build_writes_status_json_next_to_the_page(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    s = json.loads((tmp_path / "status.json").read_text())
    assert s["ok"] is True and s["hubs_scored"] == 1 and s["readings"] == 2


def test_build_publishes_the_what_if_table_it_is_given(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    table = [{"hub": "ATL", "now_pct": 12, "now_level": "Low",
              "cases": [{"key": "storm", "label": "Thunderstorm", "pct": 40, "level": "High", "change": 28}]}]
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, what_if=table)
    assert json.loads((tmp_path / "data.json").read_text())["scenarios"] == table


def test_what_if_failure_never_stops_the_page(monkeypatch):
    from delay_radar import live_model
    def boom(*a, **k):
        raise RuntimeError("scikit-learn mismatch")
    monkeypatch.setattr(live_model, "load_bundle", boom)
    assert sb.read_what_if(scored()) == []


def test_main_says_why_hubs_were_left_out_when_none_could_be_scored(monkeypatch, tmp_path):
    import pandas as pd
    import pytest
    from delay_radar import live_score
    (tmp_path / "live.json").write_text(json.dumps(LIVE))
    monkeypatch.setattr(sb, "LIVE_METRICS", tmp_path / "live.json")
    empty = pd.DataFrame(columns=live_score.LOG_COLS)
    empty.attrs["skipped"] = {"ATL": ["report is 5.0 hours old"]}
    monkeypatch.setattr(live_score, "run", lambda: empty)
    with pytest.raises(SystemExit, match="Left out: ATL: report is 5.0 hours old"):
        sb.main()


def test_build_records_skipped_hubs_in_status_json(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, skipped={"DFW": ["report is 6.0 hours old"]})
    assert json.loads((tmp_path / "status.json").read_text())["skipped"] == {"DFW": ["report is 6.0 hours old"]}


def test_a_build_that_breaks_the_contract_writes_nothing(tmp_path, monkeypatch):
    from delay_radar import contracts
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    real = sb.site_data.assemble

    def broken(*a, **k):
        d = real(*a, **k)
        d["board"][0]["departure"]["pct"] = 250
        del d["bands"]
        return d
    monkeypatch.setattr(sb.site_data, "assemble", broken)
    with pytest.raises(contracts.ContractError) as e:
        sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert "Refusing to publish" in str(e.value) and "bands: missing" in str(e.value)
    assert list(tmp_path.iterdir()) == []


def test_a_good_build_still_passes_the_contract_with_what_if_rows(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    table = [{"hub": "ATL", "now_pct": 12, "now_level": "Low",
              "cases": [{"key": "storm", "label": "Thunderstorm", "pct": 40, "level": "High", "change": 28}]}]
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, what_if=table, skipped={"DFW": ["stale"]})
    assert (tmp_path / "index.html").exists()


def test_commit_id_is_the_short_sha_or_none():
    assert sb.commit_id({"GITHUB_SHA": "0983a09ABCDEF1234567890abcdef1234567890"}) == "0983a09"
    assert sb.commit_id({}) is None and sb.commit_id({"GITHUB_SHA": ""}) is None
    assert sb.commit_id({"GITHUB_SHA": "not a sha"}) is None


def test_status_json_records_the_commit_that_built_it(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, commit="0983a09")
    assert json.loads((tmp_path / "status.json").read_text())["build"] == {"commit": "0983a09"}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert json.loads((tmp_path / "status.json").read_text())["build"] == {"commit": None}


def test_the_page_footer_shows_the_build_commit(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, commit="0983a09")
    assert "/commit/0983a09" in (tmp_path / "index.html").read_text()
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert "/commit/" not in (tmp_path / "index.html").read_text()


def test_write_atomic_replaces_the_file_and_leaves_no_temp_file(tmp_path):
    target = tmp_path / "data.json"
    target.write_text("old")
    sb.write_atomic(target, "new")
    assert target.read_text() == "new" and [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_a_failed_write_keeps_the_old_file_and_cleans_up(tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    target.write_text("old")

    def boom(src, dst):
        raise OSError("disk full")
    monkeypatch.setattr(sb.os, "replace", boom)
    with pytest.raises(OSError):
        sb.write_atomic(target, "new")
    assert target.read_text() == "old" and [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_a_render_failure_writes_none_of_the_files(tmp_path, monkeypatch):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}

    def boom(*a, **k):
        raise RuntimeError("render broke")
    monkeypatch.setattr(sb.site_render, "render", boom)
    with pytest.raises(RuntimeError):
        sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_a_build_leaves_only_the_published_files(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}]}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "404.html", "badge.json", "data.csv", "data.json", "feed.json", "feed.xml", "history.json", "icon.svg", "index.html",
        "manifest.webmanifest", "quality-badge.json", "quality.json", "robots.txt", "security.txt", "sitemap.xml", "status.json"]


def test_a_build_writes_one_small_file_per_hub(tmp_path):
    import json as _json
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    doc = _json.loads((tmp_path / "hubs" / "ATL.json").read_text())
    assert doc["hub"] == "ATL" and doc["airlines"][0]["airline"] == "Delta"


def test_a_build_writes_a_page_beside_each_hub_file(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}, {"name": "Alaska", "hub": "SEA"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4},
                        "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path, commit="abc1234")
    assert sorted(p.name for p in (tmp_path / "hubs").iterdir()) == [
        "ATL.csv", "ATL.html", "ATL.json", "SEA.csv", "SEA.html", "SEA.json"]
    page = (tmp_path / "hubs" / "SEA.html").read_text()
    assert "<h1>Seattle (SEA)</h1>" in page and "Delta" not in page and "abc1234" in page


def test_the_build_keeps_an_incident_history_when_given_a_file(tmp_path):
    from datetime import datetime, timezone

    from delay_radar import incidents, site_build
    path = tmp_path / "incidents.csv"
    now = datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc)
    sick = {"ok": False, "problems": ["silent hubs: LAS"]}
    assert site_build.track_incidents(None, sick, now) == []
    [one] = site_build.track_incidents(path, sick, now)
    assert one["closed_utc"] is None and one["problems"] == ["silent hubs: LAS"]
    well = site_build.track_incidents(path, {"ok": True, "problems": []}, now.replace(hour=7))
    assert well[0]["minutes"] == 60.0 and incidents.read(path)[0]["closed_utc"]
    assert site_build.track_incidents(tmp_path / "no" / "such" / "x" / "i.csv", {"ok": True, "problems": []}, now) is not None


def test_the_built_sitemap_names_every_hub_page(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    assert "<loc>https://amir-mirkazemi.github.io/delay-radar/hubs/ATL.html</loc>" in (tmp_path / "sitemap.xml").read_text()


def test_read_week_summarizes_the_log_and_gives_nothing_for_a_missing_or_unreadable_one(tmp_path):
    import pandas as pd
    times = pd.date_range("2026-12-10", periods=144, freq="30min", tz="UTC")
    lines = ["logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program"]
    for t in times:
        for d in ("departure", "arrival"):
            lines.append(f"{t.strftime('%Y-%m-%dT%H:%M:%SZ')},ATL,Delta,{d},2026-12-10,9,0.2,False")
    log = tmp_path / "log.csv"
    log.write_text("\n".join(lines) + "\n")
    (row,) = sb.read_week(log)
    assert row["hub"] == "ATL" and row["mean_pct"] == 20 and row["days"] == 3
    assert sb.read_week(tmp_path / "nope.csv") == []
    (tmp_path / "bad.csv").write_text("not,a,log\n1,2,3\n")
    assert sb.read_week(tmp_path / "bad.csv") == []


def test_each_hub_gets_a_csv_of_its_readings_beside_its_json(tmp_path):
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    lines = (tmp_path / "hubs" / "ATL.csv").read_text().splitlines()
    assert lines[0] == "hub,airline,direction,time_utc,risk_pct"
    assert all(line.startswith("hub") or line.startswith("ATL,Delta,") for line in lines)


def test_hub_csv_is_header_only_for_a_hub_with_no_series():
    from delay_radar import site_data
    assert site_data.hub_csv({"hub": "ATL", "series": []}) == "hub,airline,direction,time_utc,risk_pct\n"
    doc = {"hub": "ATL", "series": [{"airline": "Delta", "direction": "arrival",
                                      "readings": [{"time_utc": "2026-12-28T05:00:00Z", "risk_pct": 12}]}]}
    assert site_data.hub_csv(doc).splitlines()[1] == "ATL,Delta,arrival,2026-12-28T05:00:00Z,12"


def test_a_hub_csv_has_one_row_per_reading_in_its_json(tmp_path):
    import json as _json
    cfg = {"airlines": [{"name": "Delta", "hub": "ATL"}],
           "airports": {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}}}
    sb.build(scored(), cfg, LIVE, PIPE, tmp_path)
    doc = _json.loads((tmp_path / "hubs" / "ATL.json").read_text())
    rows = (tmp_path / "hubs" / "ATL.csv").read_text().splitlines()[1:]
    assert len(rows) == sum(len(s["readings"]) for s in doc["series"])


def test_hub_csv_quotes_airline_names_with_commas_and_quotes_so_it_round_trips():
    import csv
    import io

    from delay_radar import site_data
    name = 'Odd, "Air" Lines'
    doc = {"hub": "ATL", "series": [{"airline": name, "direction": "arrival",
                                      "readings": [{"time_utc": "2026-12-29T05:00:00Z", "risk_pct": 7}]}]}
    rows = list(csv.reader(io.StringIO(site_data.hub_csv(doc))))
    assert rows[1] == ["ATL", name, "arrival", "2026-12-29T05:00:00Z", "7"]
    assert all(len(r) == 5 for r in rows)


def test_hub_csv_ends_with_one_newline_and_uses_unix_line_endings():
    from delay_radar import site_data
    text = site_data.hub_csv({"hub": "ATL", "series": [{"airline": "A", "direction": "arrival",
                                                         "readings": [{"time_utc": "t", "risk_pct": 1}]}]})
    assert text.endswith("\n") and not text.endswith("\n\n") and "\r" not in text


def test_read_streaks_reads_the_log_and_any_failure_gives_none(tmp_path):
    from tests.test_streaks import log
    path = tmp_path / "log.csv"
    log(days=1, risk=lambda t: 0.40).assign(logged_at_utc=lambda d: d["logged_at_utc"].astype(str)).to_csv(path, index=False)
    (row,) = sb.read_streaks(path)
    assert row["hub"] == "ATL" and row["level"] == "High" and row["hours"] == 23.5
    assert sb.read_streaks(tmp_path / "missing.csv") == []
