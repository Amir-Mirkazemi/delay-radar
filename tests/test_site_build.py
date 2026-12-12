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
