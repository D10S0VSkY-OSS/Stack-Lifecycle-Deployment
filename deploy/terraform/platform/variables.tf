variable "edition" {
  type = string
  validation {
    condition     = contains(["light", "pro"], var.edition)
    error_message = "The edition is light or pro."
  }
}

variable "image_registry" { type = string }
variable "image_tag" { type = string }

variable "public_url" {
  description = "Address people open in the browser."
  type        = string
}

variable "urls" {
  description = "Where each internal service answers, without a trailing slash."
  type        = object({ api = string, remote_state = string, mcp = string, opa = string })
}

variable "database" {
  type = object({ host = string, port = number, name = string, user = string })
}

variable "redis_host" {
  description = "Redis on port 6379, private, without password or TLS."
  type        = string
}

variable "state_env" {
  description = "SLD_STORAGE_BACKEND and the settings of its bucket."
  type        = map(string)
}

variable "state_secrets" {
  type    = map(string)
  default = {}
}

variable "api_env" {
  description = "More settings for the API, such as SLD_SSO_*."
  type        = map(string)
  default     = {}
}
