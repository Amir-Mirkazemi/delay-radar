from pathlib import Path

import pytest

from delay_radar import __main__ as front_door
from delay_radar import cli_reference as ref

DOC = Path(__file__).resolve().parents[1] / "docs" / "cli.md"


@pytest.mark.skipif(not DOC.parent.exists(), reason="docs are not in the Docker image")
def test_the_committed_reference_is_what_the_generator_writes():
    assert DOC.read_text() == ref.render(), "run: python -m delay_radar.cli_reference"


def test_every_tool_has_a_row_and_a_complete_first_sentence():
    text = ref.render()
    for name, module in front_door.COMMANDS.items():
        assert f"| `{name}` |" in text
        what = front_door.describe(module)
        assert len(what) > 15 and not what.endswith((" that", " the", " a", " of", " and")), (name, what)


def test_usage_lines_are_the_module_examples_only():
    lines = ref.usage("week_report")
    assert lines and all(ln.startswith(("python -m", "make ")) for ln in lines)
    assert ref.usage("hub_text")[0].startswith("python -m delay_radar.hub_text")


def test_main_writes_to_its_target(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ref, "TARGET", tmp_path / "docs" / "cli.md")
    (tmp_path / "docs").mkdir()
    assert ref.main([]) == 0 and (tmp_path / "docs" / "cli.md").read_text() == ref.render()
    assert "Wrote docs/cli.md" in capsys.readouterr().out
