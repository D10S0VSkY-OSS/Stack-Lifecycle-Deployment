variable "name" {
  description = "Start of the account name; a unique ending is added"
  type        = string
  default     = "mystorage"
  validation {
    condition     = can(regex("^[a-z0-9]{3,16}$", var.name))
    error_message = "Lowercase letters and digits, 3 to 16 characters."
  }
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "westeurope"
}

variable "replication" {
  description = "Copies of the data: LRS in one building, ZRS in three zones, GRS in two regions"
  type        = string
  default     = "LRS"
  validation {
    condition     = contains(["LRS", "ZRS", "GRS"], var.replication)
    error_message = "One of LRS, ZRS or GRS."
  }
}

variable "allowed_ips" {
  description = "Public addresses or ranges that can reach the files; empty lets in nobody from outside Azure"
  type        = list(string)
  default     = []
}
