import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "runbook.md"
pytestmark = pytest.mark.skipif(not DOC.exists() or not (ROOT / "Makefile").exists(),
                                reason="repo-only files are not in the Docker image")


def test_every_make_target_the_runbook_uses_exists():
    targets = set(re.findall(r"^([a-z-]+):", (ROOT / "Makefile").read_text(), re.M))
    used = set(re.findall(r"`make ([a-z-]+)", DOC.read_text()))
    assert used and sorted(used - targets) == []


def test_every_file_and_module_it_names_exists():
    text = DOC.read_text()
    for path in set(re.findall(r"`((?:src|docs|models)/[\w./-]+)`", text)):
        assert (ROOT / path).exists(), path
    for mod in set(re.findall(r"python -m (delay_radar\.\w+)", text)):
        assert (ROOT / "src" / (mod.replace(".", "/") + ".py")).exists(), mod


def test_it_names_the_workflow_and_branch_the_automation_really_uses():
    live = (ROOT / ".github" / "workflows" / "live.yml").read_text()
    assert "name: Live page" in live and "live-data" in live and "Live page" in DOC.read_text()
    assert "live-data" in DOC.read_text()


def test_the_error_messages_it_quotes_are_the_ones_the_code_raises():
    src = (ROOT / "src" / "delay_radar" / "site_build.py").read_text() + (ROOT / "src" / "delay_radar" / "contracts.py").read_text()
    for quoted in ("No current weather for any hub", "Refusing to publish", "Left out:"):
        assert quoted in DOC.read_text() and quoted in src


def test_every_problem_quality_json_can_report_is_explained_in_the_runbook():
    health = (ROOT / "src" / "delay_radar" / "health.py").read_text()
    section = DOC.read_text().split("## `quality.json` says `ok: false`")[1].split("\n## ")[0]
    phrases = ["bad log rows", "repeated log rows", "gaps between runs", "silent hubs", "stuck readings",
               "model outputs moved", "model file does not match its checksum"]
    for phrase in phrases:
        assert phrase in health, phrase          # still what the code says
        assert f"**{phrase}**" in section or phrase in section, phrase


def test_the_outage_section_matches_the_retry_settings_and_the_tools_it_names():
    from delay_radar.ingest import metar
    section = DOC.read_text().split("## A run failed with a 504")[1].split("\n## ")[0]
    assert metar.TRIES == 5 and "five times" in section
    assert sum(metar.WAIT * 2 ** i for i in range(metar.TRIES - 1)) == 75 and "75 seconds" in section
    live = (ROOT / ".github" / "workflows" / "live.yml").read_text()
    assert "for attempt in 1 2 3" in live and "three times" in section
    for module in ("sources", "incidents"):
        assert f"delay_radar.{module}" in section
