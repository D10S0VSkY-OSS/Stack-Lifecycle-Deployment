variable "bucket_prefix" {
  type = string
}

variable "team" {
  type = string
}

variable "localstack_endpoint" {
  type    = string
  default = "http://localstack:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}
