from pathlib import Path

import pytest
import yaml

FLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
pytestmark = pytest.mark.skipif(not FLOWS.exists(), reason="workflows are not in the Docker image")

LIMITS = {"ci.yml": 30, "live.yml": 20, "freshness.yml": 10}


def jobs():
    for path in sorted(FLOWS.glob("*.yml")):
        for name, job in yaml.safe_load(path.read_text())["jobs"].items():
            yield path.name, name, job


def test_every_job_has_a_timeout_so_a_hung_step_cannot_burn_hours():
    seen = list(jobs())
    assert seen
    for file, name, job in seen:
        assert "timeout-minutes" in job, f"{file}: job {name} has no timeout-minutes"
        assert 0 < job["timeout-minutes"] <= LIMITS.get(file, 30), f"{file}: {name}"


def test_the_live_job_times_out_well_before_the_next_30_minute_run():
    live = yaml.safe_load((FLOWS / "live.yml").read_text())
    assert live["jobs"]["publish"]["timeout-minutes"] < 30


def test_no_new_workflow_is_added_without_a_limit_entry():
    assert {p.name for p in FLOWS.glob("*.yml")} <= set(LIMITS), "add the new workflow to LIMITS"
