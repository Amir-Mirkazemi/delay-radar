variable "project_id" {
  description = "The Google Cloud project to build in. Nothing is created until you apply."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "project_id must be a valid Google Cloud project id, such as delay-radar-123456."
  }
}

variable "region" {
  description = "Where the service, job and bucket live."
  type        = string
  default     = "us-central1"
}

variable "api_image" {
  description = "The API container image (built from docker/api.Dockerfile)."
  type        = string
}

variable "pipeline_image" {
  description = "The daily pipeline container image (built from docker/pipeline.Dockerfile)."
  type        = string
}

variable "public_api" {
  description = "Let anyone call the API without signing in. It is read-only and serves already-public data."
  type        = bool
  default     = true
}

variable "api_max_instances" {
  description = "Upper limit on API containers, which is also the cap on what a traffic spike can cost."
  type        = number
  default     = 3

  validation {
    condition     = var.api_max_instances >= 1 && var.api_max_instances <= 10
    error_message = "api_max_instances must be between 1 and 10."
  }
}

variable "archive_cold_after_days" {
  description = "Days before archived Parquet files move to cheaper Coldline storage."
  type        = number
  default     = 90
}

variable "daily_schedule" {
  description = "When the daily pipeline runs, in cron format, UTC."
  type        = string
  default     = "0 7 * * *"
}

variable "log_url" {
  description = "Where the pipeline fetches the prediction log."
  type        = string
  default     = "https://raw.githubusercontent.com/Amir-Mirkazemi/delay-radar/live-data/log.csv"
}
