# Stack Lifecycle Deployment on Google Cloud: Cloud Run services for what answers requests, Cloud Run
# worker pools for what reads the queue, Cloud SQL, Memorystore and a bucket for states.

data "google_project" "this" {
  depends_on = [google_project_service.api]
}

resource "google_project_service" "api" {
  for_each = toset([
    "run", "compute", "sqladmin", "redis", "secretmanager", "servicenetworking", "storage",
  ])
  service            = "${each.value}.googleapis.com"
  disable_on_destroy = false
}

locals {
  # Cloud Run's own address is known before the service exists, so nothing is circular.
  url        = { for name in ["web", "api", "remote-state", "mcp", "opa"] : name => "https://${var.name}-${name}-${data.google_project.this.number}.${var.region}.run.app" }
  public_url = coalesce(var.public_url, local.url["web"])
  services   = module.platform.services
  http       = { for name, service in local.services : name => service if service.port != null }
  workers    = { for name, service in local.services : name => service if service.port == null }
}

module "platform" {
  source         = "../platform"
  edition        = var.edition
  image_registry = var.image_registry
  image_tag      = var.image_tag
  public_url     = local.public_url
  api_env        = var.api_env
  redis_host     = google_redis_instance.this.host
  urls = {
    api          = local.url["api"]
    remote_state = local.url["remote-state"]
    mcp          = local.url["mcp"]
    opa          = local.url["opa"]
  }
  database = {
    host = google_sql_database_instance.this.private_ip_address
    port = 5432
    name = google_sql_database.this.name
    user = "cloudstack"
  }
  state_env = { SLD_STORAGE_BACKEND = "gcp", SLD_BUCKET = google_storage_bucket.states.name }
}

# --- Identities: one per service, so only remote-state reaches the bucket -----------------

resource "google_service_account" "this" {
  for_each   = local.services
  account_id = "${var.name}-${each.key}"
}

resource "google_secret_manager_secret" "this" {
  for_each   = toset(module.platform.secret_names)
  secret_id  = "${var.name}-${each.value}"
  depends_on = [google_project_service.api]

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_version" "this" {
  for_each    = google_secret_manager_secret.this
  secret      = each.value.id
  secret_data = module.platform.secrets[each.key]
}

resource "google_secret_manager_secret_iam_member" "this" {
  for_each = merge([
    for name, service in local.services : {
      for secret in toset(values(service.secrets)) : "${name}/${secret}" => { service = name, secret = secret }
    }
  ]...)
  secret_id = google_secret_manager_secret.this[each.value.secret].id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.this[each.value.service].member
}

resource "google_storage_bucket" "states" {
  name                        = "${var.project_id}-${var.name}-states"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = true
  }
}

resource "google_storage_bucket_iam_member" "states" {
  bucket = google_storage_bucket.states.name
  role   = "roles/storage.objectAdmin"
  member = google_service_account.this["remote-state"].member
}

# --- Cloud Run ----------------------------------------------------------------------------

resource "google_cloud_run_v2_service" "this" {
  for_each            = local.http
  name                = "${var.name}-${each.key}"
  location            = var.region
  ingress             = each.key == "web" ? "INGRESS_TRAFFIC_ALL" : "INGRESS_TRAFFIC_INTERNAL_ONLY"
  deletion_protection = var.deletion_protection
  # Each service signs its own callers in; the internal ones are closed to the internet.
  invoker_iam_disabled = true

  template {
    service_account = google_service_account.this[each.key].email
    timeout         = "3600s" # live logs and the assistant stream

    scaling {
      min_instance_count = 1
      # One API instance migrates the database; OPA keeps the policies in memory.
      max_instance_count = each.key == "web" ? 3 : 1
    }

    vpc_access {
      egress = "ALL_TRAFFIC" # internal services only accept calls that come from the VPC
      network_interfaces {
        network    = google_compute_network.this.id
        subnetwork = google_compute_subnetwork.this.id
      }
    }

    containers {
      image   = each.value.image
      command = [each.value.command[0]]
      args    = slice(each.value.command, 1, length(each.value.command))

      ports {
        container_port = each.value.port
      }
      resources {
        limits   = { cpu = tostring(max(1, each.value.cpu)), memory = "${max(0.5, each.value.memory) * 1024}Mi" }
        cpu_idle = each.key == "web"
      }
      startup_probe {
        period_seconds    = 5
        failure_threshold = 48
        tcp_socket {
          port = each.value.port
        }
      }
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
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.this[env.value].secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_version.this, google_secret_manager_secret_iam_member.this,
    google_sql_user.this, google_compute_router_nat.this,
  ]
}

resource "google_cloud_run_v2_worker_pool" "this" {
  for_each            = local.workers
  name                = "${var.name}-${each.key}"
  location            = var.region
  deletion_protection = var.deletion_protection

  scaling {
    manual_instance_count = 1
  }

  template {
    service_account = google_service_account.this[each.key].email

    vpc_access {
      egress = "ALL_TRAFFIC"
      network_interfaces {
        network    = google_compute_network.this.id
        subnetwork = google_compute_subnetwork.this.id
      }
    }

    containers {
      image   = each.value.image
      command = [each.value.command[0]]
      args    = slice(each.value.command, 1, length(each.value.command))

      resources {
        limits = { cpu = tostring(max(1, each.value.cpu)), memory = "${each.value.memory * 1024}Mi" }
      }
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
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.this[env.value].secret_id
              version = "latest"
            }
          }
        }
      }
    }
  }

  depends_on = [google_cloud_run_v2_service.this] # the API creates the tables first
}
