variable "function_name" {
  type = string
}

variable "create_function" {
  type    = bool
  default = false
}

variable "localstack_endpoint" {
  type    = string
  default = "http://localstack:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}
