variable "name_prefix" {
  description = "Start of the bucket name; a random suffix keeps it globally unique"
  type        = string
  default     = "sld-poc"
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{2,40}$", var.name_prefix))
    error_message = "Lowercase letters, digits and dashes, 3 to 41 characters."
  }
}

variable "region" {
  description = "Bucket location; us-central1, us-east1 and us-west1 are in the free tier"
  type        = string
  default     = "us-central1"
}

variable "project_id" {
  description = "GCP project; empty uses the one in the cloud account's key"
  type        = string
  default     = ""
}
