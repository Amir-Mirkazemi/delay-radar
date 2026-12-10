"""Keep the README honest: the files and links it points to must exist."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()


def test_relative_markdown_links_point_at_real_files():
    links = re.findall(r"\]\(([^)\s]+)\)", README)
    local = [l.split("#")[0] for l in links if not l.startswith(("http://", "https://", "#", "mailto:"))]
    assert local, "expected at least the airline guide link"
    for target in local:
        assert (ROOT / target).exists(), f"README links to {target}, which does not exist"


def test_full_paths_in_backticks_exist():
    paths = re.findall(r"`((?:src|tests|docs|dags|models|\.github)/[\w./-]+\.\w+)`", README)
    assert paths
    for p in sorted(set(paths)):
        assert (ROOT / p).exists(), f"README mentions {p}, which does not exist"


def test_workflows_named_in_the_readme_exist():
    for name in re.findall(r"`\.github/workflows/([\w.-]+)`", README):
        assert (ROOT / ".github" / "workflows" / name).exists(), name


def test_every_workflow_is_described_in_the_readme():
    for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
        assert wf.name in README, f"{wf.name} is not mentioned in the README"
