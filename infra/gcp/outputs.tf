output "api_url" {
  description = "Where the API answers. Add /docs for the interactive documentation."
  value       = google_cloud_run_v2_service.api.uri
}

output "archive_bucket" {
  description = "The bucket holding the daily Parquet files and reports."
  value       = google_storage_bucket.archive.name
}

output "image_repository" {
  description = "Push the two images here before the first apply."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}
