import pandas as pd

from delay_radar import weekly


def log(hub="ATL", days=3, risk=lambda t: 0.10, start="2026-12-10", airline="Delta"):
    """Half-hourly runs for `days` days, one airline and both directions."""
    times = pd.date_range(start, periods=days * 48, freq="30min", tz="UTC")
    rows = [{"logged_at_utc": t, "hub": hub, "airline": airline, "direction": d, "risk": risk(t)}
            for t in times for d in ("departure", "arrival")]
    return pd.DataFrame(rows)


def test_a_hub_gets_its_average_peak_and_how_often_it_was_high():
    # 18:00 to 18:30 UTC is 40%, the rest of the day 10%: 2 runs in 48 are high
    df = log(risk=lambda t: 0.40 if t.hour == 18 else 0.10)
    (row,) = weekly.summarize(df)
    assert row["hub"] == "ATL" and row["days"] == 3 and row["runs"] == 144
    assert row["max_pct"] == 40 and row["mean_pct"] == 11            # (40*6 + 10*138) / 144 = 11.25
    assert row["share_high_pct"] == 4                                  # 6 of 144 runs, rounded
    assert row["busiest_hour_utc"] == 18 and row["calmest_hour_utc"] == 0   # the earliest of the tied calm hours


def test_the_hub_reading_is_the_worst_across_directions_and_airlines():
    a, b = log(risk=lambda t: 0.10), log(risk=lambda t: 0.35, airline="Other")
    (row,) = weekly.summarize(pd.concat([a, b]))
    assert row["max_pct"] == 35 and row["share_high_pct"] == 100


def test_a_reading_that_shows_as_30_counts_as_high_like_the_page_does():
    (row,) = weekly.summarize(log(risk=lambda t: 0.296))
    assert row["mean_pct"] == 30 and row["share_high_pct"] == 100


def test_too_little_history_gives_nothing():
    assert weekly.summarize(log(days=1)) == []                          # one day only
    thin = log(days=3)
    assert weekly.summarize(thin[thin["logged_at_utc"].dt.hour.isin([0, 12])]) == []    # under a day of runs
    assert weekly.summarize(log().iloc[0:0]) == []


def test_runs_older_than_a_week_are_ignored_and_later_ones_after_now_too():
    old = log(start="2026-11-20", risk=lambda t: 0.90)
    new = log(start="2026-12-15", risk=lambda t: 0.10)
    (row,) = weekly.summarize(pd.concat([old, new]), pd.Timestamp("2026-12-18", tz="UTC"))
    assert row["max_pct"] == 10 and row["runs"] == 144
    (cut,) = weekly.summarize(new, pd.Timestamp("2026-12-17", tz="UTC"))
    assert cut["runs"] == 97                                              # the 15th, the 16th and the 00:00 run on the 17th


def test_hubs_come_out_in_name_order():
    df = pd.concat([log("SEA"), log("ATL"), log("DFW")])
    assert [r["hub"] for r in weekly.summarize(df)] == ["ATL", "DFW", "SEA"]
