# An empty, private regional bucket: Cloud Storage bills stored bytes and operations,
# so with nothing in it this costs nothing (us-central1 is also in the free tier).
terraform {
  required_version = ">= 1.5"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

# Project and credentials come from the SLD cloud account (GOOGLE_PROJECT and
# GOOGLE_CLOUD_KEYFILE_JSON); var.project_id overrides the project.
provider "google" {
  project = var.project_id != "" ? var.project_id : null
  region  = var.region
}

resource "random_id" "suffix" {
  byte_length = 4
}

resource "google_storage_bucket" "this" {
  name                        = "${var.name_prefix}-${random_id.suffix.hex}"
  location                    = upper(var.region)
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true # destroy also empties it

  labels = {
    managed-by = "sld"
  }
}
