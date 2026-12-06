# Guards (ADR-0038): resources that no apply of the stack may delete, even from a branch whose code no longer
# declares them. An explicit Deny wins over AdministratorAccess. Updates stay allowed, so deploy.sh can still push
# images and roll the services. To delete a guarded resource on purpose, remove it from this root first.

data "aws_caller_identity" "current" {}

locals {
  account = data.aws_caller_identity.current.account_id
  guarded = {
    service    = "arn:aws:ecs:${var.region}:${local.account}:service/${var.project}/seia-fetcher"
    repository = "arn:aws:ecr:${var.region}:${local.account}:repository/${var.project}-seia-fetcher"
    log_group  = "arn:aws:logs:${var.region}:${local.account}:log-group:/ecs/${var.project}/seia-fetcher"
  }
}

data "aws_iam_policy_document" "repository" {
  statement {
    sid     = "NeverDeleteTheWorkerRepository"
    effect  = "Deny"
    actions = ["ecr:DeleteRepository", "ecr:DeleteRepositoryPolicy"]

    principals {
      type        = "*"
      identifiers = ["*"]
    }
  }
}

resource "aws_ecr_repository_policy" "seia_fetcher" {
  repository = "${var.project}-seia-fetcher"
  policy     = data.aws_iam_policy_document.repository.json
}

data "aws_iam_policy_document" "deny_delete" {
  statement {
    sid       = "NeverDeleteTheSeiaFetcher"
    effect    = "Deny"
    actions   = ["ecs:DeleteService", "ecr:DeleteRepository", "logs:DeleteLogGroup"]
    resources = [local.guarded.service, local.guarded.repository, local.guarded.log_group, "${local.guarded.log_group}:*"]
  }
}

resource "aws_iam_user_policy" "deny_delete" {
  for_each = var.deploy_users
  name     = "deny-delete-seia-fetcher"
  user     = each.value
  policy   = data.aws_iam_policy_document.deny_delete.json
}
