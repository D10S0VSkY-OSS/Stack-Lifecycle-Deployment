# An instance for Ansible to configure next. LocalStack's EC2 is a mock: no machine
# boots, so the SSH address and host key are passed in (locally, the vps-sshd
# container stands in for the instance) and published as outputs with its id.
resource "aws_instance" "this" {
  ami           = var.ami
  instance_type = "t3.nano"
  tags          = { Name = var.name, ManagedBy = "sld" }
}

output "instance_id" {
  value = aws_instance.this.id
}

# On real AWS: aws_instance.this.public_ip, and a host key the instance's user_data
# installs (generated here and output), so Ansible can pin it before the first login.
output "host" {
  value = var.ssh_host
}

output "host_key" {
  value = var.ssh_host_key
}
