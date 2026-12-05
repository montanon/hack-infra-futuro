# Persistent storage for PostgreSQL. EFS rather than ECS-managed EBS: EBS volumes attached to tasks of a
# service are deleted when the task ends. See ADR-0017.

resource "aws_efs_file_system" "db" {
  creation_token   = "${local.name}-db"
  encrypted        = true
  performance_mode = "generalPurpose"
  throughput_mode  = "elastic"

  tags = { Name = "${local.name}-db" }
}

resource "aws_efs_mount_target" "db" {
  count = length(local.azs)

  file_system_id  = aws_efs_file_system.db.id
  subnet_id       = aws_subnet.private[count.index].id
  security_groups = [aws_security_group.efs.id]
}

resource "aws_efs_backup_policy" "db" {
  file_system_id = aws_efs_file_system.db.id

  backup_policy {
    status = var.efs_backup_enabled ? "ENABLED" : "DISABLED"
  }
}
