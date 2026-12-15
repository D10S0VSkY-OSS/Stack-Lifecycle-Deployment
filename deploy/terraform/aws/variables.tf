variable "name" {
  description = "Prefix of every resource."
  type        = string
  default     = "cloudstack"
}

variable "edition" {
  description = "light, or pro: adds scans, governance and OPA policies."
  type        = string
  default     = "light"
}

variable "image_registry" {
  type    = string
  default = "docker.io/d10s0vsky"
}

variable "image_tag" {
  type    = string
  default = "4.0.0"
}

variable "api_env" {
  description = "More settings for the API, such as SLD_SSO_GOOGLE_CLIENT_ID."
  type        = map(string)
  default     = {}
}

variable "deletion_protection" {
  description = "Set it to false, and apply, before destroying the install."
  type        = bool
  default     = true
}

variable "region" {
  type    = string
  default = "eu-west-1"
}

variable "public_url" {
  description = "Address people open, such as https://cloudstack.example.com. Point its DNS at the load_balancer output."
  type        = string
  validation {
    condition     = startswith(var.public_url, "https://")
    error_message = "The portal is served over https only."
  }
}

variable "certificate_arn" {
  description = "ACM certificate for that address, in the same region."
  type        = string
}

variable "database_class" {
  type    = string
  default = "db.t4g.small"
}

variable "redis_node_type" {
  type    = string
  default = "cache.t4g.micro"
}
