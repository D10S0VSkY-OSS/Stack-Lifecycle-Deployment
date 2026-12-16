# Stack Lifecycle Deployment on Azure: one Container App per component, PostgreSQL Flexible Server and a
# Blob container for states.

locals {
  public_url = coalesce(var.public_url, "https://${var.name}-web.${azurerm_container_app_environment.this.default_domain}")
  services   = module.platform.services
  # Inside the environment every app answers on port 80 under its own name.
  url = { for name in ["api", "remote-state", "mcp", "opa"] : name => "http://${var.name}-${name}" }
}

module "platform" {
  source         = "../platform"
  edition        = var.edition
  image_registry = var.image_registry
  image_tag      = var.image_tag
  public_url     = local.public_url
  api_env        = var.api_env
  redis_host     = "${var.name}-redis"
  urls = {
    api          = local.url["api"]
    remote_state = local.url["remote-state"]
    mcp          = local.url["mcp"]
    opa          = local.url["opa"]
  }
  database = {
    host = azurerm_postgresql_flexible_server.this.fqdn
    port = 5432
    name = azurerm_postgresql_flexible_server_database.this.name
    user = "cloudstack"
  }
  state_env     = { SLD_STORAGE_BACKEND = "azure", SLD_CONTAINER = azurerm_storage_container.states.name }
  state_secrets = { AZURE_STORAGE_CONNECTION_STRING = "storage-connection" }
}

resource "azurerm_resource_group" "this" {
  name     = var.name
  location = var.location
}

resource "azurerm_log_analytics_workspace" "this" {
  name                = var.name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  retention_in_days   = 30
}

resource "azurerm_container_app_environment" "this" {
  name                       = var.name
  resource_group_name        = azurerm_resource_group.this.name
  location                   = azurerm_resource_group.this.location
  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id
  infrastructure_subnet_id   = azurerm_subnet.apps.id

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }

  lifecycle {
    ignore_changes = [infrastructure_resource_group_name]
  }
}

resource "azurerm_container_app" "this" {
  for_each                     = local.services
  name                         = "${var.name}-${each.key}"
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  dynamic "secret" {
    for_each = toset(values(each.value.secrets))
    content {
      name  = secret.value
      value = secret.value == "storage-connection" ? azurerm_storage_account.this.primary_connection_string : module.platform.secrets[secret.value]
    }
  }

  dynamic "ingress" {
    for_each = each.value.port == null ? [] : [each.value.port]
    content {
      target_port                = ingress.value
      external_enabled           = each.key == "web"
      allow_insecure_connections = each.key != "web" # plain http, inside the environment only
      traffic_weight {
        latest_revision = true
        percentage      = 100
      }
    }
  }

  template {
    min_replicas                     = 1
    max_replicas                     = each.key == "web" ? 3 : 1
    termination_grace_period_seconds = 600 # the most Azure gives a running job to finish

    container {
      name    = each.key
      image   = each.value.image
      command = [each.value.command[0]]
      args    = slice(each.value.command, 1, length(each.value.command))
      cpu     = each.value.cpu
      memory  = "${each.value.memory}Gi"

      dynamic "env" {
        for_each = each.value.env
        content {
          name  = env.key
          value = env.value
        }
      }
      dynamic "env" {
        for_each = each.value.secrets
        content {
          name        = env.key
          secret_name = env.value
        }
      }
      dynamic "startup_probe" {
        for_each = each.value.port == null ? [] : [each.value.port]
        content {
          transport               = "TCP"
          port                    = startup_probe.value
          interval_seconds        = 10
          failure_count_threshold = 30
        }
      }
    }
  }

  depends_on = [azurerm_container_app.redis]
}

# shortcut: queued jobs are lost if this container restarts (running ones are not). The
# platform talks to Redis without password or TLS, which Azure's managed one requires;
# move to it when the platform supports both.
resource "azurerm_container_app" "redis" {
  name                         = "${var.name}-redis"
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  ingress {
    transport    = "tcp"
    target_port  = 6379
    exposed_port = 6379
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 1
    max_replicas = 1
    container {
      name   = "redis"
      image  = "docker.io/library/redis:7.4-alpine"
      cpu    = 0.25
      memory = "0.5Gi"
    }
  }
}
