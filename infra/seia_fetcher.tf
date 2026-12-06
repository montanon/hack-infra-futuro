# seia-fetcher (HIF-252, ADR-0036): the on-demand e-SEIA index fetcher. It consumes the expediente_fetch queue, driving a
# headless Firefox one expediente at a time (at most one page every 4 s). No ports, no load balancer, no task role: it
# talks only to the database and, through the NAT gateway, to seia.sea.gob.cl. It uses the api's security group, which
# the database already admits and which has open egress.
resource "aws_ecs_task_definition" "seia_fetcher" {
  family                   = "${local.name}-seia-fetcher"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.seia_fetcher_cpu
  memory                   = var.seia_fetcher_memory
  execution_role_arn       = aws_iam_role.execution.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  container_definitions = jsonencode([{
    name      = "seia-fetcher"
    image     = "${aws_ecr_repository.image["seia-fetcher"].repository_url}:${var.image_tag}"
    essential = true

    environment = local.db_env
    secrets     = local.db_password_secret

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["seia-fetcher"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "seia-fetcher"
      }
    }
  }])
}

# One worker, stop before start: two would double the request rate to e-SEIA. deploy.sh rolls the family's latest revision.
resource "aws_ecs_service" "seia_fetcher" {
  propagate_tags          = "SERVICE"
  enable_ecs_managed_tags = true
  name                    = "seia-fetcher"
  cluster                 = aws_ecs_cluster.main.id
  task_definition         = aws_ecs_task_definition.seia_fetcher.arn
  launch_type             = "FARGATE"
  desired_count           = 1

  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = false
  }

  lifecycle {
    ignore_changes = [task_definition]
  }

  depends_on = [
    aws_ecs_service.db,
    aws_secretsmanager_secret_version.db,
    aws_iam_role_policy.execution_secret,
  ]
}
