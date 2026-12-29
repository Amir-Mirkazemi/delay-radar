import json

from delay_radar import board_diff as bd


def board(stamp, **pcts):
    levels = lambda p: "Low" if p < 15 else "Moderate" if p < 30 else "High"  # noqa: E731
    return {"generated_at_utc": stamp, "hubs": [{"hub": h, "pct": p, "level": levels(p)} for h, p in pcts.items()]}


def test_a_band_change_or_a_move_of_three_points_is_reported_and_small_noise_is_not():
    old = board("2026-12-28 05:00", ATL=10, SEA=20, LAS=40, DFW=22)
    new = board("2026-12-28 05:30", ATL=16, SEA=22, LAS=44, DFW=25)
    rows = {r["hub"]: r for r in bd.changes(old, new)}
    assert set(rows) == {"ATL", "LAS", "DFW"}                      # SEA moved 2 points inside its band
    assert rows["ATL"]["band"] and not rows["LAS"]["band"] and rows["DFW"]["moved"] == 3


def test_a_one_point_move_that_crosses_a_band_edge_still_counts():
    rows = bd.changes(board("a", ATL=14), board("b", ATL=15))
    assert len(rows) == 1 and rows[0]["band"] and rows[0]["moved"] == 1


def test_hubs_that_appear_or_vanish_are_named():
    rows = bd.changes(board("a", ATL=10), board("b", SEA=10))
    assert [bd.describe(r) for r in rows] == ["ATL: no longer on the board (was 10%)",
                                              "SEA: new on the board at 10% (Low)"]


def test_render_says_so_when_nothing_moved():
    out = bd.render(board("2026-12-28 05:00", ATL=10), board("2026-12-28 05:30", ATL=11))
    assert out.splitlines() == ["Board 2026-12-28 05:00 to 2026-12-28 05:30 UTC", "No hub moved a band or by 3 points."]


def test_main_reads_two_files_and_checks_its_arguments(tmp_path, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(board("x", ATL=10)))
    b.write_text(json.dumps(board("y", ATL=20)))
    assert bd.main([str(a), str(b)]) == 0
    assert "ATL: 10% to 20% (+10 points, Low to Moderate)" in capsys.readouterr().out
    assert bd.main([str(a)]) == 2
    assert bd.main([str(a), str(tmp_path / "missing")]) == 1


def test_json_option_prints_the_same_changes_as_data(tmp_path, capsys):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps(board("x", ATL=10, SEA=20)))
    b.write_text(json.dumps(board("y", ATL=20, SEA=21)))
    assert bd.main([str(a), str(b), "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["from"] == "x" and doc["to"] == "y"
    assert [c["hub"] for c in doc["changes"]] == ["ATL"] and doc["changes"][0]["band"] is True
    assert bd.main([str(a), "--json"]) == 2


def test_swapping_the_boards_reports_the_same_hubs_with_the_moves_reversed():
    import random
    rnd = random.Random(11)
    for _ in range(100):
        hubs = ["ATL", "DFW", "IAH", "LAS", "SEA"]
        old = board("a", **{h: rnd.randrange(0, 60) for h in hubs})
        new = board("b", **{h: rnd.randrange(0, 60) for h in hubs})
        forward, back = bd.changes(old, new), bd.changes(new, old)
        assert [r["hub"] for r in forward] == [r["hub"] for r in back]
        assert [r["moved"] for r in forward] == [-r["moved"] for r in back]
        assert [r["band"] for r in forward] == [r["band"] for r in back]


def test_a_board_compared_with_itself_has_no_changes():
    same = board("a", ATL=10, SEA=50)
    assert bd.changes(same, same) == []


def test_the_render_adds_a_line_when_the_number_of_hubs_in_each_band_changed():
    old = board("a", ATL=10, SEA=20, LAS=40)
    new = board("b", ATL=20, SEA=20, LAS=45)
    assert bd.band_counts(old) == {"Low": 1, "Moderate": 1, "High": 1}
    assert bd.render(old, new).splitlines()[-1] == "Hubs by band: 1 High, 1 Moderate, 1 Low to 1 High, 2 Moderate, 0 Low"
    same_bands = bd.render(board("a", ATL=10, SEA=20), board("b", ATL=12, SEA=21))
    assert "Hubs by band" not in same_bands
    assert "Hubs by band" not in bd.render({}, new)                       # nothing to compare with


def test_band_counts_always_has_the_three_bands_in_order_and_adds_up():
    from delay_radar import board_diff as bd
    assert list(bd.band_counts({})) == ["Low", "Moderate", "High"] and sum(bd.band_counts({}).values()) == 0
    board = {"hubs": [{"level": "High"}, {"level": "Low"}, {"level": "High"}]}
    assert bd.band_counts(board) == {"Low": 1, "Moderate": 0, "High": 2}
