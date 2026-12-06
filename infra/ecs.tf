# Cluster, private service discovery and the database. The apps are in ecs_apps.tf.

resource "aws_ecs_cluster" "main" {
  name = local.name

  setting {
    name  = "containerInsights"
    value = var.container_insights ? "enabled" : "disabled"
  }
}

# db.<private_namespace> resolves to the database task's private IP, inside the VPC only.
resource "aws_service_discovery_private_dns_namespace" "main" {
  name = var.private_namespace
  vpc  = aws_vpc.main.id
}

resource "aws_service_discovery_service" "db" {
  name = "db"

  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.main.id
    routing_policy = "MULTIVALUE"

    dns_records {
      type = "A"
      ttl  = 10
    }
  }

  # No health_check_custom_config: AWS stores none for an empty block, so Terraform saw a diff that forces
  # replacing this service on every apply, which would drop db.hif.local while the db task is registered.
}

resource "aws_ecs_task_definition" "db" {
  family                   = "${local.name}-db"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.db_cpu
  memory                   = var.db_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task_db.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = var.cpu_architecture
  }

  volume {
    name = "db"

    efs_volume_configuration {
      file_system_id     = aws_efs_file_system.db.id
      root_directory     = "/"
      transit_encryption = "ENABLED"
    }
  }

  container_definitions = jsonencode([{
    name      = "db"
    image     = "${aws_ecr_repository.image["db"].repository_url}:${var.db_image_tag}"
    essential = true

    # Allow a clean shutdown (fast stop) before ECS kills the container; 120 s is the Fargate maximum.
    stopTimeout = 120

    portMappings = [{ containerPort = var.db_port, protocol = "tcp" }]

    environment = [
      { name = "POSTGRES_DB", value = var.db_name },
      { name = "POSTGRES_USER", value = var.db_user },
      # Image default for PostgreSQL 18, set explicitly: the data directory is a subdirectory created by
      # initdb under the EFS mount, never the mount root.
      { name = "PGDATA", value = "/var/lib/postgresql/18/docker" },
    ]
    secrets = [{ name = "POSTGRES_PASSWORD", valueFrom = aws_secretsmanager_secret.db.arn }]

    mountPoints = [{
      sourceVolume  = "db"
      containerPath = "/var/lib/postgresql"
      readOnly      = false
    }]

    healthCheck = {
      command     = ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U $POSTGRES_USER -d $POSTGRES_DB"]
      interval    = 10
      timeout     = 5
      retries     = 10
      startPeriod = 120
    }

    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service["db"].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}

# One task, stop before start: two postmasters must never share the data directory.
# Every deploy or restart of the database therefore takes it down for a short time. See ADR-0017.
resource "aws_ecs_service" "db" {
  propagate_tags          = "SERVICE" # the running tasks carry the service's tags (Project, ManagedBy)
  enable_ecs_managed_tags = true
  name                    = "db"
  cluster                 = aws_ecs_cluster.main.id
  task_definition         = aws_ecs_task_definition.db.arn
  launch_type             = "FARGATE"
  desired_count           = 1

  deployment_minimum_healthy_percent = 0
  deployment_maximum_percent         = 100
  enable_execute_command             = var.enable_execute_command

  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.db.id]
    assign_public_ip = false
  }

  service_registries {
    registry_arn = aws_service_discovery_service.db.arn
  }

  depends_on = [
    aws_efs_mount_target.db,
    aws_secretsmanager_secret_version.db,
    aws_iam_role_policy.execution_secret,
  ]
}
