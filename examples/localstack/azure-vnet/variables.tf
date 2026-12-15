variable "resource_group" {
  description = "Existing resource group the service principal can write to"
  type        = string
  default     = "sld-poc-rg"
}

variable "name" {
  description = "Virtual network name"
  type        = string
  default     = "sld-poc-vnet"
}

variable "address_space" {
  description = "VNet CIDR; the subnet takes its first /24 (for a /16)"
  type        = string
  default     = "10.90.0.0/16"
}
