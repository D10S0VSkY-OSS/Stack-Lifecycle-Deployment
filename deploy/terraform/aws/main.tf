# Stack Lifecycle Deployment on AWS: one ECS service on Fargate per component, RDS, ElastiCache and an
# S3 bucket for states. Services find each other by name through Service Connect.

locals {
  services = module.platform.services
  ports    = { for name, service in local.services : name => service.port if service.port != null }
}

module "platform" {
  source         = "../platform"
  edition        = var.edition
  image_registry = var.image_registry
  image_tag      = var.image_tag
  public_url     = var.public_url
  api_env        = var.api_env
  redis_host     = aws_elasticache_cluster.this.cache_nodes[0].address
  urls = {
    api          = "http://api:8000"
    remote_state = "http://remote-state:8080"
    mcp          = "http://mcp:9009"
    opa          = "http://opa:8181"
  }
  database = {
    host = aws_db_instance.this.address
    port = 5432
    name = "cloudstack"
    user = "cloudstack"
  }
  state_env = {
    SLD_STORAGE_BACKEND = "s3"
    SLD_BUCKET          = aws_s3_bucket.states.bucket
    AWS_DEFAULT_REGION  = var.region
  }
}

resource "aws_ecs_cluster" "this" {
  name = var.name
}

resource "aws_service_discovery_http_namespace" "this" {
  name = var.name
}

resource "aws_cloudwatch_log_group" "this" {
  for_each          = local.services
  name              = "/${var.name}/${each.key}"
  retention_in_days = 30
}

resource "aws_ecs_task_definition" "this" {
  for_each                 = local.services
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu * 1024
  memory                   = each.value.memory * 1024
  execution_role_arn       = aws_iam_role.execution.arn
  # Only remote-state reads the bucket; the API's role only opens ECS Exec. Jobs use the
  # cloud account of each project, never an identity of the platform.
  task_role_arn = lookup({ remote-state = aws_iam_role.states.arn, api = aws_iam_role.exec.arn }, each.key, null)

  ephemeral_storage {
    size_in_gib = 30
  }

  container_definitions = jsonencode([{
    name        = each.key
    image       = each.value.image
    entryPoint  = [each.value.command[0]]
    command     = slice(each.value.command, 1, length(each.value.command))
    essential   = true
    stopTimeout = 120 # the most Fargate gives a running job to finish
    portMappings = each.value.port == null ? [] : [{
      name = each.key, containerPort = each.value.port, protocol = "tcp"
    }]
    environment = [for key, value in each.value.env : { name = key, value = value }]
    secrets = [for key, secret in each.value.secrets : {
      name = key, valueFrom = "${aws_secretsmanager_secret.this.arn}:${secret}::"
    }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.this[each.key].name
        awslogs-region        = var.region
        awslogs-stream-prefix = each.key
      }
    }
  }])

  depends_on = [aws_secretsmanager_secret_version.this]
}

resource "aws_ecs_service" "this" {
  for_each        = local.services
  name            = each.key
  cluster         = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.this[each.key].arn
  desired_count   = 1
  launch_type     = "FARGATE"
  # A shell in the API, to create the first administrator.
  enable_execute_command = each.key == "api"
  # The old task stops first: two API versions must not migrate at once, and two
  # schedulers are no use.
  deployment_minimum_healthy_percent = each.key == "web" ? 100 : 0
  deployment_maximum_percent         = each.key == "web" ? 200 : 100
  health_check_grace_period_seconds  = each.key == "web" ? 60 : null

  network_configuration {
    subnets         = aws_subnet.private[*].id
    security_groups = [aws_security_group.services.id]
  }

  service_connect_configuration {
    enabled   = true
    namespace = aws_service_discovery_http_namespace.this.arn

    dynamic "service" {
      for_each = each.value.port == null ? [] : [each.value.port]
      content {
        port_name = each.key
        client_alias {
          dns_name = each.key
          port     = service.value
        }
        timeout { # live logs and the assistant keep a response open
          idle_timeout_seconds        = 3600
          per_request_timeout_seconds = 0
        }
      }
    }
  }

  dynamic "load_balancer" {
    for_each = each.key == "web" ? [1] : []
    content {
      target_group_arn = aws_lb_target_group.web.arn
      container_name   = "web"
      container_port   = local.ports["web"]
    }
  }

  depends_on = [aws_lb_listener.https, aws_iam_role_policy.execution, aws_nat_gateway.this]
}

# --- Secrets and roles --------------------------------------------------------------------

resource "aws_secretsmanager_secret" "this" {
  name = "${var.name}/platform"
}

resource "aws_secretsmanager_secret_version" "this" {
  secret_id     = aws_secretsmanager_secret.this.id
  secret_string = jsonencode(module.platform.secrets)
}

data "aws_iam_policy_document" "tasks" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${var.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.tasks.json
}

resource "aws_iam_role_policy" "execution" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "secretsmanager:GetSecretValue"
        Resource = aws_secretsmanager_secret.this.arn
      },
      {
        Effect   = "Allow"
        Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
        Resource = [for group in aws_cloudwatch_log_group.this : "${group.arn}:*"]
      },
    ]
  })
}

resource "aws_iam_role" "states" {
  name               = "${var.name}-remote-state"
  assume_role_policy = data.aws_iam_policy_document.tasks.json
}

resource "aws_iam_role_policy" "states" {
  role = aws_iam_role.states.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = "${aws_s3_bucket.states.arn}/*"
      },
      { # without it S3 answers 403, not 404, for a state that does not exist yet
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.states.arn
      },
    ]
  })
}

resource "aws_iam_role" "exec" {
  name               = "${var.name}-api"
  assume_role_policy = data.aws_iam_policy_document.tasks.json
}

resource "aws_iam_role_policy" "exec" {
  role = aws_iam_role.exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = [
        "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel",
        "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel",
      ]
      Resource = "*"
    }]
  })
}
