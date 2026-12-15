output "services" {
  description = "name => image, command, port (null: no traffic), cpu, memory (GiB), env and secrets (variable => secret name)."
  value = {
    for name, service in local.services : name => merge(service, {
      image = strcontains(service.image, "/") ? "docker.io/${service.image}" : "${var.image_registry}/${service.image}:${var.image_tag}"
    })
  }
}

output "secrets" {
  description = "secret name => value"
  sensitive   = true
  value = merge(
    { for name, key in random_password.key : name => key.result },
    { secret-vault = replace(replace(random_bytes.vault.base64, "+", "-"), "/", "_") },
  )
}

output "secret_names" {
  value = ["secret-key", "secret-vault", "remote-state-token", "state-token-key", "mcp-delegation-key", "pg-password"]
}
