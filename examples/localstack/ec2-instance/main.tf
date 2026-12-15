# One tiny instance for power off/on: nothing else, so the power plan lists one resource.
resource "aws_instance" "this" {
  ami           = var.ami
  instance_type = "t3.nano"
  tags          = { Name = var.name, Environment = var.environment, ManagedBy = "sld" }
}

output "instance_id" {
  value = aws_instance.this.id
}
