from datetime import date

from delay_radar import week_report as wr
from tests.test_weekly import log


def test_the_note_has_a_row_per_hub_and_names_the_calmest_and_busiest():
    import pandas as pd
    df = pd.concat([log(hub="ATL", risk=lambda t: 0.10), log(hub="SEA", risk=lambda t: 0.40 if t.hour == 18 else 0.20)])
    from delay_radar import weekly
    note = wr.render(weekly.summarize(df), date(2026, 12, 13))
    assert note.startswith("# Delay Radar, last 7 days (to 2026-12-13)")
    assert "| ATL | 3 | 10% | 10% | 0% |" in note and "| SEA | 3 |" in note
    assert "ATL was the calmest hub on average (10%) and SEA the busiest (21%)" in note
    assert "18:00 UTC (10 a.m. PST)" in note                              # SEA, December: UTC-8


def test_a_young_log_says_so_instead_of_printing_an_empty_table():
    note = wr.render([], date(2026, 12, 13))
    assert "Not enough history yet" in note and "|" not in note


def test_main_reads_a_log_file(tmp_path, capsys):
    path = tmp_path / "log.csv"
    log(hub="ATL", days=3).assign(logged_at_utc=lambda d: d["logged_at_utc"].astype(str)).to_csv(path, index=False)
    assert wr.main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "| ATL | 3 | 10% |" in out and "to 2026-12-12" in out


def test_main_with_no_log_prints_the_young_log_note(tmp_path, capsys):
    assert wr.main([str(tmp_path / "nothing.csv")]) == 0
    assert "Not enough history yet" in capsys.readouterr().out


def test_a_tie_between_hubs_goes_to_the_earlier_name():
    rows = [{"hub": "SEA", "days": 3, "runs": 144, "mean_pct": 10, "max_pct": 10, "share_high_pct": 0,
             "calmest_hour_utc": 1, "busiest_hour_utc": 2},
            {"hub": "ATL", "days": 3, "runs": 144, "mean_pct": 10, "max_pct": 10, "share_high_pct": 0,
             "calmest_hour_utc": 1, "busiest_hour_utc": 2}]
    assert "ATL was the calmest hub on average (10%) and ATL the busiest (10%)" in wr.render(rows, date(2026, 12, 13))


def test_hub_option_keeps_one_hub(tmp_path, capsys):
    import pandas as pd
    path = tmp_path / "log.csv"
    both = pd.concat([log(hub="ATL"), log(hub="SEA")])
    both.assign(logged_at_utc=both["logged_at_utc"].astype(str)).to_csv(path, index=False)
    assert wr.main([str(path), "--hub", "sea"]) == 0
    out = capsys.readouterr().out
    assert "| SEA |" in out and "| ATL |" not in out


def test_bad_options_exit_2_with_the_usage(capsys):
    for bad in (["--hub"], ["--hub", "ATLANTA"], ["a.csv", "b.csv"]):
        assert wr.main(bad) == 2
    assert "Usage: python -m delay_radar.week_report" in capsys.readouterr().err


def test_split_args_defaults_to_the_real_log_and_no_hub():
    from delay_radar.config import log_path
    assert wr.split_args([]) == (log_path(), None)


def test_the_note_ends_with_right_now_lines_when_streaks_are_given_and_main_adds_them(tmp_path, capsys):
    now = [{"hub": "ATL", "level": "Low", "pct": 10, "since_utc": "2026-12-12 20:00", "hours": 3.5}]
    note = wr.render([], date(2026, 12, 13), now)
    assert "Right now:" not in note                                    # a young log gets only the young-log note
    rows = [{"hub": "ATL", "days": 3, "runs": 144, "mean_pct": 10, "max_pct": 10, "share_high_pct": 0,
             "calmest_hour_utc": 1, "busiest_hour_utc": 2}]
    note = wr.render(rows, date(2026, 12, 13), now)
    assert note.rstrip().endswith("- ATL  Low (10%) for 3.5 h, since 2026-12-12 20:00 UTC")
    assert "Right now:" not in wr.render(rows, date(2026, 12, 13))
    path = tmp_path / "log.csv"
    log(hub="ATL", days=3).assign(logged_at_utc=lambda d: d["logged_at_utc"].astype(str)).to_csv(path, index=False)
    assert wr.main([str(path)]) == 0
    assert "Right now:" in capsys.readouterr().out


def test_right_now_lines_appear_only_when_streaks_are_given():
    import pandas as pd

    from delay_radar import weekly
    df = pd.concat([log(hub="ATL", risk=lambda t: 0.10), log(hub="SEA", risk=lambda t: 0.40)])
    rows = weekly.summarize(df)
    assert "Right now:" not in wr.render(rows, date(2026, 12, 13))
    note = wr.render(rows, date(2026, 12, 13), now=[{"hub": "SEA", "level": "High", "pct": 40, "since_utc": "2026-12-13 02:00", "hours": 3.0}])
    assert "Right now:" in note and "- " in note.split("Right now:")[1] and "SEA" in note.split("Right now:")[1]
