import pandas as pd

from delay_radar import streaks as st
from tests.test_weekly import log


def test_a_hub_that_has_been_calm_all_along_has_one_long_streak():
    (row,) = st.streaks(log(days=1, risk=lambda t: 0.10))
    assert row["level"] == "Low" and row["pct"] == 10
    assert row["since_utc"] == "2026-12-10 00:00" and row["hours"] == 23.5


def test_the_streak_starts_where_the_band_last_changed():
    # 40% until noon, then 10%: the newest runs are Low and began at 12:00
    (row,) = st.streaks(log(days=1, risk=lambda t: 0.40 if t.hour < 12 else 0.10))
    assert row["level"] == "Low" and row["since_utc"] == "2026-12-10 12:00" and row["hours"] == 11.5


def test_a_single_run_is_just_now():
    df = log(days=1).iloc[:2]                                           # one run: both directions at 00:00
    (row,) = st.streaks(df)
    assert row["hours"] == 0.0 and "just now" in st.render([row])


def test_a_gap_over_ninety_minutes_ends_the_streak():
    df = log(days=1, risk=lambda t: 0.10)
    df = df[~df["logged_at_utc"].dt.hour.isin([5, 6])]                 # no runs from 05:00 to 06:59
    (row,) = st.streaks(df)
    assert row["since_utc"] == "2026-12-10 07:00" and row["hours"] == 16.5


def test_each_hub_is_judged_on_its_own_runs_and_in_name_order():
    df = pd.concat([log(hub="SEA", days=1, risk=lambda t: 0.35), log(hub="ATL", days=1, risk=lambda t: 0.05)])
    rows = st.streaks(df)
    assert [(r["hub"], r["level"]) for r in rows] == [("ATL", "Low"), ("SEA", "High")]
    text = st.render(rows)
    assert text.splitlines()[1].startswith("SEA  High (35%) for 23.5 h, since 2026-12-10 00:00 UTC")


def test_render_and_main_handle_an_empty_or_missing_log(tmp_path, capsys):
    assert st.render([]) == "No runs logged yet."
    assert st.main([str(tmp_path / "nothing.csv")]) == 0
    assert "No runs logged yet." in capsys.readouterr().out
    bad = tmp_path / "bad.csv"
    bad.write_text("not,a,log\n1,2,3\n")
    assert st.main([str(bad)]) == 0                       # the loader treats an unreadable log as an empty one
    assert "No runs logged yet." in capsys.readouterr().out


def test_hub_option_keeps_one_hub_and_bad_options_exit_2(tmp_path, capsys):
    path = tmp_path / "log.csv"
    both = pd.concat([log(hub="ATL", days=1), log(hub="SEA", days=1, risk=lambda t: 0.35)])
    both.assign(logged_at_utc=both["logged_at_utc"].astype(str)).to_csv(path, index=False)
    assert st.main([str(path), "--hub", "sea"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("SEA") and "ATL" not in out
    assert st.main([str(path), "--hub", "ZZ"]) == 2
    assert "Usage: python -m delay_radar.streaks" in capsys.readouterr().err
    assert st.main([str(path), "--hub", "LAS"]) == 0 and "No runs logged yet." in capsys.readouterr().out


def test_on_many_random_logs_a_streak_is_consistent_with_the_newest_run():
    import random

    from delay_radar import site_data
    rnd = random.Random(9)
    for _ in range(60):
        levels = [rnd.choice((0.05, 0.2, 0.4)) for _ in range(48)]
        df = log(days=1, risk=lambda t, lv=levels: lv[t.hour * 2 + t.minute // 30])
        keep = [i for i in range(len(df)) if rnd.random() > 0.15]
        (row,) = st.streaks(df.iloc[keep]) if keep else [None]
        if row is None:
            continue
        assert row["hours"] >= 0
        assert row["level"] == site_data.level_of_pct(row["pct"])
        assert row["since_utc"] <= "2026-12-10 23:30"


def test_a_hub_filter_that_matches_nothing_prints_the_empty_message_and_succeeds(tmp_path, capsys):
    path = tmp_path / "log.csv"
    log(days=1).to_csv(path, index=False)
    assert st.main([str(path), "--hub", "ZZZ"]) == 0
    assert capsys.readouterr().out.strip() == st.render([]).strip()


def test_a_missing_hub_name_after_the_flag_is_a_usage_error(capsys):
    assert st.main(["--hub"]) == 2
    assert "Usage" in capsys.readouterr().err
