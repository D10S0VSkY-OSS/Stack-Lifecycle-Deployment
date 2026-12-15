output "url" {
  description = "Open it in the browser, once its DNS points at load_balancer."
  value       = var.public_url
}

output "load_balancer" {
  description = "Create a CNAME or alias from your address to this name."
  value       = aws_lb.this.dns_name
}
