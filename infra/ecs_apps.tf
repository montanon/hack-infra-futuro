# Per app: an api service and a web service behind the ALB, plus one shared one-off migration task.
# CI owns the task definition revision of these services (it registers a new revision per commit and
# updates the service), so Terraform ignores it. Container names are fixed for CI: api, web, migrate.

locals {
  app_services = merge(
    { for app in keys(var.apps) : "${app}-api" => { app = app, kind = "api" } },
    { for app in keys(var.apps) : "${app}-web" => { app = app, kind = "web" } },
  )

  api_containers = { for app in keys(var.apps) : app => jsonencode([{
    name      = "api"
    image     = "${aws_ecr_repository.image["${app}-api"].repository_url}:${var.image_tag}"
    essential = true
    # Seconds between SIGTERM and SIGKILL on a deploy (Fargate default 30, maximum 120). A running SEIA evaluation
    # (HIF-219) uses them to save its checkpoint and release its lease before the task stops.
    stopTimeout = 120

    portMappings = [{ containerPort = var.api_port, protocol = "tcp" }]
    environment  = concat(local.db_env, local.auth_env, local.notify_env, local.llm_env, local.object_store_env)
    secrets      = concat(local.db_password_secret, local.app_secret_env)

    healthCheck = {
      command     = ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${var.api_port}${var.api_health_path}', timeout=3)"]
      interval    = 10
      timeout     = 5
      retries     = 10
      startPeriod = 60
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["${app}-api"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }]) }

  web_containers = { for app in keys(var.apps) : app => jsonencode([{
    name      = "web"
    image     = "${aws_ecr_repository.image["${app}-web"].repository_url}:${var.image_tag}"
    essential = true

    portMappings = [{ containerPort = var.web_port, protocol = "tcp" }]
    environment  = [{ name = "API_UPSTREAM", value = var.web_api_upstream }]

    healthCheck = {
      command     = ["CMD", "wget", "-q", "--spider", "http://127.0.0.1:${var.web_port}${var.web_health_path}"]
      interval    = 10
      timeout     = 5
      retries     = 6
      startPeriod = 10
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["${app}-web"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }]) }
}

resource "aws_ecs_task_definition" "app" {
  for_each = local.app_services

  family                   = "${local.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.kind == "api" ? var.api_cpu : var.web_cpu
  memory                   = each.value.kind == "api" ? var.api_memory : var.web_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task_app.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  container_definitions = each.value.kind == "api" ? local.api_containers[each.value.app] : local.web_containers[each.value.app]
}

resource "aws_ecs_service" "app" {
  propagate_tags          = "SERVICE" # the running tasks carry the service's tags (Project, ManagedBy)
  enable_ecs_managed_tags = true
  for_each                = local.app_services

  name            = each.key
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.app[each.key].arn
  launch_type     = "FARGATE"
  desired_count   = var.app_desired_count

  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  health_check_grace_period_seconds  = each.value.kind == "api" ? 120 : 30
  enable_execute_command             = var.enable_execute_command

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [each.value.kind == "api" ? aws_security_group.api.id : aws_security_group.web.id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = each.value.kind == "api" ? aws_lb_target_group.api[each.value.app].arn : aws_lb_target_group.web[each.value.app].arn
    container_name   = each.value.kind
    container_port   = each.value.kind == "api" ? var.api_port : var.web_port
  }

  lifecycle {
    ignore_changes = [task_definition]
  }

  depends_on = [
    aws_lb_listener_rule.api,
    aws_lb_listener_rule.web,
    aws_ecs_service.db,
    aws_secretsmanager_secret_version.db,
    aws_iam_role_policy.execution_secret,
  ]
}

# One-off migration task, run by CI with `aws ecs run-task` (see outputs migrate_run_task_command).
# It reuses the api image of var.migrate_app, as HIF-6 has no separate migration image.
resource "aws_ecs_task_definition" "migrate" {
  family                   = "${local.name}-migrate"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.api_cpu
  memory                   = var.api_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task_app.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  container_definitions = jsonencode([{
    name      = "migrate"
    image     = "${aws_ecr_repository.image["${var.migrate_app}-api"].repository_url}:${var.image_tag}"
    essential = true
    command   = var.migrate_command

    environment = local.db_env
    secrets     = local.db_password_secret

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["migrate"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}
