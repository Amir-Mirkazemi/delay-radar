terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # State is local by default so `terraform init` works with nothing set up. For a team, or to keep state
  # safe, create a bucket and switch to:  backend "gcs" { bucket = "your-state-bucket" prefix = "delay-radar" }
}

provider "google" {
  project = var.project_id
  region  = var.region
}
