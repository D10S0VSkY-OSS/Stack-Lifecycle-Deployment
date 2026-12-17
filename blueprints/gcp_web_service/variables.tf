variable "name" {
  description = "Name of the service"
  type        = string
  default     = "my-service"
  validation {
    condition     = can(regex("^[a-z]([a-z0-9-]{0,47}[a-z0-9])?$", var.name))
    error_message = "Lowercase letters, digits and dashes, up to 49 characters, starting with a letter."
  }
}

variable "image" {
  description = "Container image to run"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "port" {
  description = "Port the container listens on"
  type        = number
  default     = 8080
}

variable "public" {
  description = "Anyone on the internet can open it"
  type        = bool
  default     = false
}

variable "max_instances" {
  description = "Most copies it may run at once; it goes down to zero without traffic"
  type        = number
  default     = 2
}

variable "region" {
  description = "Google Cloud region"
  type        = string
  default     = "europe-west1"
}

variable "project_id" {
  description = "Google Cloud project; empty uses the one of the account"
  type        = string
  default     = ""
}
