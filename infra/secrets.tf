# The database password is generated here and never appears in the repository. It is stored in
# Secrets Manager (read by the task execution role) and, as with any generated value, in the Terraform
# state (private, encrypted bucket). POSTGRES_PASSWORD only applies when the data directory is first
# initialised: never taint or replace random_password.db once the database holds data.

resource "random_password" "db" {
  length  = 32
  special = false
}

resource "aws_secretsmanager_secret" "db" {
  name                    = "${local.name}/db-password"
  description             = "PostgreSQL password for ${var.db_user}"
  recovery_window_in_days = var.secret_recovery_window_days
}

resource "aws_secretsmanager_secret_version" "db" {
  secret_id     = aws_secretsmanager_secret.db.id
  secret_string = random_password.db.result
}
