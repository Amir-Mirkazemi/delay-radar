import pandas as pd

from delay_radar import log_compact as lc

HEAD = "logged_at_utc,hub,airline,direction,local_date,local_hour,risk,faa_program"


def log(*rows):
    return pd.read_csv(__import__("io").StringIO("\n".join([HEAD, *rows]) + "\n"))


GOOD = "2026-12-18T10:00:00+00:00,ATL,Delta,departure,2026-12-18,5,0.2,False"


def test_bad_and_repeated_rows_are_dropped_and_the_rest_sorted():
    raw = log("2026-12-18T10:30:00+00:00,ATL,Delta,departure,2026-12-18,5,0.3,False", GOOD, GOOD.replace("0.2", "0.25"),
              "garbage,ATL,Delta,departure,x,5,0.3,False",
              "2026-12-18T11:00:00+00:00,ATL,Delta,sideways,2026-12-18,6,0.3,False",
              "2026-12-18T11:00:00+00:00,ATL,Delta,arrival,2026-12-18,6,1.7,False")
    out, n = lc.compact(raw)
    assert (n["read"], n["bad"], n["repeated"], n["kept"]) == (6, 3, 1, 2)
    assert out["risk"].tolist() == [0.25, 0.3]        # the later copy wins, oldest time first
    assert list(out.columns) == list(raw.columns)


def test_keep_days_drops_rows_older_than_that_before_the_newest():
    raw = log("2026-12-01T00:00:00+00:00,ATL,Delta,departure,2026-12-01,0,0.1,False",
              "2026-12-17T00:00:00+00:00,ATL,Delta,departure,2026-12-17,0,0.1,False", GOOD)
    out, n = lc.compact(raw, keep_days=3)
    assert n["too_old"] == 1 and len(out) == 2


def test_a_log_without_the_expected_columns_or_rows_gives_nothing():
    assert lc.compact(pd.DataFrame({"a": [1]}))[1]["kept"] == 0
    assert lc.compact(log())[0].empty


def test_main_writes_a_copy_and_leaves_the_original_alone(tmp_path, capsys):
    p = tmp_path / "log.csv"
    p.write_text("\n".join([HEAD, GOOD, GOOD]) + "\n")
    before = p.read_bytes()
    assert lc.main([str(p)]) == 0
    assert p.read_bytes() == before
    assert len(pd.read_csv(tmp_path / "log.cleaned.csv")) == 1
    assert "dropped 0 bad, 1 repeated" in capsys.readouterr().out


def test_main_refuses_to_overwrite_the_original_and_reports_a_missing_log(tmp_path, capsys):
    p = tmp_path / "log.csv"
    p.write_text(HEAD + "\n")
    assert lc.main([str(p), "--out", str(p)]) == 1 and "Refusing" in capsys.readouterr().out
    assert lc.main([str(tmp_path / "none.csv")]) == 1 and "No log" in capsys.readouterr().out
