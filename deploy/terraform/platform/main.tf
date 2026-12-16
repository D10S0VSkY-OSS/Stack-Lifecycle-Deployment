# What Stack Lifecycle Deployment runs, the same in every cloud: image, command, settings and secrets
# of each service. The gcp, aws and azure folders only decide where it runs.

locals {
  pro = var.edition == "pro"

  database = {
    DB_ENGINE   = "postgresql+psycopg"
    DB_HOST     = var.database.host
    DB_PORT     = tostring(var.database.port)
    DB_NAME     = var.database.name
    DB_USERNAME = var.database.user
  }
  broker = { # the managed Redis is the queue in both editions
    BROKER_TYPE        = "redis"
    BROKER_SERVER      = var.redis_host
    BROKER_SERVER_PORT = "6379"
    BROKER_USER        = ""
    BROKER_PASSWD      = ""
  }
  jobs = merge(local.broker, {
    BACKEND_TYPE     = "db+postgresql+psycopg"
    BACKEND_SERVER   = "${var.database.host}:${var.database.port}"
    BACKEND_DB       = var.database.name
    BACKEND_USER     = var.database.user
    SLD_CACHE_SERVER = var.redis_host
    SLD_REMOTE_STATE = var.urls.remote_state
  }, local.pro ? { SLD_OPA_URL = var.urls.opa, SLD_OPA_TIMEOUT = "5" } : {})
  jobs_secrets = {
    BACKEND_PASSWD   = "pg-password"
    SLD_SECRET_KEY   = "secret-key"
    SLD_SECRET_VAULT = "secret-vault"
  }

  api = merge(local.database, local.jobs, {
    SLD_CLAUDE_CODE_MCP_URL = "${var.urls.mcp}/mcp"
    SLD_SCAN_RESULTS_URL    = "redis://${var.redis_host}/0"
    SLD_SCAN_WORKER         = tostring(local.pro)
    SLD_SSO_WEB_URL         = var.public_url
    SLD_SSO_SIGNUP          = "false"
  }, var.api_env)
  api_secrets = merge(local.jobs_secrets, {
    DB_PASS                = "pg-password"
    SLD_REMOTE_STATE_TOKEN = "remote-state-token"
    SLD_STATE_TOKEN_KEY    = "state-token-key"
    SLD_MCP_DELEGATION_KEY = "mcp-delegation-key"
  })

  light = {
    web = {
      image   = "sld-web", command = ["node", "server.js"], port = 3100, cpu = 0.25, memory = 0.5
      env     = { API_BASE_URL = var.urls.api, SLD_WEB_URL = var.public_url }
      secrets = {}
    }
    api = {
      image   = "sld-api", port = 8000, cpu = 0.5, memory = 1
      command = ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
      env     = local.api
      secrets = local.api_secrets
    }
    schedule = {
      image   = "sld-api", port = null, cpu = 0.25, memory = 0.5
      command = ["python", "-m", "celery", "-A", "src.scheduler.infrastructure.beat", "worker", "-B", "-Q", "sld-schedules", "-c", "1", "-s", "/tmp/celerybeat-schedule", "--loglevel=INFO"]
      env     = local.api
      secrets = local.api_secrets
    }
    worker = {
      image   = "sld-worker", port = null, cpu = 2, memory = 4
      command = ["celery", "--app", "src.worker.tasks.terraform_worker", "worker", "--loglevel=info", "-c", "4", "-E", "-Q", "any,squad,squad1,squad2"]
      # No Docker here: jobs run inside the worker, next to the vault key. Whoever may
      # deploy can read the stored credentials. Right for one trusted team.
      env     = merge(local.jobs, { SLD_JOB_RUNNER = "inline", SLD_GIT_TMOUT = "300" })
      secrets = local.jobs_secrets
    }
    remote-state = {
      image   = "sld-remote-state", port = 8080, cpu = 0.25, memory = 0.5
      command = ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
      env     = var.state_env
      secrets = merge({
        SLD_REMOTE_STATE_TOKEN = "remote-state-token"
        SLD_STATE_TOKEN_KEY    = "state-token-key"
      }, var.state_secrets)
    }
    mcp = {
      image   = "sld-mcp", command = ["python", "server.py"], port = 9009, cpu = 0.25, memory = 0.5
      env     = merge(local.database, { SLD_API_URL = var.urls.api })
      secrets = { DB_PASS = "pg-password", SLD_MCP_DELEGATION_KEY = "mcp-delegation-key" }
    }
  }

  extra = {
    scanner = {
      image   = "sld-scanner", port = null, cpu = 2, memory = 4
      command = ["celery", "-A", "worker.celery_app", "worker", "-Q", "scans", "-l", "info", "--concurrency", "1"]
      env     = merge(local.database, local.broker, { BACKEND_SERVER = var.redis_host })
      secrets = { DB_PASS = "pg-password", SLD_SECRET_VAULT = "secret-vault" }
    }
    opa = {
      image   = "openpolicyagent/opa:1.10.1-static", port = 8181, cpu = 0.25, memory = 0.5
      command = ["/opa", "run", "--server", "--addr=0.0.0.0:8181", "--log-level=error"]
      env     = {}
      secrets = {}
    }
  }

  services = merge(local.light, { for name, service in local.extra : name => service if local.pro })
}

# Kept in the Terraform state: store it in a private, encrypted backend.
resource "random_password" "key" {
  for_each = toset(["secret-key", "remote-state-token", "state-token-key", "mcp-delegation-key", "pg-password"])
  length   = 48
  special  = false
}

resource "random_bytes" "vault" {
  length = 32

  lifecycle {
    prevent_destroy = true # a new one makes every stored cloud credential unreadable
  }
}
