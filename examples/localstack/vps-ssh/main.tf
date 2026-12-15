# A plain server over SSH, with no cloud provider at all. The deployment's ssh account
# reaches terraform as TF_VAR_sld_ssh_*: the address SLD checked, the port, the user,
# a 0600 key file and the pinned host key. Local only: the compose "VPS" vps-sshd.
terraform {
  required_version = ">= 1.4"
}

resource "terraform_data" "hello" {
  input = var.message
  # A new message writes the file again (provisioners run on create only).
  triggers_replace = [var.message]

  connection {
    type        = "ssh"
    host        = var.sld_ssh_host
    port        = var.sld_ssh_port
    user        = var.sld_ssh_user
    private_key = file(var.sld_ssh_private_key_file)
    # Without host_key terraform accepts whatever key the server shows.
    host_key = var.sld_ssh_host_key
    timeout  = "30s"
  }

  provisioner "remote-exec" {
    inline = ["printf '%s\\n' '${var.message}' > ${local.target_file}"]
  }
}

locals {
  target_file = "/home/${var.sld_ssh_user}/sld-hello.txt"
}

output "file" {
  value = local.target_file
}
