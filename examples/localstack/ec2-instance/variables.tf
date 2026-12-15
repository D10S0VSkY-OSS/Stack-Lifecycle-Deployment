variable "name" {
  type    = string
  default = "sld-power-test"
}

variable "ami" {
  type    = string
  default = "ami-df5de72bdb3b" # an image LocalStack's EC2 mock ships with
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
