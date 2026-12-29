import json

from delay_radar import digest as dg

DATA = {
    "generated_at_utc": "2026-12-22 18:07",
    "outlook": "Seattle is in the high band right now. The other 1 hub is Moderate or Low.",
    "hubs": [{"hub": "ATL", "city": "Atlanta", "pct": 21, "level": "Moderate"},
             {"hub": "SEA", "city": "Seattle", "pct": 34, "level": "High"}],
    "usual": [{"hub": "SEA", "word": "higher than usual"}],
    "week": [{"hub": "ATL", "mean_pct": 11}],
    "highest": {"hub": "SEA", "airline": "Alaska", "direction": "departure", "pct": 34, "level": "High"},
    "network": {"calmest": {"hub": "ATL", "airline": "Delta", "direction": "arrival", "pct": 9, "level": "Low"}},
}


def test_the_digest_has_the_outlook_a_line_per_hub_and_the_extremes():
    out = dg.digest(DATA).splitlines()
    assert out[0] == "Delay Radar, 2026-12-22 18:07 UTC"
    assert out[1].startswith("Seattle is in the high band")
    assert out[3].split() == ["Hub", "Now", "Band", "In", "band", "for", "Compared", "with", "usual", "7-day", "average"]
    assert out[4].split() == ["ATL", "21%", "Moderate", "-", "-", "11%"]
    assert out[5].split() == ["SEA", "34%", "High", "-", "higher", "than", "usual", "-"]
    assert "Highest: Alaska at SEA, departures, 34% (High)" in out
    assert "Calmest: Delta at ATL, arrivals, 9% (Low)" in out


def test_the_table_columns_line_up():
    rows = dg.digest(DATA).splitlines()[3:6]
    assert len({r.index(word) for r, word in zip(rows, ["Band", "Moderate", "High"])}) == 1
    assert len({r.index(word) for r, word in zip(rows, ["In band", "-", "-"])}) == 1
    start = rows[0].index("Compared")
    assert rows[2].index("higher") == start and rows[1][start] == "-"


def test_a_build_with_nothing_scored_says_so_without_a_table():
    out = dg.digest({"generated_at_utc": "2026-12-22 18:07", "hubs": [], "highest": None, "outlook": None})
    assert "No hub could be scored" in out and "Hub " not in out


def test_main_prints_the_digest_or_fails_clearly(capsys):
    assert dg.main(["somewhere"], get=lambda site, name: json.loads(json.dumps(DATA))) == 0
    assert "Delay Radar, 2026-12-22 18:07 UTC" in capsys.readouterr().out

    def boom(site, name):
        raise OSError("down")
    assert dg.main(["somewhere"], get=boom) == 1
    assert "Could not read data.json from somewhere: OSError" in capsys.readouterr().err


def test_the_digest_names_the_biggest_rise_and_fall_when_something_moved():
    board = {"board": [
        {"hub": "SEA", "airline": "Alaska", "departure": {"pct": 34, "level": "High"},
         "arrival": {"pct": 20, "level": "Moderate"}, "change_3h": {"departure": 7, "arrival": -4}}]}
    out = dg.digest({**DATA, **board})
    assert "Biggest rise: Alaska at SEA, departures: +7 points in 3 hours, now 34% (High)" in out
    assert "Biggest fall: Alaska at SEA, arrivals: -4 points in 3 hours, now 20% (Moderate)" in out
    assert "Biggest" not in dg.digest(DATA)                      # no board rows, so no moves to name


def test_the_table_has_an_in_band_for_column_from_the_streaks():
    streaks = [{"hub": "SEA", "level": "High", "pct": 34, "since_utc": "2026-12-22 12:00", "hours": 6.5}]
    out = dg.digest({**DATA, "streaks": streaks}).splitlines()
    header = next(ln for ln in out if ln.startswith("Hub"))
    assert "In band for" in header
    sea = next(ln for ln in out if ln.startswith("SEA"))
    atl = next(ln for ln in out if ln.startswith("ATL"))
    assert "6.5 h" in sea and "6.5 h" not in atl
    assert header.index("In band for") == sea.index("6.5 h")                 # the column lines up
