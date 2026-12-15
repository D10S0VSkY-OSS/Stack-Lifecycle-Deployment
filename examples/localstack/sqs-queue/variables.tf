variable "queue_name" {
  type = string
}

variable "retention_seconds" {
  type    = number
  default = 345600
}

variable "localstack_endpoint" {
  type    = string
  default = "http://localstack:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}
