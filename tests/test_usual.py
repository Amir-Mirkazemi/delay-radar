import pandas as pd

from delay_radar import usual as us


def log(rows):
    """rows: (hub, 'YYYY-MM-DD HH:MM', risk, airline)"""
    return pd.DataFrame([{"hub": h, "logged_at_utc": pd.Timestamp(t, tz="UTC"), "risk": r, "airline": a,
                          "direction": "departure"} for h, t, r, a in rows])


def days(hub, risks, hour="14:00"):
    return [(hub, f"2026-12-{10 + i:02d} {hour}", r, "Delta") for i, r in enumerate(risks)]


def test_the_hub_value_is_the_worst_reading_in_the_run():
    out = us.worst_per_run(log([("ATL", "2026-12-10 14:00", 0.1, "Delta"), ("ATL", "2026-12-10 14:00", 0.3, "Other")]))
    assert out["risk"].tolist() == [0.3]


def test_higher_than_usual_against_the_median_of_earlier_days():
    rows = days("ATL", [0.10, 0.12, 0.20, 0.11]) + [("ATL", "2026-12-14 14:00", 0.30, "Delta")]
    [e] = us.compare(log(rows))
    assert (e["usual_pct"], e["now_pct"], e["days"], e["word"]) == (12, 30, 4, "higher than usual")
    assert e["change"] == 18


def test_lower_and_about_usual_words():
    base = days("SEA", [0.20, 0.20, 0.20])
    [low] = us.compare(log(base + [("SEA", "2026-12-13 14:00", 0.10, "Alaska")]))
    [same] = us.compare(log(base + [("SEA", "2026-12-13 14:00", 0.23, "Alaska")]))
    assert low["word"] == "lower than usual" and same["word"] == "about usual"


def test_other_hours_do_not_count():
    rows = days("ATL", [0.1, 0.1, 0.1], hour="03:00") + [("ATL", "2026-12-13 14:00", 0.3, "Delta")]
    assert us.compare(log(rows)) == []


def test_too_few_earlier_days_gives_no_comparison():
    rows = days("ATL", [0.1, 0.1]) + [("ATL", "2026-12-12 14:00", 0.3, "Delta")]
    assert us.compare(log(rows)) == []


def test_empty_log_and_a_cutoff_that_hides_everything():
    assert us.compare(pd.DataFrame(columns=["hub", "logged_at_utc", "risk"])) == []
    rows = days("ATL", [0.1, 0.1, 0.1, 0.1])
    assert us.compare(log(rows), now=pd.Timestamp("2020-01-01", tz="UTC")) == []


def test_hubs_come_back_in_name_order_and_later_rows_are_ignored_by_the_cutoff():
    rows = days("SEA", [0.2] * 3) + days("ATL", [0.2] * 3)
    rows += [("SEA", "2026-12-13 14:00", 0.2, "A"), ("ATL", "2026-12-13 14:00", 0.2, "D"),
             ("ATL", "2026-12-14 14:00", 0.9, "D")]
    out = us.compare(log(rows), now=pd.Timestamp("2026-12-13 23:00", tz="UTC"))
    assert [e["hub"] for e in out] == ["ATL", "SEA"] and out[0]["now_pct"] == 20
