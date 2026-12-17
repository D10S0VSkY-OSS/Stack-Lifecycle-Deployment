terraform {
  required_version = ">= 1.5"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "google" {
  project = var.project_id != "" ? var.project_id : null
  region  = var.region
}

data "google_project" "this" {}

# A deleted identity pool keeps its name for 30 days: each install gets its own.
resource "random_id" "this" {
  byte_length = 3
}

locals {
  id = "${substr(var.name, 0, 20)}-${random_id.this.hex}"
}

resource "google_project_service" "this" {
  for_each           = toset(["artifactregistry", "iam", "iamcredentials", "run", "sts"])
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false # Others in the project may use it
}

resource "google_artifact_registry_repository" "this" {
  repository_id = local.id
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.this]
}

# What the app runs as: no permission until you grant it one.
resource "google_service_account" "app" {
  account_id = "run-${random_id.this.hex}"
  depends_on = [google_project_service.this]
}

resource "google_cloud_run_v2_service" "this" {
  name                = var.name
  location            = var.region
  deletion_protection = false # Destroy has to work

  template {
    service_account = google_service_account.app.email
    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }
    containers {
      image = "us-docker.pkg.dev/cloudrun/container/hello"
    }
  }

  lifecycle {
    # The workflow of the repository deploys each image.
    ignore_changes = [client, client_version, template[0].containers[0].image]
  }
  depends_on = [google_project_service.this]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  count    = var.public ? 1 : 0
  name     = google_cloud_run_v2_service.this.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}
