locals {
  log_groups = toset(concat(
    ["db", "migrate", "docparse", "documents", "seia-fetcher"],
    [for image in local.images : image],
  ))
}

resource "aws_cloudwatch_log_group" "service" {
  for_each = local.log_groups

  name              = "/ecs/${local.name}/${each.key}"
  retention_in_days = var.log_retention_days
}
