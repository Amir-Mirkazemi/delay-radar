"""Keep the README honest: the files and links it points to must exist."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "README.md").exists():
    # The Docker image only carries src, tests, dags and config.yaml, so there is no README to check.
    pytest.skip("README.md is not part of this environment (Docker image)", allow_module_level=True)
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


def test_readme_badges_point_at_files_the_build_and_ci_really_produce():
    assert "workflows/ci.yml/badge.svg" in README
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()
    assert "badge.json" in README
    from delay_radar import site_build
    import inspect
    assert "badge.json" in inspect.getsource(site_build.build)


def test_preview_image_exists_is_a_real_png_and_is_labeled_as_sample_data():
    text = README
    m = re.search(r"!\[([^\]]*)\]\((docs/[^)]+\.png)\)", text)
    assert m, "the README should show a preview image from docs/"
    assert "sample data" in m.group(1).lower() and "not from live readings" in text
    png = (ROOT / m.group(2)).read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 400_000     # a real PNG, small enough to clone quickly


def test_the_live_compare_command_is_a_real_make_target_and_module():
    makefile = (ROOT / "Makefile").read_text()
    assert "live-compare:" in makefile and "delay_radar.live_compare" in makefile
    assert "make live-compare" in README and (ROOT / "src/delay_radar/live_compare.py").exists()
    assert "no accuracy gain is claimed" in README


def test_every_make_target_is_listed_in_the_readme_shortcuts():
    if not (ROOT / "Makefile").exists():
        pytest.skip("Makefile is not in this layout")
    targets = set(re.findall(r"^([a-z-]+):", (ROOT / "Makefile").read_text(), re.M)) - {"help", "install"}
    line = next(ln for ln in README.splitlines() if ln.startswith("Shortcuts:"))
    assert sorted(t for t in targets if f"`make {t}`" not in line) == []


def test_the_data_quality_badge_points_at_a_file_the_build_writes():
    import inspect

    from delay_radar import site_build
    assert "quality-badge.json" in README and "quality-badge.json" in inspect.getsource(site_build.build)


def test_the_readme_lists_the_hub_csv_columns_the_build_writes_and_the_two_feeds():
    from delay_radar import site_data
    text = (ROOT / "README.md").read_text()
    assert ", ".join(f"`{c}`" for c in site_data.HUB_CSV_COLUMNS[:-1]) + " and `" + site_data.HUB_CSV_COLUMNS[-1] + "`" in text
    assert "hubs/ATL.csv" in text and "feed.json" in text and "feed.xml" in text


def test_the_readme_points_at_the_generated_cli_reference_and_names_the_newer_tools():
    from delay_radar import __main__ as cli
    text = (ROOT / "README.md").read_text()
    assert "[docs/cli.md](docs/cli.md)" in text
    for name in ("movers", "streaks", "completion"):
        assert f"python -m delay_radar {name}" in text or "delay_radar completion" in text
        assert name in cli.COMMANDS


def test_the_readme_explains_streaks_and_links_the_decision_that_exists():
    text = (ROOT / "README.md").read_text()
    assert "**How long has a hub been High?**" in text and "/v1/streaks" in text
    assert (ROOT / "docs" / "decisions" / "0015-a-gap-in-the-log-ends-a-streak.md").exists()
    assert "(docs/decisions/0015-a-gap-in-the-log-ends-a-streak.md)" in text


def test_the_readme_links_the_hub_page_guide():
    assert "(docs/reading-a-hub-page.md)" in (ROOT / "README.md").read_text()
