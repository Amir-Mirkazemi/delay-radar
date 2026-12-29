"""Plain checks over the source files themselves, so small habits do not erode."""
import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "delay_radar"
FILES = sorted(SRC.rglob("*.py"))

pytestmark = pytest.mark.skipif(not FILES, reason="source not present")


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(SRC)))
def test_every_module_starts_with_a_docstring(path):
    tree = ast.parse(path.read_text())
    if path.name == "__init__.py" and not tree.body:
        return
    assert ast.get_docstring(tree), f"{path.name} needs a module docstring saying what it is for"


def test_no_leftover_todo_or_fixme_markers():
    found = [f"{p.name}:{n}" for p in FILES for n, line in enumerate(p.read_text().splitlines(), 1)
             if "TODO" in line or "FIXME" in line or "XXX" in line]
    assert not found, found


def test_no_stray_print_debugging_of_variables():
    found = [f"{p.name}:{n}" for p in FILES for n, line in enumerate(p.read_text().splitlines(), 1)
             if line.strip().startswith(("print(f\"DEBUG", "print('DEBUG", "breakpoint(", "import pdb"))]
    assert not found, found


def test_no_file_has_trailing_whitespace_or_tabs():
    found = [f"{p.name}:{n}" for p in FILES for n, line in enumerate(p.read_text().splitlines(), 1)
             if line != line.rstrip() or "\t" in line]
    assert not found, found[:10]
