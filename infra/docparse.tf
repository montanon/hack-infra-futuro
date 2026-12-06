# docparse (ADR-0032, HIF-244): the parsing service, private, at docparse.<private_namespace>:<docparse_port>, plus the
# one-off documents task (python -m hif_documents, from the api image) that imports, queues and parses documents.

locals {
  docparse_url = "http://docparse.${var.private_namespace}:${var.docparse_port}"
}

resource "aws_service_discovery_service" "docparse" {
  name = "docparse"

  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.main.id
    routing_policy = "MULTIVALUE"

    dns_records {
      type = "A"
      ttl  = 10
    }
  }

  # No health_check_custom_config: AWS stores none for an empty block, so Terraform would see a diff that forces
  # replacing this service on every apply (as for db in ecs.tf).
}

# No task role: docparse calls no AWS API. It runs offline with its models baked into the image.
resource "aws_ecs_task_definition" "docparse" {
  family                   = "${local.name}-docparse"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.docparse_cpu
  memory                   = var.docparse_memory
  execution_role_arn       = aws_iam_role.execution.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  container_definitions = jsonencode([{
    name      = "docparse"
    image     = "${aws_ecr_repository.image["docparse"].repository_url}:${var.image_tag}"
    essential = true

    portMappings = [{ containerPort = var.docparse_port, protocol = "tcp" }]
    environment = [
      { name = "DOCPARSE_PORT", value = tostring(var.docparse_port) },
      # One thread per vCPU. Not part of config_sha256, so changing the size never invalidates finished parses.
      { name = "DOCPARSE_NUM_THREADS", value = tostring(max(1, floor(var.docparse_cpu / 1024))) },
    ]

    # As the Dockerfile's HEALTHCHECK: loading and warming the models takes minutes.
    healthCheck = {
      command     = ["CMD", "python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:${var.docparse_port}/health', timeout=4)"]
      interval    = 15
      timeout     = 5
      retries     = 5
      startPeriod = 300
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["docparse"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}

# Stop before start: a roll never doubles the Fargate vCPU in use. Terraform owns the task definition (like db); deploy.sh
# rolls the family's latest revision when it pushed a new image.
resource "aws_ecs_service" "docparse" {
  propagate_tags          = "SERVICE" # the running tasks carry the service's tags (Project, ManagedBy)
  enable_ecs_managed_tags = true
  name                    = "docparse"
  cluster                 = aws_ecs_cluster.main.id
  task_definition         = aws_ecs_task_definition.docparse.arn
  launch_type             = "FARGATE"
  desired_count           = var.docparse_desired_count

  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.docparse.id]
    assign_public_ip = false
  }

  service_registries {
    registry_arn = aws_service_discovery_service.docparse.arn
  }

  lifecycle {
    # A bulk parse scales the service with aws ecs update-service --desired-count; Terraform must not undo it.
    ignore_changes = [desired_count]
  }
}

# One-off task, run with `aws ecs run-task` (output documents_run_task_command): one pass of the parse queue by default.
# The api image carries packages/documents; the task_app role may read and write the documents bucket.
resource "aws_ecs_task_definition" "documents" {
  family                   = "${local.name}-documents"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.documents_cpu
  memory                   = var.documents_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task_app.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  container_definitions = jsonencode([{
    name      = "documents"
    image     = "${aws_ecr_repository.image["${var.migrate_app}-api"].repository_url}:${var.image_tag}"
    essential = true
    command   = ["python", "-m", "hif_documents", "parse"]

    environment = concat(local.db_env, local.object_store_env, [{ name = "DOCPARSE_URL", value = local.docparse_url }])
    secrets     = local.db_password_secret

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["documents"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}
