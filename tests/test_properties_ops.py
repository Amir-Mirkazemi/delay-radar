"""Seeded invariants for the operations pieces: the source log, the incident history and the freshness objective.
A failure names the seed, so it can be replayed."""
import random
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from delay_radar import incidents, slo, sources

SEEDS = range(40)
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize("seed", SEEDS)
def test_source_summaries_are_always_sane(seed, tmp_path):
    rnd = random.Random(seed)
    p = tmp_path / "s.csv"
    for _ in range(rnd.randint(0, 120)):
        sources.record(p, rnd.choice(["weather", "faa", "other"]), rnd.random() > 0.3, rnd.random() * 40,
                       rnd.choice(["", "504", "a,b\nc", 'q"uote']), now=NOW - timedelta(minutes=rnd.randint(0, 60 * 24 * 12)))
    rows = sources.read(p)
    out = sources.summary(rows, NOW)
    assert sum(s["checks"] for s in out) <= len(rows)
    for s in out:
        assert 0 <= s["ok"] <= s["checks"] and 0.0 <= s["uptime_pct"] <= 100.0 and s["slowest_seconds"] >= 0
        assert (s["last_failure_utc"] is None) == (s["ok"] == s["checks"])
    kept = len(rows) - sources.trim(p, NOW, keep_days=7)
    assert len(sources.read(p)) == kept and all(
        r["logged_at_utc"] >= (NOW - timedelta(days=7)).strftime(sources.STAMP) for r in sources.read(p))


@pytest.mark.parametrize("seed", SEEDS)
def test_the_incident_history_never_has_two_open_incidents_or_negative_lengths(seed, tmp_path):
    rnd = random.Random(seed)
    p = tmp_path / "i.csv"
    t = NOW
    for _ in range(rnd.randint(1, 60)):
        t += timedelta(minutes=30)
        ok = rnd.random() > 0.5
        incidents.update(p, ok, [] if ok else rnd.sample(["a", "b", "c", "d"], rnd.randint(1, 3)), t)
    rows = incidents.read(p)
    assert sum(r["closed_utc"] is None for r in rows) <= 1
    assert all(r["problems"] and len(set(r["problems"])) == len(r["problems"]) for r in rows)
    assert all((m is None or m >= 0) for m in (incidents.minutes(r) for r in rows))
    assert [r["opened_utc"] for r in rows] == sorted(r["opened_utc"] for r in rows)
    assert len(incidents.recent(p, 5)) == min(5, len(rows))


@pytest.mark.parametrize("seed", SEEDS)
def test_the_freshness_objective_is_always_within_its_bounds(seed):
    rnd = random.Random(seed)
    start = pd.Timestamp("2026-12-10", tz="UTC")
    times = [start + pd.Timedelta(minutes=30 * i + 7) for i in range(rnd.randint(0, 500)) if rnd.random() > rnd.random() * 0.6]
    log = pd.DataFrame({"logged_at_utc": pd.to_datetime(times, utc=True)})
    m = slo.measure(log, pd.Timestamp(NOW))
    assert m["covered_slots"] <= m["expected_slots"]
    if m["coverage_pct"] is not None:
        assert 0.0 <= m["coverage_pct"] <= 100.0
    assert m["longest_gap_hours"] >= 0
    assert m["met"] is False or (m["coverage_pct"] >= slo.TARGET_COVERAGE_PCT and m["longest_gap_hours"] <= slo.MAX_GAP_HOURS)
