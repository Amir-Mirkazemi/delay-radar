import shutil
import subprocess

import pytest

from delay_radar import completion as cp
from delay_radar import __main__ as front_door


def test_both_scripts_offer_every_command_and_the_help_words():
    for script in (cp.bash(), cp.zsh()):
        for name in front_door.COMMANDS:
            assert f" {name} " in script or script.count(name) >= 1
        assert "help list" in script


def test_the_names_are_the_front_doors_own_table_sorted():
    assert cp.names() == sorted(front_door.COMMANDS)


@pytest.mark.skipif(shutil.which("bash") is None, reason="no bash here")
def test_the_bash_script_is_valid_bash_and_completes_a_prefix(tmp_path):
    script = tmp_path / "c.sh"
    script.write_text(cp.bash())
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0
    probe = f'source {script}; COMP_WORDS=(delay-radar dig); COMP_CWORD=1; _delay_radar; echo "${{COMPREPLY[@]}}"'
    out = subprocess.run(["bash", "-c", probe], capture_output=True, text=True)
    assert out.stdout.split() == ["digest"] and out.returncode == 0


@pytest.mark.skipif(shutil.which("zsh") is None, reason="no zsh here")
def test_the_zsh_script_is_valid_zsh(tmp_path):
    script = tmp_path / "c.zsh"
    script.write_text(cp.zsh())
    assert subprocess.run(["zsh", "-n", str(script)]).returncode == 0


def test_main_prints_a_script_or_the_usage(capsys):
    assert cp.main(["bash"]) == 0 and "complete -F _delay_radar" in capsys.readouterr().out
    assert cp.main(["zsh"]) == 0 and "compdef" in capsys.readouterr().out
    assert cp.main([]) == 2 and cp.main(["fish"]) == 2
    assert "Usage: python -m delay_radar completion bash|zsh" in capsys.readouterr().err


def test_both_scripts_offer_every_command_and_the_version_flag_is_not_a_command():
    from delay_radar import completion as cp
    for script in (cp.bash(), cp.zsh()):
        for name in cp.names():
            assert name in script
    assert "--version" not in cp.names()
