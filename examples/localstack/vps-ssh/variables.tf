variable "message" {
  type    = string
  default = "hello from SLD"
  validation {
    condition     = can(regex("^[A-Za-z0-9 .,_-]{1,200}$", var.message))
    error_message = "message: letters, digits, spaces and . , _ - only (it goes into a shell)."
  }
}

# Set by SLD from the ssh cloud account (TF_VAR_sld_ssh_*); never set them by hand.
variable "sld_ssh_host" {
  type    = string
  default = ""
}

variable "sld_ssh_port" {
  type    = number
  default = 22
}

variable "sld_ssh_user" {
  type    = string
  default = ""
}

variable "sld_ssh_private_key_file" {
  type    = string
  default = ""
}

variable "sld_ssh_host_key" {
  type    = string
  default = ""
  validation {
    condition     = length(var.sld_ssh_host_key) > 0
    error_message = "No pinned host key: deploy with an ssh cloud account (stack name vps_...)."
  }
}
