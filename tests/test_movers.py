from delay_radar import movers as mv


def row(hub, airline, dep, arr, d_change, a_change):
    return {"hub": hub, "airline": airline, "departure": {"pct": dep, "level": "Moderate"},
            "arrival": {"pct": arr, "level": "Low"}, "change_3h": {"departure": d_change, "arrival": a_change}}


DATA = {"board": [row("ATL", "Delta", 20, 12, 8, -3), row("SEA", "Alaska", 25, 10, -9, 0),
                  row("LAS", "Spirit", 31, 14, 8, 2), row("DFW", "American", 16, 11, 0, -1)]}


def test_rows_skip_readings_that_did_not_move():
    got = {(r["hub"], r["direction"]) for r in mv.rows(DATA)}
    assert ("SEA", "arrival") not in got and ("DFW", "departure") not in got and ("ATL", "arrival") in got


def test_biggest_rises_and_falls_come_first_and_ties_go_by_name():
    found = mv.movers(DATA, n=2)
    assert [(r["hub"], r["change"]) for r in found["rising"]] == [("ATL", 8), ("LAS", 8)]      # a tie: ATL before LAS
    assert [(r["hub"], r["change"]) for r in found["falling"]] == [("SEA", -9), ("ATL", -3)]
    assert len(mv.movers(DATA, n=10)["rising"]) == 3


def test_rendering_names_each_move_and_handles_a_quiet_board():
    text = mv.render(DATA, n=1)
    assert "Rising:\n  Delta at ATL, departures: +8 points in 3 hours, now 20% (Moderate)" in text
    assert "Falling:\n  Alaska at SEA, departures: -9 points" in text
    assert mv.render({"board": []}) == "Nothing moved in the last 3 hours."
    assert mv.render({}) == "Nothing moved in the last 3 hours."


def test_main_prints_and_reports_a_bad_site(capsys):
    assert mv.main([], get=lambda s, n: DATA) == 0
    assert "Rising:" in capsys.readouterr().out

    def broken(site, name):
        raise OSError("down")
    assert mv.main(["x"], get=broken) == 1
    assert "Could not read data.json from x: OSError" in capsys.readouterr().err


def test_n_option_sets_how_many_and_bad_options_exit_2(capsys):
    assert mv.split_args([]) == (mv.status.SITE, 3)
    assert mv.split_args(["somewhere", "--n", "5"]) == ("somewhere", 5)
    assert mv.main(["--n", "1"], get=lambda s, n: DATA) == 0
    out = capsys.readouterr().out
    assert out.count("points in 3 hours") == 2                    # one rise and one fall
    for bad in (["--n"], ["--n", "0"], ["--n", "11"], ["--n", "x"], ["a", "b"]):
        assert mv.main(bad, get=lambda s, n: DATA) == 2
    assert "Usage: python -m delay_radar.movers" in capsys.readouterr().err


def test_on_many_random_boards_rises_are_positive_falls_negative_and_both_are_sorted():
    import random
    rnd = random.Random(5)
    for _ in range(150):
        board = {"board": [row(h, "X", rnd.randrange(100), rnd.randrange(100), rnd.randrange(-20, 21), rnd.randrange(-20, 21))
                           for h in ("ATL", "DFW", "IAH", "LAS", "SEA")]}
        n = rnd.randrange(1, 11)
        found = mv.movers(board, n)
        assert len(found["rising"]) <= n and len(found["falling"]) <= n
        assert all(r["change"] > 0 for r in found["rising"]) and all(r["change"] < 0 for r in found["falling"])
        assert [r["change"] for r in found["rising"]] == sorted((r["change"] for r in found["rising"]), reverse=True)
        assert [r["change"] for r in found["falling"]] == sorted(r["change"] for r in found["falling"])
        assert mv.movers(board, n) == found                          # the same board always ranks the same way


def test_describe_reads_as_one_plain_line_with_a_signed_change():
    line = mv.describe({"airline": "Delta", "hub": "ATL", "direction": "departure", "change": -7, "pct": 12.4, "level": "Low"})
    assert line == "Delta at ATL, departures: -7 points in 3 hours, now 12% (Low)"


def test_render_says_so_when_nothing_moved():
    assert mv.render({"board": []}) == "Nothing moved in the last 3 hours."
