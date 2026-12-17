variable "name" {
  description = "Start of the bucket name; AWS adds a unique ending"
  type        = string
  default     = "my-bucket"
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,35}$", var.name))
    error_message = "Lowercase letters, digits and dashes, 2 to 36 characters."
  }
}

variable "region" {
  description = "AWS region"
  type        = string
  default     = "eu-west-1"
}

variable "delete_with_contents" {
  description = "Let Destroy delete the bucket even if it holds files"
  type        = bool
  default     = false
}
