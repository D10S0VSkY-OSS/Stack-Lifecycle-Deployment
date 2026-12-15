variable "name" {
  type    = string
  default = "sld-ansible-target"
}

variable "ami" {
  type    = string
  default = "ami-df5de72bdb3b" # an image LocalStack's EC2 mock ships with
}

variable "ssh_host" {
  type        = string
  description = "Where SSH reaches the instance (locally: vps-sshd)"
}

variable "ssh_host_key" {
  type        = string
  description = "The instance's SSH host key, `type base64`"
}

variable "localstack_endpoint" {
  type    = string
  default = "http://localstack:4566"
}

variable "region" {
  type    = string
  default = "us-east-1"
}
