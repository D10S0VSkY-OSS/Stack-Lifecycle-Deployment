variable "bucket_name" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9.-]{2,62}$", var.bucket_name))
    error_message = "bucket_name must be 3-63 lowercase letters, digits, dots or hyphens."
  }
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "localstack_endpoint" {
  type    = string
  default = "http://localstack:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}
