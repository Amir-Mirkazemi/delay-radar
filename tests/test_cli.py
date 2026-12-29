import importlib

import pytest

from delay_radar import __main__ as cli


def test_every_command_names_a_module_with_a_main():
    for name, module in cli.COMMANDS.items():
        mod = importlib.import_module(f"delay_radar.{module}")
        assert callable(getattr(mod, "main", None)), f"{name} -> {module} has no main"


def test_every_command_has_a_description():
    for module in cli.COMMANDS.values():
        assert cli.describe(module), module


def test_no_arguments_lists_the_commands(capsys):
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "Usage: python -m delay_radar" in out
    assert all(name in out for name in cli.COMMANDS)


@pytest.mark.parametrize("word", ["help", "--help", "-h", "list"])
def test_help_words_list_the_commands(word, capsys):
    assert cli.main([word]) == 0
    assert "Commands:" in capsys.readouterr().out


def test_an_unknown_command_suggests_the_closest(capsys):
    assert cli.main(["digst"]) == 2
    assert "Did you mean 'digest'?" in capsys.readouterr().err


def test_an_unknown_command_with_no_close_match_still_points_to_the_list(capsys):
    assert cli.main(["zzzzzz"]) == 2
    err = capsys.readouterr().err
    assert "Unknown command" in err and "Did you mean" not in err


def test_arguments_after_the_name_go_to_the_tool(monkeypatch):
    seen = {}

    def fake_main(argv):
        seen["argv"] = argv
        return 3

    monkeypatch.setattr(importlib.import_module("delay_radar.digest"), "main", fake_main)
    assert cli.main(["digest", "some/folder"]) == 3
    assert seen["argv"] == ["some/folder"]


def test_a_tool_that_takes_no_arguments_is_called_without_them(monkeypatch):
    calls = []
    monkeypatch.setattr(importlib.import_module("delay_radar.doctor"), "main", lambda: calls.append(1) or 0)
    assert cli.main(["doctor"]) == 0 and calls == [1]


def test_a_tool_that_returns_text_or_nothing_counts_as_success(monkeypatch):
    monkeypatch.setattr(importlib.import_module("delay_radar.digest"), "main", lambda argv: "printed already")
    assert cli.main(["digest"]) == 0
    monkeypatch.setattr(importlib.import_module("delay_radar.digest"), "main", lambda argv: None)
    assert cli.main(["digest"]) == 0


def test_make_run_is_a_target_and_the_readme_says_how_to_use_it():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "Makefile").exists():
        return
    make = (root / "Makefile").read_text()
    assert "python -m delay_radar $(CMD)" in make.replace("$(PY) -m", "python -m")
    assert "make run CMD=digest" in (root / "README.md").read_text()


def test_the_readme_names_the_terminal_commands_and_each_is_a_real_command():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "README.md").exists():
        return
    from delay_radar import __main__ as cli
    text = (root / "README.md").read_text()
    for name in ("hub", "diff"):
        assert f"python -m delay_radar {name} " in text and name in cli.COMMANDS


def test_every_command_has_a_one_line_description_that_fits_the_listing():
    from delay_radar import __main__ as cli
    for name, module in cli.COMMANDS.items():
        text = cli.describe(module)
        assert text and "\n" not in text and len(text) <= 120, (name, text)


def test_command_names_are_lower_case_words_and_listed_in_order():
    import re

    from delay_radar import __main__ as cli
    assert all(re.fullmatch(r"[a-z]+(-[a-z]+)*", n) for n in cli.COMMANDS)
    lines = [ln.split()[0] for ln in cli.listing().splitlines() if ln.startswith("  ")]
    assert lines == sorted(cli.COMMANDS), "the listing is alphabetical, so a command is easy to find"


def test_help_for_a_command_prints_its_whole_docstring_and_every_command_has_one():
    from delay_radar import __main__ as cli
    for name in cli.COMMANDS:
        text = cli.help_for(name)
        assert len(text.splitlines()) >= 2 or len(text) > 40, name         # more than a bare title
        assert text.splitlines()[0] == cli.describe(cli.COMMANDS[name]) or text.startswith(cli.describe(cli.COMMANDS[name])[:20])


def test_help_prefix_works_with_help_flags_and_rejects_an_unknown_name(capsys):
    from delay_radar import __main__ as cli
    assert cli.main(["help", "movers"]) == 0
    assert "Which readings moved most" in capsys.readouterr().out
    assert cli.main(["movers", "--help"]) in (0, 1)                      # the tool itself decides; it must not crash
    assert cli.main(["help", "nope"]) == 2
    assert "Unknown command 'nope'" in capsys.readouterr().err
    assert cli.main(["help"]) == 0 and "help <command>" in capsys.readouterr().out


def test_version_flag_prints_the_package_version(capsys):
    import delay_radar
    from delay_radar import __main__ as cli
    for flag in ("--version", "-V"):
        assert cli.main([flag]) == 0
        assert capsys.readouterr().out.strip() == f"delay-radar {delay_radar.__version__}"
