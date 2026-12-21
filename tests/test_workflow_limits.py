from pathlib import Path

import pytest
import yaml

FLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
pytestmark = pytest.mark.skipif(not FLOWS.exists(), reason="workflows are not in the Docker image")

LIMITS = {"ci.yml": 30, "live.yml": 20, "freshness.yml": 10, "audit.yml": 10}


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


def test_the_weekly_audit_covers_every_requirements_file_and_can_be_started_by_hand():
    audit = yaml.safe_load((FLOWS / "audit.yml").read_text())
    triggers = audit.get("on") or audit[True]               # YAML reads a bare `on` as the boolean True
    assert "schedule" in triggers and "workflow_dispatch" in triggers
    command = " ".join(s.get("run", "") for s in audit["jobs"]["audit"]["steps"])
    for req in sorted(FLOWS.parents[1].glob("requirements*.txt")):
        assert f"-r {req.name}" in command, f"{req.name} is not audited"
    assert audit["permissions"] == {"contents": "read"}
