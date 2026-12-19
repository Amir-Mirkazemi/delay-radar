import pandas as pd

from delay_radar import log_export as ex


def write_log(path, rows):
    path.write_text("logged_at_utc,hub,airline,direction,risk\n" + "\n".join(rows) + "\n")


ROWS = ["2026-12-17T23:30:00+00:00,ATL,Delta,departure,0.10",
        "2026-12-18T00:00:00+00:00,ATL,Delta,departure,0.20",
        "2026-12-18T00:00:00+00:00,ATL,Delta,arrival,0.40",
        "2026-12-18T00:30:00+00:00,SEA,Alaska,departure,0.05",
        "garbage,ATL,Delta,departure,0.5"]


def test_the_parquet_file_holds_the_usable_rows_with_real_types(tmp_path):
    write_log(tmp_path / "log.csv", ROWS)
    counts = ex.export(tmp_path / "log.csv", tmp_path / "out")
    df = pd.read_parquet(tmp_path / "out" / "readings.parquet")
    assert counts["readings"] == len(df) == 4
    assert str(df["risk"].dtype) == "float32" and df["hub"].astype(str).tolist().count("ATL") == 3
    assert set(df["date_utc"]) == {"2026-12-17", "2026-12-18"}


def test_the_daily_rollup_has_one_row_per_day_and_hub(tmp_path):
    write_log(tmp_path / "log.csv", ROWS)
    ex.export(tmp_path / "log.csv", tmp_path / "out")
    d = pd.read_csv(tmp_path / "out" / "daily.csv")
    assert list(d["hub"]) == ["ATL", "ATL", "SEA"] and list(d["date_utc"])[:2] == ["2026-12-17", "2026-12-18"]
    atl18 = d[(d["hub"] == "ATL") & (d["date_utc"] == "2026-12-18")].iloc[0]
    assert (atl18["runs"], atl18["readings"], atl18["mean_pct"], atl18["max_pct"], atl18["share_high_pct"]) == (1, 2, 30.0, 40.0, 50.0)


def test_a_missing_log_exports_empty_files_not_an_error(tmp_path):
    counts = ex.export(tmp_path / "nope.csv", tmp_path / "out")
    assert counts == {"readings": 0, "days": 0}
    assert list(pd.read_csv(tmp_path / "out" / "daily.csv").columns)[:2] == ["date_utc", "hub"]


def test_the_log_is_not_changed(tmp_path):
    write_log(tmp_path / "log.csv", ROWS)
    before = (tmp_path / "log.csv").read_bytes()
    ex.export(tmp_path / "log.csv", tmp_path / "out")
    assert (tmp_path / "log.csv").read_bytes() == before


def test_main_prints_what_it_wrote(tmp_path, capsys):
    write_log(tmp_path / "log.csv", ROWS)
    assert ex.main([str(tmp_path / "log.csv"), "--out", str(tmp_path / "o")]) == 0
    assert "Wrote 4 readings and 3 day-hub rows" in capsys.readouterr().out
