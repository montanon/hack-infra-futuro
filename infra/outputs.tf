output "name_servers" {
  description = "Name servers of the Route 53 zone. Create NS records for the domain with these values at the parent DNS (hedgie.cl)."
  value       = aws_route53_zone.main.name_servers
}

output "app_urls" {
  description = "Public URL of each app."
  value       = { for app, host in local.app_hosts : app => "https://${host}" }
}

output "alb_dns_name" {
  description = "DNS name of the load balancer."
  value       = aws_lb.main.dns_name
}

output "certificate_arn" {
  description = "ACM certificate of the domain and its wildcard."
  value       = aws_acm_certificate_validation.main.certificate_arn
}

output "cluster_name" {
  description = "ECS cluster name."
  value       = aws_ecs_cluster.main.name
}

output "service_names" {
  description = "ECS service names, including the database."
  value       = merge({ for k, s in aws_ecs_service.app : k => s.name }, { db = aws_ecs_service.db.name, docparse = aws_ecs_service.docparse.name, seia-fetcher = aws_ecs_service.seia_fetcher.name })
}

output "task_definition_families" {
  description = "Task definition families. CI starts from `aws ecs describe-task-definition --task-definition <family>`, swaps the image and registers a new revision."
  value = merge(
    { for k, t in aws_ecs_task_definition.app : k => t.family },
    {
      db        = aws_ecs_task_definition.db.family
      migrate   = aws_ecs_task_definition.migrate.family
      docparse  = aws_ecs_task_definition.docparse.family
      documents = aws_ecs_task_definition.documents.family

      seia-fetcher = aws_ecs_task_definition.seia_fetcher.family
    },
  )
}

output "container_names" {
  description = "Container names inside the task definitions (the image to swap is in the container with this name)."
  value       = { api = "api", web = "web", migrate = "migrate", db = "db", docparse = "docparse", documents = "documents", seia-fetcher = "seia-fetcher" }
}

output "private_subnet_ids" {
  description = "Private subnets where every task runs (use them for aws ecs run-task)."
  value       = aws_subnet.private[*].id
}

output "public_subnet_ids" {
  description = "Public subnets (ALB, NAT gateway)."
  value       = aws_subnet.public[*].id
}

output "api_security_group_id" {
  description = "Security group of the backend tasks. Use it for the migration run-task: it may reach the database."
  value       = aws_security_group.api.id
}

output "web_security_group_id" {
  description = "Security group of the frontend tasks."
  value       = aws_security_group.web.id
}

output "ecr_repository_urls" {
  description = "ECR repository URL per image (<app>-api, <app>-web)."
  value       = { for k, r in aws_ecr_repository.image : k => r.repository_url }
}

output "ecr_registry" {
  description = "ECR registry host, for docker login."
  value       = "${data.aws_caller_identity.current.account_id}.dkr.ecr.${var.region}.amazonaws.com"
}

output "execution_role_arn" {
  description = "Task execution role (iam:PassRole for CI)."
  value       = aws_iam_role.execution.arn
}

output "task_role_arns" {
  description = "Task roles (iam:PassRole for CI)."
  value       = { app = aws_iam_role.task_app.arn, db = aws_iam_role.task_db.arn }
}

output "db_host" {
  description = "Private DNS name of the database, resolvable inside the VPC only."
  value       = "db.${var.private_namespace}"
}

output "db_secret_arn" {
  description = "Secrets Manager secret that holds the database password (the value is never output)."
  value       = aws_secretsmanager_secret.db.arn
}

output "migrate_network_configuration" {
  description = "Value of --network-configuration for the migration run-task."
  value       = "awsvpcConfiguration={subnets=[${join(",", aws_subnet.private[*].id)}],securityGroups=[${aws_security_group.api.id}],assignPublicIp=DISABLED}"
}

output "migrate_run_task_command" {
  description = "Command that runs the one-off migration task. Wait for it with aws ecs wait tasks-stopped and check containers[0].exitCode."
  value       = "aws ecs run-task --cluster ${aws_ecs_cluster.main.name} --launch-type FARGATE --task-definition ${aws_ecs_task_definition.migrate.family} --count 1 --network-configuration \"awsvpcConfiguration={subnets=[${join(",", aws_subnet.private[*].id)}],securityGroups=[${aws_security_group.api.id}],assignPublicIp=DISABLED}\""
}

output "docparse_url" {
  description = "URL of the docparse service inside the VPC (DOCPARSE_URL of the documents task)."
  value       = local.docparse_url
}

output "documents_run_task_command" {
  description = "Command that runs one pass of python -m hif_documents parse as a one-off task. Add --overrides to change the command (a worker loop, the SSM tunnel task) or DOCPARSE_URL (a worker pinned to one docparse task). See infra/README.md."
  value       = "aws ecs run-task --cluster ${aws_ecs_cluster.main.name} --launch-type FARGATE --task-definition ${aws_ecs_task_definition.documents.family} --count 1 --network-configuration \"awsvpcConfiguration={subnets=[${join(",", aws_subnet.private[*].id)}],securityGroups=[${aws_security_group.api.id}],assignPublicIp=DISABLED}\""
}

output "cognito_user_pool_id" {
  description = "Cognito user pool the API trusts (ADR-0029)."
  value       = aws_cognito_user_pool.main.id
}

output "cognito_client_id" {
  description = "Public app client of the web app (no secret)."
  value       = aws_cognito_user_pool_client.web.id
}

output "cognito_domain" {
  description = "Host of the managed login pages."
  value       = local.auth_domain
}

output "cognito_invite_command" {
  description = "Invites one person: replace both e-mails. Cognito e-mails them a temporary password."
  value       = "aws cognito-idp admin-create-user --region ${var.region} --user-pool-id ${aws_cognito_user_pool.main.id} --username person@example.com --user-attributes Name=email,Value=person@example.com Name=email_verified,Value=true --desired-delivery-mediums EMAIL"
}
