"""Small hygiene guard: text files end with a newline, have no trailing spaces and, except for the
Makefile, no tab characters. Matches the rules in .editorconfig so editors and CI agree."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / ".git").exists():
    # The Docker image carries no git history or repo files to check.
    pytest.skip("not a git checkout", allow_module_level=True)

TEXT = {".py", ".md", ".yml", ".yaml", ".ini", ".toml", ".txt"}


def tracked_text_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines()
            if Path(p).suffix in TEXT or Path(p).name in {".editorconfig", ".gitignore"}]


def test_there_are_text_files_to_check():
    assert len(tracked_text_files()) > 20


@pytest.mark.parametrize("path", tracked_text_files(), ids=lambda p: str(p.relative_to(ROOT)))
def test_file_is_tidy(path):
    text = path.read_text()
    rel = path.relative_to(ROOT)
    assert text == "" or text.endswith("\n"), f"{rel} does not end with a newline"
    for n, line in enumerate(text.splitlines(), 1):
        assert line == line.rstrip(), f"{rel}:{n} has trailing whitespace"
        assert "\t" not in line, f"{rel}:{n} contains a tab"
