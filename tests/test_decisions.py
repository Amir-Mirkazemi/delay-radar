import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "docs" / "decisions"
pytestmark = pytest.mark.skipif(not FOLDER.exists(), reason="docs are not in the Docker image")


def records():
    return sorted(p for p in FOLDER.glob("[0-9]*.md"))


def test_records_are_numbered_without_gaps_from_one():
    nums = [int(p.name[:4]) for p in records()]
    assert nums and nums == list(range(1, len(nums) + 1))


def test_every_record_has_a_status_and_the_three_sections():
    for p in records():
        text = p.read_text()
        assert re.match(rf"# {int(p.name[:4])}\. \S", text), p.name
        assert re.search(r"^Status: (accepted|superseded by \d+|proposed)$", text, re.M), p.name
        for head in ("## Context", "## Decision", "## Consequences"):
            assert head in text, (p.name, head)


def test_the_index_lists_every_record_and_only_real_ones():
    index = (FOLDER / "README.md").read_text()
    linked = re.findall(r"\]\((\d{4}-[\w-]+\.md)\)", index)
    assert sorted(linked) == [p.name for p in records()]


def test_records_only_name_files_and_modules_that_exist():
    for p in records():
        for path in re.findall(r"`((?:src|docs|models)/[\w./-]+)`", p.read_text()):
            assert (ROOT / path).exists(), (p.name, path)


def test_the_streak_decision_names_the_constant_and_the_file_it_describes():
    from delay_radar import streaks
    text = (FOLDER / "0015-a-gap-in-the-log-ends-a-streak.md").read_text()
    assert "MAX_GAP" in text and "src/delay_radar/streaks.py" in text
    assert streaks.MAX_GAP.total_seconds() == 90 * 60 and "90 minutes" in text


def test_every_decision_has_a_status_from_the_allowed_list_and_the_three_sections():
    for path in sorted(FOLDER.glob("0*.md")):
        text = path.read_text()
        status = next((l for l in text.splitlines() if l.startswith("Status:")), "")
        assert status.split(":", 1)[1].strip().split()[0] in {"accepted", "superseded", "proposed", "deprecated"}, path.name
        for heading in ("## Context", "## Decision", "## Consequences"):
            assert heading in text, f"{path.name} lacks {heading}"
