"""Static checks on the Terraform in infra/gcp. Terraform itself is not run here (it needs a Google Cloud
project), so these read the files and check what a mistake would most likely get wrong."""
import re
from pathlib import Path

import pytest

hcl2 = pytest.importorskip("hcl2")
FOLDER = Path(__file__).resolve().parents[1] / "infra" / "gcp"
pytestmark = pytest.mark.skipif(not FOLDER.exists(), reason="infra is not in this layout")


def clean(value):
    """python-hcl2 keeps the quotes around strings and names and adds bookkeeping keys; remove them."""
    if isinstance(value, dict):
        return {clean(k): clean(v) for k, v in value.items() if k not in ("__is_block__", "__comments__")}
    if isinstance(value, list):
        return [clean(v) for v in value]
    if isinstance(value, str) and len(value) > 1 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


def parsed(name):
    with open(FOLDER / name) as f:
        return clean(hcl2.load(f))


def resources():
    out = {}
    for block in parsed("main.tf")["resource"]:
        for rtype, named in block.items():
            for name, body in named.items():
                out[f"{rtype}.{name}"] = body
    return out


def test_every_file_parses_and_has_the_expected_blocks():
    assert parsed("versions.tf")["terraform"][0]["required_version"]
    assert {list(v)[0] for v in parsed("variables.tf")["variable"]} >= {"project_id", "api_image", "pipeline_image"}
    assert {list(o)[0] for o in parsed("outputs.tf")["output"]} == {"api_url", "archive_bucket", "image_repository"}


def test_every_variable_used_is_declared_and_every_variable_declared_is_used():
    declared = {list(v)[0] for v in parsed("variables.tf")["variable"]}
    text = "".join((FOLDER / n).read_text() for n in ("main.tf", "outputs.tf", "versions.tf"))
    used = set(re.findall(r"\bvar\.(\w+)", text))
    assert used <= declared, used - declared
    assert declared <= used, declared - used


def test_every_reference_between_resources_points_at_one_that_exists():
    names = set(resources())
    text = "".join((FOLDER / n).read_text() for n in ("main.tf", "outputs.tf"))
    for ref in set(re.findall(r"\b(google_[a-z0-9_]+\.[a-z0-9_]+)\b", text)):
        assert ref in names, ref


def test_the_archive_bucket_is_private_versioned_and_never_force_destroyed():
    bucket = resources()["google_storage_bucket.archive"]
    assert bucket["public_access_prevention"] == "enforced" and bucket["uniform_bucket_level_access"] is True
    assert bucket["force_destroy"] is False and bucket["versioning"][0]["enabled"] is True


def test_each_service_account_has_only_the_access_it_needs():
    r = resources()
    assert "google_storage_bucket_iam_member.pipeline_writes_archive" in r
    members = [v["member"] for k, v in r.items() if "_iam_member" in k]
    api_grants = [k for k, v in r.items() if "_iam_member" in k and "service_account.api" in v["member"]]
    assert api_grants == []                      # the API gets no grants: it reads public files
    scheduler = r["google_cloud_run_v2_job_iam_member.scheduler_starts_job"]
    assert scheduler["role"] == "roles/run.invoker" and "service_account.scheduler" in scheduler["member"]
    assert not any("roles/owner" in str(v) or "roles/editor" in str(v) for v in r.values()), members


def test_the_public_api_grant_is_a_switch_and_only_lets_people_invoke():
    grant = resources()["google_cloud_run_v2_service_iam_member.public_api"]
    assert grant["count"] == "${var.public_api ? 1 : 0}" and grant["role"] == "roles/run.invoker"


def test_cost_is_capped_and_the_service_scales_to_zero():
    api = resources()["google_cloud_run_v2_service.api"]["template"][0]
    assert api["scaling"][0]["min_instance_count"] == 0
    assert api["scaling"][0]["max_instance_count"] == "${var.api_max_instances}"


def test_the_job_mounts_the_bucket_and_the_scheduler_calls_the_jobs_run_endpoint():
    job = resources()["google_cloud_run_v2_job.daily"]["template"][0]["template"][0]
    assert job["execution_environment"] == "EXECUTION_ENVIRONMENT_GEN2" and job["max_retries"] == 2
    assert job["volumes"][0]["gcs"][0]["bucket"] == "${google_storage_bucket.archive.name}"
    uri = resources()["google_cloud_scheduler_job.daily"]["http_target"][0]["uri"]
    assert uri.endswith(":run") and "/jobs/${google_cloud_run_v2_job.daily.name}" in uri


def test_nothing_secret_or_account_specific_is_written_into_the_files():
    for path in FOLDER.glob("*"):
        text = path.read_text()
        assert not re.search(r"BEGIN (RSA |)PRIVATE KEY|AKIA[0-9A-Z]{16}|\"private_key\"", text), path.name
    assert not re.search(r"project\s*=\s*\"[a-z]", (FOLDER / "versions.tf").read_text())


def test_the_example_values_file_sets_every_variable_that_has_no_default():
    required = {list(v)[0] for v in parsed("variables.tf")["variable"] if "default" not in list(v.values())[0]}
    example = (FOLDER / "terraform.tfvars.example").read_text()
    assert required <= set(re.findall(r"^(\w+)\s*=", example, re.M))
    assert "terraform.tfvars" in (FOLDER.parents[1] / ".gitignore").read_text()


def test_the_readme_names_files_and_images_that_exist():
    text = (FOLDER / "README.md").read_text()
    for path in set(re.findall(r"-f (docker/[\w.]+)", text)):
        assert (FOLDER.parents[1] / path).exists(), path
