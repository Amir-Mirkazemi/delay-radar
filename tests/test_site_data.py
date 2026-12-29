import pandas as pd

from delay_radar import site_data as sd

AIRLINES = [{"name": "Delta", "hub": "ATL"}, {"name": "Alaska", "hub": "SEA"}]


def scored():
    rows = []
    for hub, name, dep, arr, hour, faa in [("ATL", "Delta", 0.123, 0.127, 13, False),
                                           ("SEA", "Alaska", 0.341, 0.239, 10, True)]:
        rows += [{"hub": hub, "airline": name, "direction": "departure", "local_hour": hour,
                  "risk": dep, "faa_program": faa},
                 {"hub": hub, "airline": name, "direction": "arrival", "local_hour": hour,
                  "risk": arr, "faa_program": faa}]
    return pd.DataFrame(rows)


LIVE = {"auc": 0.7254, "accuracy": 0.747, "accuracy_always_on_time": 0.727, "n_test": 219927,
        "reliability": [{"predicted": 0.104, "observed": 0.094, "n": 43983},
                        {"predicted": 0.524, "observed": 0.521, "n": 44008}]}
PIPE = {"data_to": "2026-08-31", "rows": 3633248,
        "metrics": {"arrivals_after_takeoff": {"accuracy": 0.947, "baseline_always_on_time": 0.72,
                                               "baseline_simple_rule": 0.909},
                    "departures_before_departure": {"accuracy": 0.846, "baseline_always_on_time": 0.72,
                                                    "baseline_simple_rule": 0.703}}}


def test_levels_use_the_documented_bands():
    assert [sd.level(x) for x in (0.0, 0.149, 0.15, 0.299, 0.30, 0.9)] == \
        ["Low", "Low", "Moderate", "Moderate", "High", "High"]


def test_board_keeps_config_order_and_rounds_percentages():
    b = sd.board(scored(), AIRLINES)
    assert [r["hub"] for r in b] == ["ATL", "SEA"]
    assert b[0]["departure"] == {"pct": 12, "level": "Low"}
    assert b[1]["departure"] == {"pct": 34, "level": "High"}
    assert b[1]["faa_program"] is True and b[0]["local_hour"] == 13


def test_airline_without_scores_is_skipped_not_an_error():
    assert [r["hub"] for r in sd.board(scored()[scored().hub == "ATL"], AIRLINES)] == ["ATL"]


def test_calibration_rounds_to_whole_percent():
    assert sd.calibration(LIVE)[0] == {"predicted": 10, "observed": 9, "n": 43983}


def test_per_flight_numbers_and_missing_baseline():
    p = sd.per_flight(PIPE)
    assert p["arrivals_after_takeoff"] == {"accuracy": 94.7, "always_on_time": 72.0, "simple_rule": 90.9}
    PIPE2 = {**PIPE, "metrics": {**PIPE["metrics"], "departures_before_departure":
             {"accuracy": 0.8, "baseline_always_on_time": 0.7, "baseline_simple_rule": None}}}
    assert sd.per_flight(PIPE2)["departures_before_departure"]["simple_rule"] is None
    assert sd.per_flight(None) is None


def test_assemble_has_every_section():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")
    assert set(d) == {"schema_version", "generated_at_utc", "board", "highest", "bands", "missing", "live_model", "network", "hubs", "conditions", "day_strip",
                    "scenarios", "sensitivity", "usual", "week", "streaks", "calibration", "calibration_gap", "per_flight", "outlook"}
    assert d["live_model"]["auc"] == 0.725


def test_tested_accuracy_keeps_one_decimal_to_match_the_readme():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    assert d["per_flight"]["departures_before_departure"]["accuracy"] == 84.6
    assert d["live_model"]["accuracy"] == 74.7


def test_airlines_without_scores_are_listed_as_missing():
    d = sd.assemble(scored()[scored().hub == "ATL"], AIRLINES, LIVE, PIPE, "t")
    assert d["missing"] == ["Alaska (SEA)"]
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")["missing"] == []


def test_highest_picks_the_riskiest_hub_and_direction():
    h = sd.highest(sd.board(scored(), AIRLINES))
    assert h == {"hub": "SEA", "airline": "Alaska", "direction": "departure", "pct": 34, "level": "High"}


def test_highest_is_none_for_an_empty_board_and_first_wins_a_tie():
    assert sd.highest([]) is None
    row = {"hub": "A", "airline": "X", "departure": {"pct": 20, "level": "Moderate"},
           "arrival": {"pct": 20, "level": "Moderate"}}
    assert sd.highest([row, dict(row, hub="B")])["hub"] == "A"
    assert sd.highest([row])["direction"] == "departure"


def test_assemble_includes_highest():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    assert d["highest"]["hub"] == "SEA"


def test_bands_published_in_the_data_match_the_level_function():
    b = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")["bands"]
    assert b == {"low_below": 15, "high_from": 30}
    assert sd.level(b["low_below"] / 100) == "Moderate" and sd.level(b["high_from"] / 100) == "High"


def test_data_json_shape_is_the_documented_contract():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:05")
    assert d["schema_version"] == 1
    row = d["board"][0]
    assert set(row) == {"hub", "airline", "local_hour", "faa_program", "departure", "arrival", "trend",
                        "change_3h"}
    assert set(row["trend"]) == {"departure", "arrival"}
    assert set(row["departure"]) == {"pct", "level"}
    assert set(d["highest"]) == {"hub", "airline", "direction", "pct", "level"}
    assert set(d["live_model"]) == {"auc", "accuracy", "always_on_time", "n_test"}
    assert set(d["calibration"][0]) == {"predicted", "observed", "n"}
    import json
    assert json.loads(json.dumps(d)) == d          # plain JSON types only


def test_summary_markdown_has_one_row_per_airline():
    md = sd.summary_markdown(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:05"))
    assert "built 2026-12-08 18:05 UTC" in md
    assert "| ATL | Delta | 12% Low | 13% Low | no |" in md
    assert "| SEA | Alaska | 34% High | 24% Moderate | yes |" in md
    assert "No weather report" not in md


def test_summary_markdown_names_hubs_without_weather():
    d = sd.assemble(scored()[scored().hub == "ATL"], AIRLINES, LIVE, PIPE, "t")
    assert "No weather report for: Alaska (SEA)" in sd.summary_markdown(d)


def test_board_csv_has_one_row_per_airline_hub_and_direction():
    import csv
    import io
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-09 18:00")
    rows = list(csv.DictReader(io.StringIO(sd.board_csv(data))))
    assert list(rows[0]) == sd.CSV_COLUMNS
    assert len(rows) == 4
    sea_dep = next(r for r in rows if r["hub"] == "SEA" and r["direction"] == "departure")
    assert sea_dep["risk_pct"] == "34" and sea_dep["level"] == "High" and sea_dep["faa_program"] == "true"
    assert {r["generated_at_utc"] for r in rows} == {"2026-12-09 18:00"}


def test_board_csv_matches_data_json_numbers():
    import csv
    import io
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-09 18:00")
    rows = list(csv.DictReader(io.StringIO(sd.board_csv(data))))
    for r in data["board"]:
        for d in ("departure", "arrival"):
            match = [x for x in rows if x["hub"] == r["hub"] and x["direction"] == d]
            assert int(match[0]["risk_pct"]) == r[d]["pct"]


def test_badge_names_the_riskiest_reading_and_colors_it_by_level():
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-09 18:00")
    b = sd.badge(data)
    assert b == {"schemaVersion": 1, "label": "highest risk now",
                 "message": "Alaska SEA departures 34%", "color": "red"}


def test_badge_says_no_data_when_nothing_was_scored():
    b = sd.badge({"highest": None})
    assert b["message"] == "no data" and b["color"] == "lightgrey" and b["schemaVersion"] == 1


def test_badge_color_follows_the_documented_bands():
    for pct, color in ((10, "brightgreen"), (20, "yellow"), (40, "red")):
        h = {"airline": "Delta", "hub": "ATL", "direction": "arrival", "pct": pct, "level": sd.level(pct / 100)}
        assert sd.badge({"highest": h})["color"] == color


def history_for(hub="ATL", airline="Delta"):
    from delay_radar import history as h
    t = h.utc(2026, 12, 12, 12)
    return {(hub, airline, "departure"): [(t, 10), (t.replace(minute=30), 12), (t.replace(hour=13), 14)],
            (hub, airline, "arrival"): [(t, 20)]}


def test_rows_have_empty_trends_when_there_is_no_history():
    b = sd.board(scored(), AIRLINES)
    assert b[0]["trend"] == {"departure": [], "arrival": []}


def test_trend_lists_the_percentages_oldest_first_for_the_matching_row():
    b = sd.board(scored(), AIRLINES, history_for())
    assert b[0]["trend"] == {"departure": [10, 12, 14], "arrival": [20]}
    assert b[1]["trend"] == {"departure": [], "arrival": []}     # SEA has no history in this fixture


def test_trend_keeps_only_the_newest_48_readings():
    from delay_radar import history as h
    t0 = h.utc(2026, 12, 12)
    many = {("ATL", "Delta", "departure"): [(t0, i) for i in range(100)]}
    assert sd.trend(many, "ATL", "Delta", "departure") == list(range(52, 100))


def test_trend_is_plain_json_inside_assemble():
    import json
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", history_for())
    assert json.loads(json.dumps(d)) == d
    assert d["board"][0]["trend"]["departure"] == [10, 12, 14]


def _series(pcts, step_min=30):
    from datetime import timedelta
    from delay_radar import history as h
    start = h.utc(2026, 12, 12, 6)
    return [(start + timedelta(minutes=step_min * i), p) for i, p in enumerate(pcts)]


def test_change_3h_compares_with_the_reading_three_hours_before_the_newest():
    pts = _series([10, 11, 12, 13, 14, 15, 16, 20])       # newest 20 is at 09:30; 3 h earlier is 06:30 -> 11
    hist = {("ATL", "Delta", "departure"): pts}
    assert sd.change_3h(hist, "ATL", "Delta", "departure", 20) == 9


def test_change_3h_is_negative_when_risk_fell():
    hist = {("ATL", "Delta", "departure"): _series([30, 28, 26, 24, 22, 20, 18])}
    assert sd.change_3h(hist, "ATL", "Delta", "departure", 18) == -12


def test_change_3h_is_none_without_a_reading_close_to_three_hours_ago():
    hist = {("ATL", "Delta", "departure"): _series([10, 12, 14])}          # only one hour of history
    assert sd.change_3h(hist, "ATL", "Delta", "departure", 14) is None
    assert sd.change_3h({}, "ATL", "Delta", "departure", 14) is None
    assert sd.change_3h(None, "ATL", "Delta", "departure", 14) is None


def test_change_3h_ignores_a_reading_that_is_too_far_from_the_target():
    pts = _series([10, 11], step_min=30) + _series([12], step_min=30)[:0]
    from delay_radar import history as h
    far = [(h.utc(2026, 12, 12, 6), 10), (h.utc(2026, 12, 12, 10), 20)]    # 4 h gap: nearest is 1 h off target
    assert sd.change_3h({("ATL", "Delta", "departure"): far}, "ATL", "Delta", "departure", 20) is None
    assert pts  # helper still builds


def test_board_rows_carry_change_3h_for_both_directions():
    b = sd.board(scored(), AIRLINES)
    assert b[0]["change_3h"] == {"departure": None, "arrival": None}
    hist = {("ATL", "Delta", d): _series([5, 6, 7, 8, 9, 10, 11]) for d in ("departure", "arrival")}
    b = sd.board(scored(), AIRLINES, hist)
    for d in ("departure", "arrival"):
        assert b[0]["change_3h"][d] == b[0][d]["pct"] - 5


def _hourly(hub, airline, values, direction="departure", end=(2026, 12, 12, 20, 15)):
    """One reading per hour ending at `end`; values oldest first."""
    from datetime import timedelta
    from delay_radar import history as h
    last = h.utc(*end)
    return {(hub, airline, direction): [(last - timedelta(hours=len(values) - 1 - i), v)
                                        for i, v in enumerate(values)]}


def test_day_strip_is_empty_without_history():
    assert sd.day_strip(None, AIRLINES) == [] and sd.day_strip({}, AIRLINES) == []


def test_day_strip_has_24_hour_cells_ending_at_the_newest_hour():
    strip = sd.day_strip(_hourly("ATL", "Delta", [10, 20, 35]), AIRLINES)
    assert len(strip) == 1 and strip[0]["hub"] == "ATL"
    hours = strip[0]["hours"]
    assert len(hours) == 24
    assert hours[-1] == {"start_utc": "2026-12-12T20:00Z", "pct": 35, "level": "High"}
    assert hours[-2]["pct"] == 20 and hours[-2]["level"] == "Moderate"
    assert hours[-3]["pct"] == 10 and hours[-3]["level"] == "Low"
    assert hours[0]["start_utc"] == "2026-12-11T21:00Z"


def test_day_strip_marks_hours_without_readings_as_gaps():
    hours = sd.day_strip(_hourly("ATL", "Delta", [10, 20, 35]), AIRLINES)[0]["hours"]
    assert all(h["pct"] is None and h["level"] is None for h in hours[:21])


def test_day_strip_takes_the_worst_reading_of_either_direction_in_each_hour():
    hist = _hourly("ATL", "Delta", [10, 12], "departure")
    hist.update(_hourly("ATL", "Delta", [14, 9], "arrival"))
    hours = sd.day_strip(hist, AIRLINES)[0]["hours"]
    assert [h["pct"] for h in hours[-2:]] == [14, 12]


def test_day_strip_takes_the_worst_reading_within_an_hour():
    from delay_radar import history as h
    hist = {("ATL", "Delta", "departure"): [(h.utc(2026, 12, 12, 20, 7), 8), (h.utc(2026, 12, 12, 20, 37), 31)]}
    assert sd.day_strip(hist, AIRLINES)[0]["hours"][-1]["pct"] == 31


def test_day_strip_skips_hubs_that_have_no_readings_and_keeps_config_order():
    hist = _hourly("SEA", "Alaska", [5])
    hist.update(_hourly("ATL", "Delta", [6]))
    strip = sd.day_strip(hist, AIRLINES)
    assert [s["hub"] for s in strip] == [a["hub"] for a in AIRLINES if a["hub"] in ("ATL", "SEA")]


def test_assemble_includes_day_strip_and_it_is_empty_by_default():
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x")["day_strip"] == []
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x", _hourly("ATL", "Delta", [10, 12]))
    assert d["day_strip"][0]["hours"][-1]["pct"] == 12


def test_history_doc_lists_each_series_with_iso_times_oldest_first():
    doc = sd.history_doc(history_for(), "2026-12-12 13:05")
    assert doc["schema_version"] == 1 and doc["generated_at_utc"] == "2026-12-12 13:05" and doc["hours"] == 24
    dep = next(s for s in doc["series"] if s["direction"] == "departure")
    assert (dep["hub"], dep["airline"]) == ("ATL", "Delta")
    assert dep["readings"] == [{"time_utc": "2026-12-12T12:00:00Z", "risk_pct": 10},
                               {"time_utc": "2026-12-12T12:30:00Z", "risk_pct": 12},
                               {"time_utc": "2026-12-12T13:00:00Z", "risk_pct": 14}]


def test_history_doc_is_sorted_so_the_file_is_stable_between_builds():
    hist = {**_hourly("SEA", "Alaska", [5, 6]), **_hourly("ATL", "Delta", [7]),
            **_hourly("ATL", "Delta", [8], "arrival")}
    keys = [(s["hub"], s["direction"]) for s in sd.history_doc(hist, "t")["series"]]
    assert keys == [("ATL", "arrival"), ("ATL", "departure"), ("SEA", "departure")]


def test_history_doc_is_valid_json_and_empty_without_history():
    import json
    assert sd.history_doc(None, "t")["series"] == [] and sd.history_doc({}, "t")["series"] == []
    assert json.loads(json.dumps(sd.history_doc(history_for(), "t")))["series"]


def test_history_doc_skips_empty_series():
    assert sd.history_doc({("ATL", "Delta", "departure"): []}, "t")["series"] == []


def test_a_reading_that_rounds_to_a_band_edge_gets_that_band_so_the_label_matches_the_legend():
    one = lambda risk: pd.DataFrame([{"hub": "ATL", "airline": "Delta", "direction": d, "local_hour": 9,
                                      "risk": risk, "faa_program": False} for d in ("departure", "arrival")])
    at = lambda risk: sd.board(one(risk), AIRLINES)[0]["departure"]
    assert at(0.1499) == {"pct": 15, "level": "Moderate"}      # shows as 15%, legend says Moderate from 15%
    assert at(0.1449) == {"pct": 14, "level": "Low"}
    assert at(0.2999) == {"pct": 30, "level": "High"}          # shows as 30%, legend says High from 30%
    assert at(0.2949) == {"pct": 29, "level": "Moderate"}


def with_weather(df, **overrides):
    w = {"temp_f": 71.6, "vis_mi": 10.0, "wind_kt": 8.0, "gust_kt": 0.0, "ceiling_ft": 30000.0, "thunder": 0}
    w.update(overrides)
    out = df.copy()
    for k, v in w.items():
        out[k] = v
    return out


def test_conditions_describe_each_hub_in_words():
    c = sd.conditions(with_weather(scored()))
    assert set(c) == {"ATL", "SEA"}
    atl = c["ATL"]
    assert atl["category"] == "VFR" and atl["category_words"] == "Clear flying weather"
    assert atl["summary"] == "Wind 8 kt, visibility 10 mi, clear skies, 72 F" and atl["watch"] == []
    assert atl["thunder"] == 0 and atl["vis_mi"] == 10.0


def test_conditions_flag_a_storm_for_the_hub_it_is_at():
    df = with_weather(scored())
    df.loc[df["hub"] == "SEA", ["thunder", "ceiling_ft", "vis_mi"]] = [1, 600, 2.0]
    c = sd.conditions(df)
    assert c["SEA"]["category"] == "IFR" and c["SEA"]["watch"][0] == "Thunderstorms in the area"
    assert c["ATL"]["watch"] == []


def test_conditions_are_empty_without_weather_columns_or_rows():
    assert sd.conditions(scored()) == {} and sd.conditions(scored().iloc[0:0]) == {}


def test_conditions_skip_a_hub_with_no_weather_values_and_turn_nan_into_none():
    df = with_weather(scored())
    df.loc[df["hub"] == "SEA", sd.WEATHER_COLS] = float("nan")
    assert set(sd.conditions(df)) == {"ATL"}
    df.loc[df["hub"] == "ATL", "vis_mi"] = float("nan")
    atl = sd.conditions(df)["ATL"]
    assert atl["vis_mi"] is None and "visibility" not in atl["summary"]


def test_conditions_survive_a_json_round_trip():
    import json
    c = sd.conditions(with_weather(scored()))
    assert json.loads(json.dumps(c)) == c


def test_network_summarizes_every_hub_and_direction():
    n = sd.network(sd.board(scored(), AIRLINES))
    assert n["readings"] == 4 and n["average_pct"] == 21
    assert n["counts"] == {"Low": 2, "Moderate": 1, "High": 1}
    assert n["level"] == "Moderate"
    assert n["calmest"] == {"hub": "ATL", "airline": "Delta", "direction": "departure", "pct": 12, "level": "Low"}


def test_network_level_uses_the_rounded_average_like_the_cells_do():
    rows = [{"hub": "A", "airline": "A", "departure": {"pct": 14, "level": "Low"},
             "arrival": {"pct": 15, "level": "Moderate"}}]          # average 14.5 -> 15 -> Moderate
    n = sd.network(rows)
    assert n["average_pct"] == 15 and n["level"] == "Moderate"


def test_network_is_none_without_rows_and_lowest_breaks_ties_by_order():
    assert sd.network([]) is None and sd.lowest([]) is None
    row = lambda h: {"hub": h, "airline": h, "departure": {"pct": 9, "level": "Low"},
                     "arrival": {"pct": 9, "level": "Low"}}
    assert sd.lowest([row("ATL"), row("SEA")])["hub"] == "ATL"


def test_assemble_includes_the_network_summary():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x")
    assert d["network"]["average_pct"] == 21 and d["network"]["counts"]["High"] == 1
    assert sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "x")["network"] is None


def test_network_trend_averages_all_series_at_each_logged_moment():
    from delay_radar import history as h
    t0, t1 = h.utc(2026, 12, 12, 12), h.utc(2026, 12, 12, 12, 30)
    hist = {("ATL", "Delta", "departure"): [(t0, 10), (t1, 20)],
            ("SEA", "Alaska", "arrival"): [(t0, 20), (t1, 30)]}
    assert sd.network_trend(hist) == [15, 25]


def test_network_trend_counts_a_moment_with_only_some_hubs_and_stays_sorted():
    from delay_radar import history as h
    t0, t1 = h.utc(2026, 12, 12, 12), h.utc(2026, 12, 12, 12, 30)
    hist = {("ATL", "Delta", "departure"): [(t1, 40), (t0, 10)], ("SEA", "Alaska", "arrival"): [(t0, 11)]}
    assert sd.network_trend(hist) == [11, 40]          # 10.5 rounds half up


def test_network_trend_is_capped_and_empty_without_history():
    from datetime import timedelta
    from delay_radar import history as h
    assert sd.network_trend(None) == [] and sd.network_trend({}) == []
    t = h.utc(2026, 12, 12)
    many = {("ATL", "Delta", "departure"): [(t + timedelta(minutes=i), i % 50) for i in range(200)]}
    assert len(sd.network_trend(many)) == sd.TREND_MAX_POINTS


def test_the_network_summary_carries_its_trend():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x", history_for())
    assert d["network"]["trend"] == [15, 12, 14]       # (10+20)/2, then 12, then 14
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x")["network"]["trend"] == []


AIRPORTS = {"ATL": {"city": "Atlanta", "lat": 33.64, "lon": -84.43},
            "DFW": {"city": "Dallas", "lat": 32.9, "lon": -97.04},
            "SEA": {"city": "Seattle", "lat": 47.45, "lon": -122.31}}


def test_hub_summary_gives_each_scored_hub_its_worst_reading_in_config_order():
    rows = sd.board(scored(), AIRLINES)
    out = sd.hub_summary(rows, AIRPORTS)
    assert [h["hub"] for h in out] == ["ATL", "SEA"]                 # DFW has no reading, so it is skipped
    sea = out[1]
    assert (sea["city"], sea["pct"], sea["level"], sea["faa_program"]) == ("Seattle", 34, "High", True)
    assert out[0]["pct"] == 13 and out[0]["level"] == "Low" and out[0]["faa_program"] is False
    assert out[0]["airlines"] == ["Delta"] and out[0]["lat"] == 33.64


def test_hub_summary_is_empty_without_airports_or_rows():
    rows = sd.board(scored(), AIRLINES)
    assert sd.hub_summary(rows, None) == [] and sd.hub_summary(rows, {}) == [] and sd.hub_summary([], AIRPORTS) == []


def test_assemble_passes_the_airports_through_to_the_hub_summary():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x", None, AIRPORTS)
    assert [h["hub"] for h in d["hubs"]] == ["ATL", "SEA"]
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "x")["hubs"] == []


def test_status_summarizes_a_good_build():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-14 20:07", history_for(), AIRPORTS)
    s = sd.status(d)
    assert s["ok"] is True and s["generated_at_utc"] == "2026-12-14 20:07"
    assert (s["level"], s["average_pct"], s["hubs_scored"], s["readings"]) == ("Moderate", 21, 2, 4)
    assert s["history_points"] == 3 and s["missing"] == []


def test_status_is_not_ok_when_nothing_was_scored_and_never_crashes():
    d = sd.assemble(scored().iloc[0:0], AIRLINES, LIVE, PIPE, "t")
    s = sd.status(d)
    assert s["ok"] is False and s["level"] is None and s["readings"] == 0 and s["hubs_scored"] == 0
    assert len(s["missing"]) == len(AIRLINES)


def test_status_counts_hubs_from_the_board_when_no_airports_are_configured():
    assert sd.status(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t"))["hubs_scored"] == 2


def test_status_is_small_json():
    import json
    raw = json.dumps(sd.status(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")))
    assert len(raw) < 500 and json.loads(raw)["schema_version"] == 1


def test_scenarios_are_passed_through_and_default_to_empty():
    case = [{"hub": "ATL", "now_pct": 12, "now_level": "Low", "cases": []}]
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t", None, None, case)["scenarios"] == case
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")["scenarios"] == []


def test_status_lists_why_hubs_were_skipped_sorted_by_hub():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    s = sd.status(d, {"SEA": ["report is 5.0 hours old"], "DFW": ["temp_f is 999, outside -80 to 135"]})
    assert list(s["skipped"]) == ["DFW", "SEA"] and s["skipped"]["SEA"] == ["report is 5.0 hours old"]
    assert sd.status(d)["skipped"] == {}


def test_conditions_say_when_the_weather_report_was_made():
    frame = scored()
    for col, val in {"temp_f": 50.0, "vis_mi": 10.0, "wind_kt": 5.0, "gust_kt": 0.0,
                     "ceiling_ft": 30000.0, "thunder": 0}.items():
        frame[col] = val
    assert sd.conditions(frame)["ATL"]["observed_utc"] is None          # no time column: unknown, not an error
    frame["obs_utc"] = "2026-12-16T19:53:00Z"
    assert sd.conditions(frame)["ATL"]["observed_utc"] == "2026-12-16T19:53:00Z"
    frame["obs_utc"] = None
    assert sd.conditions(frame)["ATL"]["observed_utc"] is None


def test_status_carries_the_build_commit_when_given():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    assert sd.status(d, commit="abc1234")["build"] == {"commit": "abc1234"}
    assert sd.status(d)["build"] == {"commit": None} and sd.status(d, commit="")["build"] == {"commit": None}


def test_calibration_gap_is_the_flight_weighted_average_miss_in_points():
    assert sd.calibration_gap([{"predicted": 0.10, "observed": 0.09, "n": 100},
                               {"predicted": 0.50, "observed": 0.50, "n": 100}]) == 0.5
    heavy = [{"predicted": 0.10, "observed": 0.20, "n": 900}, {"predicted": 0.50, "observed": 0.50, "n": 100}]
    assert sd.calibration_gap(heavy) == 9.0
    assert sd.calibration_gap([]) is None and sd.calibration_gap([{"predicted": 0.1, "observed": 0.1, "n": 0}]) is None


def test_assemble_includes_the_calibration_gap():
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")
    assert d["calibration_gap"] in (0.6, 0.7)      # 0.65, rounded to one place
    assert sd.assemble(scored(), AIRLINES, {**LIVE, "reliability": []}, PIPE, "t")["calibration_gap"] is None


def test_hub_docs_one_file_per_hub_with_only_that_hubs_rows():
    from delay_radar import contracts
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z",
                       airports={"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4},
                                 "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}},
                       usual=[{"hub": "ATL", "now_pct": 20, "usual_pct": 12, "days": 4, "change": 8,
                               "word": "higher than usual"}])
    docs = sd.hub_docs(data, {"series": [{"hub": "ATL", "airline": "Delta", "direction": "departure",
                                          "readings": [{"time_utc": "2026-12-08T17:00:00Z", "risk_pct": 20}]}]})
    assert set(docs) <= {"hubs/ATL.json", "hubs/SEA.json"} and docs
    for name, doc in docs.items():
        assert contracts.check_hub(doc) == [], name
        assert {r["hub"] for r in doc["airlines"]} == {doc["hub"]}
    atl = docs["hubs/ATL.json"]
    assert atl["usual"]["usual_pct"] == 12 and atl["series"][0]["airline"] == "Delta"
    assert "hub" not in atl["series"][0]


def test_hub_docs_without_hubs_is_empty():
    assert sd.hub_docs({"generated_at_utc": "x", "board": [], "hubs": []}, {}) == {}


def test_run_summary_ends_with_the_data_health():
    q = {"ok": False, "problems": ["2 gaps between runs"],
         "log": {"usable_rows": 1200, "runs": 120, "first_utc": "2026-12-16T00:00:00+00:00", "last_utc": "2026-12-18T12:00:00+00:00", "gaps": 2},
         "drift": {"verdict": "stable", "psi": 0.04, "stuck": []}, "model": {"checksum_ok": True}}
    text = sd.quality_markdown(q)
    assert "needs a look" in text and "1,200 usable rows over 120 runs" in text
    assert "Drift: stable (PSI 0.04)" in text and "matches its checksum" in text and "Problem: 2 gaps between runs" in text
    assert sd.quality_markdown({**q, "ok": True, "problems": []}).count("Problem") == 0
    assert "OK" in sd.quality_markdown({**q, "ok": True, "problems": []})


def test_run_summary_without_a_health_doc_is_just_the_board():
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")
    assert sd.summary_markdown(data) == sd.summary_markdown(data, None) and "Data health" not in sd.summary_markdown(data)
    assert "Data health" in sd.summary_markdown(data, {"ok": True, "problems": [], "log": {"usable_rows": 0, "runs": 0, "first_utc": None, "last_utc": None, "gaps": 0},
                                                       "drift": {"verdict": "not enough data", "psi": None, "stuck": []}, "model": {"checksum_ok": None}})


def test_the_run_summary_lists_feed_reliability_and_an_open_incident():
    doc = {"ok": False, "problems": ["silent hubs: LAS"],
           "log": {"usable_rows": 10, "runs": 2, "first_utc": None, "last_utc": None, "gaps": 0},
           "drift": {"verdict": "ok", "psi": None, "stuck": []}, "model": {"checksum_ok": None},
           "sources": [{"source": "weather", "checks": 336, "ok": 334, "uptime_pct": 99.4, "slowest_seconds": 31.0,
                        "last_failure_utc": "2026-12-20T08:05:30Z"},
                       {"source": "faa", "checks": 336, "ok": 336, "uptime_pct": 100.0, "slowest_seconds": 1.2,
                        "last_failure_utc": None}],
           "incidents": [{"opened_utc": "2026-12-20T08:00:00Z", "closed_utc": None, "minutes": None, "problems": ["x"]}]}
    md = sd.quality_markdown(doc)
    assert "- Feed weather: 99.4% of 336 calls worked in 7 days, last failure 2026-12-20T08:05 UTC" in md
    assert "- Feed faa: 100.0% of 336 calls worked in 7 days\n" in md
    assert "- Incident open since 2026-12-20T08:00 UTC" in md
    assert "Feed" not in sd.quality_markdown({**doc, "sources": [], "incidents": []})


def test_the_run_summary_states_the_freshness_objective():
    doc = {"ok": True, "problems": [], "log": {"usable_rows": 1, "runs": 1, "first_utc": None, "last_utc": None, "gaps": 0},
           "drift": {"verdict": "ok", "psi": None, "stuck": []}, "model": {"checksum_ok": None},
           "slo": {"window_days": 7, "expected_slots": 336, "covered_slots": 320, "coverage_pct": 95.2,
                   "longest_gap_hours": 2.5, "met": True}}
    assert "- Freshness objective: 95.2% of half-hour slots in 7 days, longest gap 2.5 h, met" in sd.quality_markdown(doc)
    doc["slo"].update(coverage_pct=None)
    assert "Freshness objective" not in sd.quality_markdown(doc)


def _hub(city, level):
    return {"city": city, "level": level}


def test_outlook_names_the_hubs_in_the_worst_band_and_says_the_rest_are_calmer():
    hubs = [_hub("Atlanta", "Low"), _hub("Seattle", "High"), _hub("Dallas", "Moderate")]
    assert sd.outlook(hubs) == "Seattle is in the high band right now. The other 2 hubs are Moderate or Low."


def test_outlook_joins_several_names_and_counts_one_other_hub_in_the_singular():
    hubs = [_hub("Atlanta", "High"), _hub("Seattle", "High"), _hub("Dallas", "High"), _hub("Houston", "Low")]
    assert sd.outlook(hubs) == ("Atlanta, Seattle and Dallas are in the high band right now. "
                                "The other 1 hub is Moderate or Low.")


def test_outlook_falls_back_to_moderate_then_to_a_calm_hour():
    assert sd.outlook([_hub("Atlanta", "Moderate"), _hub("Seattle", "Low")]) == \
        "Atlanta is in the moderate band right now. The other 1 hub is Low."
    assert sd.outlook([_hub("Atlanta", "Low"), _hub("Seattle", "Low")]) == "A calm hour: all 2 hubs are in the low band."


def test_outlook_when_every_hub_is_in_the_same_band_or_there_is_one_hub():
    assert sd.outlook([_hub("Atlanta", "High"), _hub("Seattle", "High")]) == "All 2 hubs are in the high band right now."
    assert sd.outlook([_hub("Atlanta", "High")]) == "Atlanta is in the high band right now."
    assert sd.outlook([_hub("Atlanta", "Low")]) == "A calm hour: Atlanta is in the low band."


def test_outlook_is_none_with_no_hubs():
    assert sd.outlook([]) is None


WEEK = [{"hub": "ATL", "days": 3, "runs": 144, "mean_pct": 11, "max_pct": 40, "share_high_pct": 4,
         "calmest_hour_utc": 0, "busiest_hour_utc": 18}]


def test_assemble_carries_the_week_and_each_hub_file_gets_its_own_row():
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:00", None, airports, None, None, None, WEEK)
    assert d["week"] == WEEK
    docs = sd.hub_docs(d, sd.history_doc(None, d["generated_at_utc"]))
    assert docs["hubs/ATL.json"]["week"] == {k: v for k, v in WEEK[0].items() if k != "hub"}
    assert docs["hubs/SEA.json"]["week"] is None
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "t")["week"] == []


def test_the_run_summary_opens_with_the_outlook_when_there_is_one():
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}
    md = sd.summary_markdown(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:05", None, airports))
    lines = md.splitlines()
    assert lines[0].startswith("### Delay Radar") and lines[2].startswith("> Seattle is in the high band")
    assert lines[4].startswith("| Hub |")
    assert "> " not in sd.summary_markdown(sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:05"))


def test_each_hub_file_carries_a_one_line_summary_of_its_highest_reading():
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}
    d = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08 18:00", None, airports)
    docs = sd.hub_docs(d, sd.history_doc(None, d["generated_at_utc"]))
    assert docs["hubs/SEA.json"]["summary"] == "Seattle is in the high band: the highest reading is 34% (Alaska, departures)."
    assert docs["hubs/ATL.json"]["summary"].startswith("Atlanta is in the low band: the highest reading is 13% (Delta, arrivals)")
    assert sd.hub_sentence("Nowhere", "Low", []) == "Nowhere has no current reading."


def test_streaks_pass_through_assemble_and_default_to_an_empty_list():
    rows = [{"hub": "ATL", "level": "Low", "pct": 9, "since_utc": "2026-12-29 10:00", "hours": 2.5}]
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z", streaks=rows)["streaks"] == rows
    assert sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z")["streaks"] == []


def test_each_hub_file_carries_its_own_streak_or_none():
    airports = {"ATL": {"city": "Atlanta", "lat": 33.6, "lon": -84.4}, "SEA": {"city": "Seattle", "lat": 47.4, "lon": -122.3}}
    data = sd.assemble(scored(), AIRLINES, LIVE, PIPE, "2026-12-08T18:00:00Z", airports=airports,
                       streaks=[{"hub": "ATL", "level": "Low", "pct": 9, "since_utc": "2026-12-08 10:00", "hours": 8.0}])
    docs = sd.hub_docs(data, {"series": []})
    assert docs["hubs/ATL.json"]["streak"] == {"level": "Low", "pct": 9, "since_utc": "2026-12-08 10:00", "hours": 8.0}
    assert all(d["streak"] is None for name, d in docs.items() if name != "hubs/ATL.json")
