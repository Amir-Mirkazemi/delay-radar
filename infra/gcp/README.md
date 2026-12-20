# Delay Radar on Google Cloud (optional)

The live page runs on GitHub Pages and needs none of this. This folder defines the cloud side of the project
as code: a read-only API on Cloud Run, the daily pipeline as a Cloud Run job started by Cloud Scheduler, and a
bucket that archives the pipeline's Parquet files and reports.

```
GitHub (live-data branch: log.csv)
      │  fetch, 07:00 UTC
      ▼
Cloud Scheduler ──► Cloud Run job "delay-radar-daily" ──► Cloud Storage bucket (Parquet, reports; Coldline after 90 days)
                    (validate, dbt, export)

public site files ──► Cloud Run service "delay-radar-api" ──► /docs, /v1/hubs, /v1/model, /health
```

## First time

1. Create a Google Cloud project, enable billing, and install `gcloud` and Terraform 1.6 or newer.
2. `gcloud auth application-default login`
3. Build and push the two images (the repository is created by the first apply, so apply once with
   `-target=google_artifact_registry_repository.images`, push, then apply everything):

   ```
   terraform -chdir=infra/gcp init
   terraform -chdir=infra/gcp apply -target=google_artifact_registry_repository.images
   gcloud auth configure-docker us-central1-docker.pkg.dev
   docker build -f docker/api.Dockerfile      -t us-central1-docker.pkg.dev/PROJECT/delay-radar/api:latest .
   docker build -f docker/pipeline.Dockerfile -t us-central1-docker.pkg.dev/PROJECT/delay-radar/pipeline:latest .
   docker push us-central1-docker.pkg.dev/PROJECT/delay-radar/api:latest
   docker push us-central1-docker.pkg.dev/PROJECT/delay-radar/pipeline:latest
   cp infra/gcp/terraform.tfvars.example infra/gcp/terraform.tfvars   # then edit
   terraform -chdir=infra/gcp apply
   ```

4. `terraform output api_url`, then open that address plus `/docs`.

## What it costs

At this project's size, close to nothing: Cloud Run scales to zero and bills per request, the job runs for under a
minute a day, and the bucket holds megabytes. `api_max_instances` caps the worst case during a traffic spike.
Set a budget alert on the project anyway.

## Safety choices

- The bucket blocks public access, versions its files and never force-destroys.
- Three service accounts, each with one job: the API has no storage access at all, the pipeline can write only
  to its own bucket, and the scheduler can only start the one job.
- No keys or secrets are stored: the job and the API use their service accounts, and the scheduler uses an
  OAuth token for its own.
- `terraform destroy` removes everything except the enabled APIs.

## Checking it without a cloud account

`pip install python-hcl2` and run `python -m pytest tests/test_infra.py`. The tests read these files and check
that every variable and reference exists, the bucket is private and versioned, no service account has more
than it needs, cost is capped and nothing secret is written down. They do not replace `terraform validate`
and `terraform plan`, which need Terraform installed; run those before the first apply.
