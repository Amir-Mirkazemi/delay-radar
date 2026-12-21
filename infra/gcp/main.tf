# Delay Radar on Google Cloud: a read-only API on Cloud Run, a daily pipeline as a Cloud Run job started by
# Cloud Scheduler, and a bucket that archives the pipeline's Parquet files and reports.
# The live page itself stays on GitHub Pages; nothing here is needed for it.

locals {
  apis = [
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudscheduler.googleapis.com",
    "storage.googleapis.com",
  ]
  labels = {
    app     = "delay-radar"
    managed = "terraform"
  }
}

resource "google_project_service" "enabled" {
  for_each           = toset(local.apis)
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "delay-radar"
  format        = "DOCKER"
  description   = "Delay Radar API and pipeline images"
  labels        = local.labels

  depends_on = [google_project_service.enabled]
}

resource "google_storage_bucket" "archive" {
  name                        = "${var.project_id}-delay-radar-archive"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false
  labels                      = local.labels

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = var.archive_cold_after_days
    }
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
  }

  depends_on = [google_project_service.enabled]
}

# Two service accounts, each with only what it needs: the API reads public files and needs nothing else; the
# pipeline writes to the archive bucket and nowhere else.
resource "google_service_account" "api" {
  account_id   = "delay-radar-api"
  display_name = "Delay Radar API"
}

resource "google_service_account" "pipeline" {
  account_id   = "delay-radar-pipeline"
  display_name = "Delay Radar daily pipeline"
}

resource "google_service_account" "scheduler" {
  account_id   = "delay-radar-scheduler"
  display_name = "Starts the daily pipeline"
}

resource "google_storage_bucket_iam_member" "pipeline_writes_archive" {
  bucket = google_storage_bucket.archive.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_cloud_run_v2_service" "api" {
  name                = "delay-radar-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false
  labels              = local.labels

  template {
    service_account = google_service_account.api.email

    scaling {
      min_instance_count = 0
      max_instance_count = var.api_max_instances
    }

    containers {
      image = var.api_image

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      ports {
        container_port = 8080
      }

      startup_probe {
        http_get {
          path = "/livez"
        }
      }

      liveness_probe {
        http_get {
          path = "/livez"
        }
        period_seconds = 30
      }
    }
  }

  depends_on = [google_project_service.enabled]
}

resource "google_cloud_run_v2_service_iam_member" "public_api" {
  count    = var.public_api ? 1 : 0
  name     = google_cloud_run_v2_service.api.name
  location = google_cloud_run_v2_service.api.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_job" "daily" {
  name                = "delay-radar-daily"
  location            = var.region
  deletion_protection = false
  labels              = local.labels

  template {
    template {
      service_account       = google_service_account.pipeline.email
      timeout               = "900s"
      max_retries           = 2
      execution_environment = "EXECUTION_ENVIRONMENT_GEN2" # needed to mount a bucket as a folder

      containers {
        image = var.pipeline_image

        env {
          name  = "DELAY_RADAR_LOG_URL"
          value = var.log_url
        }

        env {
          name  = "DELAY_RADAR_WORK"
          value = "/mnt/archive/daily"
        }

        resources {
          limits = {
            cpu    = "1"
            memory = "1Gi"
          }
        }

        volume_mounts {
          name       = "archive"
          mount_path = "/mnt/archive"
        }
      }

      volumes {
        name = "archive"
        gcs {
          bucket    = google_storage_bucket.archive.name
          read_only = false
        }
      }
    }
  }

  depends_on = [google_storage_bucket_iam_member.pipeline_writes_archive]
}

resource "google_cloud_run_v2_job_iam_member" "scheduler_starts_job" {
  name     = google_cloud_run_v2_job.daily.name
  location = google_cloud_run_v2_job.daily.location
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "daily" {
  name      = "delay-radar-daily"
  region    = var.region
  schedule  = var.daily_schedule
  time_zone = "Etc/UTC"

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.daily.name}:run"

    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }

  depends_on = [google_project_service.enabled]
}
