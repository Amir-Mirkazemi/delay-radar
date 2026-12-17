import numpy as np
import pandas as pd
import pytest

from delay_radar import log_drift as ld


def frame(risks, hub="ATL", start="2026-12-14T00:00:00Z", step_min=30):
    t = pd.date_range(start, periods=len(risks), freq=f"{step_min}min", tz="UTC")
    return pd.DataFrame({"logged_at_utc": t, "hub": hub, "airline": "Delta",
                         "direction": "departure", "risk": risks})


def test_identical_samples_have_zero_shift():
    r = np.random.default_rng(1).uniform(0.05, 0.4, 200)
    assert ld.psi(r, r) == pytest.approx(0, abs=1e-9)


def test_a_clear_move_is_large_and_symmetric_in_sign_of_order():
    rng = np.random.default_rng(2)
    low, high = rng.uniform(0.05, 0.15, 200), rng.uniform(0.3, 0.6, 200)
    assert ld.psi(low, high) > ld.ACT and ld.psi(high, low) > ld.ACT
    assert ld.psi(low, low + rng.normal(0, 0.005, 200)) < ld.WATCH


def test_too_few_readings_gives_none_not_a_number():
    assert ld.psi([0.1] * 5, [0.2] * 100) is None and ld.psi([0.1] * 100, []) is None


def test_empty_bins_do_not_raise_or_return_infinity():
    v = ld.psi([0.05] * 50, [0.9] * 50)
    assert v is not None and np.isfinite(v)


def test_stuck_detects_a_frozen_hub_and_ignores_a_moving_one():
    frozen = frame([0.2] * 14, hub="DFW")
    moving = frame([0.2 + 0.01 * (i % 3) for i in range(14)], hub="SEA")
    short = frame([0.2] * 5, hub="LAS")
    assert ld.stuck(pd.concat([frozen, moving, short])) == [("DFW", "Delta", "departure")]


def test_a_changed_last_run_clears_the_stuck_flag():
    assert ld.stuck(frame([0.2] * 13 + [0.21])) == []


def test_inspect_reports_a_stable_log_and_a_moved_one():
    rng = np.random.default_rng(3)
    steady = frame(rng.uniform(0.05, 0.4, 200))
    assert ld.inspect(steady, recent_hours=24)["verdict"] == "stable"
    shifted = frame(np.r_[rng.uniform(0.05, 0.12, 120), rng.uniform(0.4, 0.7, 80)], step_min=30)
    f = ld.inspect(shifted, recent_hours=40)
    assert f["verdict"] == "moved" and "PROBLEM" in ld.report(f)


def test_inspect_handles_empty_and_tiny_logs():
    assert ld.inspect(frame([]))["verdict"] == "not enough data"
    f = ld.inspect(frame([0.2, 0.3]))
    assert f["psi"] is None and "Not enough readings" in ld.report(f)


def test_main_exits_one_on_a_stuck_hub_and_zero_on_a_quiet_log(tmp_path, capsys):
    p = tmp_path / "log.csv"
    frame([0.2] * 14).assign(local_date="d", local_hour=1, faa_program=False).to_csv(p, index=False)
    with pytest.raises(SystemExit) as e:
        ld.main([str(p)])
    assert e.value.code == 1 and "same number" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        ld.main([str(tmp_path / "none.csv")])
    assert e.value.code == 0


def test_make_target_and_readme_exist():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "Makefile").exists():
        pytest.skip("repo-only files are not in the Docker image")
    assert "log-drift:" in (root / "Makefile").read_text()
    assert "make log-drift" in (root / "README.md").read_text()
