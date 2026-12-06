# Secrets the app reads from its environment (the .env names, see .env.sample). Terraform knows which ones exist:
# every entry of var.app_secrets becomes a Secrets Manager secret, ECS injects it into the api containers under
# the same env var name, and the task execution role may read it. Values never appear in the repository: the secret
# is created with a placeholder and Terraform ignores later changes, so the real value is set once by hand:
#   aws secretsmanager put-secret-value --secret-id hif/resend-api-key --secret-string '<value>'
# then `scripts/deploy.sh --skip-terraform` rolls the api onto it. To add one, add an entry to var.app_secrets.
resource "aws_secretsmanager_secret" "app" {
  for_each                = var.app_secrets
  name                    = "${local.name}/${each.value}"
  description             = "${each.key} for the api containers (value set by hand)"
  recovery_window_in_days = var.secret_recovery_window_days
  lifecycle {
    prevent_destroy = true # the value cannot be regenerated from this repository
  }
}

resource "aws_secretsmanager_secret_version" "app" {
  for_each      = var.app_secrets
  secret_id     = aws_secretsmanager_secret.app[each.key].id
  secret_string = "not-set-yet"
  lifecycle {
    ignore_changes = [secret_string]
  }
}

moved {
  from = aws_secretsmanager_secret.resend
  to   = aws_secretsmanager_secret.app["RESEND_API_KEY"]
}

moved {
  from = aws_secretsmanager_secret_version.resend
  to   = aws_secretsmanager_secret_version.app["RESEND_API_KEY"]
}

# VELUM_LABS_API_KEY was renamed to the name the code reads (PLATFORM_VELUM_API_KEY): keep the secret, do not recreate it.
moved {
  from = aws_secretsmanager_secret.app["VELUM_LABS_API_KEY"]
  to   = aws_secretsmanager_secret.app["PLATFORM_VELUM_API_KEY"]
}

moved {
  from = aws_secretsmanager_secret_version.app["VELUM_LABS_API_KEY"]
  to   = aws_secretsmanager_secret_version.app["PLATFORM_VELUM_API_KEY"]
}

locals {
  app_secret_env = [for name, secret in aws_secretsmanager_secret.app : { name = name, valueFrom = secret.arn }]
}
