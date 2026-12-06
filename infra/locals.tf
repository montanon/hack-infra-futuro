data "aws_caller_identity" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  name = var.project

  azs = slice(data.aws_availability_zones.available.names, 0, 2)

  # One ECR repository per image: hif-<app>-api and hif-<app>-web.
  images = toset(flatten([for app in keys(var.apps) : ["${app}-api", "${app}-web"]]))

  # The bare domain when subdomain is empty (platform), otherwise <subdomain>.<domain>.
  app_hosts = { for app, cfg in var.apps : app => cfg.subdomain == "" ? var.domain_name : "${cfg.subdomain}.${var.domain_name}" }
  # ECR: one repository per app image, plus the database and docparse images.
  ecr_repositories = setunion(local.images, ["db", "docparse", "seia-fetcher"])

  # Plain env vars of every container that talks to the database (HIF-6: hif_db.settings, prefix DB_).
  db_env = [
    { name = "DB_HOST", value = "db.${var.private_namespace}" },
    { name = "DB_PORT", value = tostring(var.db_port) },
    { name = "DB_NAME", value = var.db_name },
    { name = "DB_USER", value = var.db_user },
  ]

  db_password_secret = [
    { name = "DB_PASSWORD", valueFrom = aws_secretsmanager_secret.db.arn },
  ]
}
