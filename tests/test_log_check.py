import pytest

from delay_radar import log_check as lc

HEAD = "logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program\n"


def row(t, hub="ATL", direction="departure", risk=0.2, airline="Delta"):
    return f"{t},{hub},{airline},{direction},2026-12-16,10,{risk},False\n"


def log(tmp_path, *rows, head=HEAD):
    p = tmp_path / "log.csv"
    p.write_text(head + "".join(rows))
    return p


def test_missing_empty_and_headerless_logs_are_reported_not_raised(tmp_path):
    assert lc.inspect(tmp_path / "nope.csv")["rows"] == 0
    (tmp_path / "e.csv").write_text("")
    assert lc.inspect(tmp_path / "e.csv")["rows"] == 0
    assert "missing or empty" in lc.report(lc.inspect(tmp_path / "e.csv"))
    p = log(tmp_path, head="a,b\n")
    assert lc.inspect(p)["valid_rows"] == 0


def test_a_clean_log_has_no_problems(tmp_path):
    p = log(tmp_path, row("2026-12-16T10:00:00Z"), row("2026-12-16T10:30:00Z"), row("2026-12-16T11:00:00Z"))
    f = lc.inspect(p, hubs=["ATL"])
    assert (f["rows"], f["valid_rows"], f["runs"], f["bad_rows"], f["duplicate_rows"]) == (3, 3, 3, 0, 0)
    assert f["gaps"] == [] and f["silent_hubs"] == []
    assert lc.report(f).endswith("No problems found.")


def test_bad_and_duplicate_rows_are_counted_separately(tmp_path):
    p = log(tmp_path, row("2026-12-16T10:00:00Z"), row("2026-12-16T10:00:00Z"),
            row("not a time"), row("2026-12-16T10:30:00Z", risk=7), row("2026-12-16T11:00:00Z", direction="sideways"))
    f = lc.inspect(p)
    assert (f["rows"], f["valid_rows"], f["duplicate_rows"], f["bad_rows"]) == (5, 1, 1, 3)
    text = lc.report(f)
    assert "3 rows have a bad" in text and "1 rows repeat" in text


def test_a_long_silence_between_runs_is_a_gap(tmp_path):
    p = log(tmp_path, row("2026-12-16T10:00:00Z"), row("2026-12-16T10:30:00Z"), row("2026-12-16T14:00:00Z"))
    f = lc.inspect(p)
    assert f["gaps"] == [{"from": "2026-12-16T10:30:00+00:00", "to": "2026-12-16T14:00:00+00:00", "minutes": 210}]
    assert "no run for 210 minutes" in lc.report(f)
    assert lc.inspect(p, max_gap_minutes=300)["gaps"] == []


def test_a_hub_missing_from_the_newest_run_is_silent(tmp_path):
    p = log(tmp_path, row("2026-12-16T10:00:00Z", "ATL"), row("2026-12-16T10:00:00Z", "SEA"),
            row("2026-12-16T10:30:00Z", "ATL"))
    f = lc.inspect(p, hubs=["ATL", "SEA", "DFW"])
    assert f["silent_hubs"] == ["DFW", "SEA"] and f["hubs"]["ATL"]["readings"] == 2
    assert "not in the newest run: DFW, SEA" in lc.report(f)


def test_main_exits_nonzero_only_when_there_is_a_problem(tmp_path, capsys):
    ok = log(tmp_path, row("2026-12-16T10:00:00Z"))
    # the config hubs are all absent from this tiny log, so the check must flag them
    with pytest.raises(SystemExit) as e:
        lc.main([str(ok)])
    assert e.value.code == 1 and "PROBLEM" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        lc.main([str(tmp_path / "none.csv")])
    assert e.value.code == 0


def test_make_log_check_and_readme_mention_it():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "Makefile").exists():
        pytest.skip("repo-only files are not in the Docker image")
    assert "log-check:" in (root / "Makefile").read_text()
    assert "make log-check" in (root / "README.md").read_text()
