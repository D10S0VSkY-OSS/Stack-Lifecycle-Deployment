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

variable "subscription_id" { type = string }

variable "location" {
  type    = string
  default = "westeurope"
}

variable "public_url" {
  description = "Your own domain, such as https://cloudstack.example.com. Empty: the azurecontainerapps.io address."
  type        = string
  default     = ""
}

variable "database_sku" {
  type    = string
  default = "B_Standard_B1ms"
}
