# Every variable has a default so `terraform apply` needs no flags. Values marked "HIF-6" mirror the
# containers built from apps/ and compose.yaml; if those change, change the default here.

variable "region" {
  description = "AWS region."
  type        = string
  default     = "us-east-1"
}

variable "project_tag" {
  description = "Value of the Project tag on every resource this stack creates (provider default_tags). Filter by it in the AWS console and Cost Explorer."
  type        = string
  default     = "hackathon-infra-futuro"
}
variable "project" {
  description = "Prefix of every resource name (hif-...)."
  type        = string
  default     = "hif"
}

variable "domain_name" {
  description = "Public DNS name delegated to the Route 53 zone this stack creates. Each app is served at <subdomain>.<domain_name>, or at domain_name itself when its subdomain is empty. Changing it is a one-line change here."
  type        = string
  default     = "territoria.hedgie.cl"
}

variable "apps" {
  description = "Apps to host. Each gets <app>-api and <app>-web images, ECS services, target groups and the host <subdomain>.<domain_name> (the bare domain_name when subdomain is empty; at most one app may do that). priority is the ALB listener rule priority; use a distinct multiple of 10 (the api rule uses it, the web rule uses priority + 1). Keys: lowercase letters/digits, at most 12 characters (target group names are hif-<app>-api, 32 characters max)."
  type        = map(object({ priority = number, subdomain = string }))
  default = {
    platform = { priority = 10, subdomain = "" }
    # citizen  = { priority = 20, subdomain = "ciudadania" } # parked (ADR-0022): move archive/citizen back to apps/citizen, uncomment, deploy
  }

  validation {
    condition     = alltrue([for k in keys(var.apps) : can(regex("^[a-z][a-z0-9]{0,11}$", k))])
    error_message = "App keys must be lowercase letters or digits, start with a letter, and be at most 12 characters."
  }
  validation {
    # The api rule uses priority, the web rule priority + 1: no two apps may use the same or adjacent numbers.
    condition = alltrue([
      for a in values(var.apps) : length([for b in values(var.apps) : b if abs(b.priority - a.priority) <= 1]) == 1
    ])
    error_message = "App priorities must differ by at least 2 (each app uses priority and priority + 1)."
  }
  validation {
    condition     = alltrue([for a in values(var.apps) : can(regex("^([a-z][a-z0-9-]{0,30})?$", a.subdomain))]) && length(distinct([for a in values(var.apps) : a.subdomain])) == length(var.apps)
    error_message = "Each app needs a distinct subdomain: lowercase letters, digits and hyphens, or empty for the bare domain."
  }
}

variable "vpc_cidr" {
  description = "CIDR of the new VPC. Public subnets use /24 blocks 0 and 1, private subnets /24 blocks 10 and 11."
  type        = string
  default     = "10.20.0.0/16"
}

variable "private_namespace" {
  description = "AWS Cloud Map private DNS namespace. The database is reachable at db.<private_namespace>."
  type        = string
  default     = "hif.local"
}

variable "db_image_tag" {
  description = "Tag of the database image in the hif-db ECR repository, built from packages/db/postgis (PostgreSQL 18 + PostGIS on arm64). The official postgis/postgis:18-* images are amd64 only."
  type        = string
  default     = "latest"
}
variable "cpu_architecture" {
  description = "CPU architecture of every task and of every image pushed to ECR: ARM64 (Graviton, matches the team's Macs) or X86_64."
  type        = string
  default     = "ARM64"
  validation {
    condition     = contains(["ARM64", "X86_64"], var.cpu_architecture)
    error_message = "cpu_architecture must be ARM64 or X86_64."
  }
}

variable "db_name" {
  description = "Database name (DB_NAME for the apps, POSTGRES_DB for the db container). HIF-6: .env.sample."
  type        = string
  default     = "hif"
}

variable "db_user" {
  description = "Database user (DB_USER for the apps, POSTGRES_USER for the db container). HIF-6: .env.sample."
  type        = string
  default     = "hif"
}

variable "db_port" {
  description = "PostgreSQL port."
  type        = number
  default     = 5432
}

variable "db_cpu" {
  description = "Fargate CPU units for the db task (1024 = 1 vCPU)."
  type        = number
  default     = 1024
}

variable "db_memory" {
  description = "Fargate memory (MiB) for the db task."
  type        = number
  default     = 2048
}

variable "api_port" {
  description = "Container port of every backend. HIF-6: apps/platform/api/Dockerfile (uvicorn)."
  type        = number
  default     = 8000
}

variable "web_port" {
  description = "Container port of every frontend. HIF-6: apps/platform/web/Dockerfile (nginx-unprivileged)."
  type        = number
  default     = 8080
}

variable "api_health_path" {
  description = "Backend health endpoint (target group and container check). HIF-6: returns 503 while the database is unreachable."
  type        = string
  default     = "/api/health"
}

variable "web_health_path" {
  description = "Frontend health endpoint (target group and container check). HIF-6: nginx template."
  type        = string
  default     = "/healthz"
}

variable "api_cpu" {
  description = "Fargate CPU units for each backend task."
  type        = number
  default     = 512
}

variable "api_memory" {
  description = "Fargate memory (MiB) for each backend task."
  type        = number
  default     = 1024
}

variable "web_cpu" {
  description = "Fargate CPU units for each frontend task."
  type        = number
  default     = 512
}

variable "web_memory" {
  description = "Fargate memory (MiB) for each frontend task."
  type        = number
  default     = 1024
}

variable "web_api_upstream" {
  description = "Value of API_UPSTREAM in the frontend containers. HIF-6's nginx template needs it to start, but the ALB sends /api/* straight to the backend, so this proxy is never used. See ADR-0017."
  type        = string
  default     = "127.0.0.1:8000"
}

variable "image_tag" {
  description = "Image tag used by the task definitions Terraform registers. CI pushes <commit sha> and latest."
  type        = string
  default     = "latest"
}

variable "app_desired_count" {
  description = "Initial number of tasks per api/web service. CI or the console may change it later; Terraform ignores the task definition revision, not the count."
  type        = number
  default     = 1
}

variable "migrate_app" {
  description = "App whose api image runs the one-off migration task. HIF-6 has no separate migration image: the api image carries Alembic."
  type        = string
  default     = "platform"

  validation {
    condition     = contains(keys(var.apps), var.migrate_app)
    error_message = "migrate_app must be one of the keys of var.apps."
  }
}

variable "migrate_command" {
  description = "Command of the one-off migration task."
  type        = list(string)
  default     = ["alembic", "upgrade", "head"]
}

variable "docparse_port" {
  description = "Port of the docparse service (ADR-0032), reachable as docparse.<private_namespace> from the backend tasks."
  type        = number
  default     = 8090
}

variable "docparse_cpu" {
  description = "Fargate CPU units for each docparse task. DOCPARSE_NUM_THREADS follows it (one thread per vCPU)."
  type        = number
  default     = 2048
}

variable "docparse_memory" {
  description = "Fargate memory (MiB) for each docparse task: docling's layout and table models, OCR and the PDF backend."
  type        = number
  default     = 16384
}

variable "docparse_desired_count" {
  description = "Initial number of docparse tasks. Terraform ignores later changes: scale with aws ecs update-service --desired-count (the bulk parse, HIF-244)."
  type        = number
  default     = 1
}

variable "documents_cpu" {
  description = "Fargate CPU units for the one-off documents task (python -m hif_documents: parse worker, SSM tunnel)."
  type        = number
  default     = 256
}

variable "documents_memory" {
  description = "Fargate memory (MiB) for the one-off documents task."
  type        = number
  default     = 1024
}

variable "seia_fetcher_cpu" {
  description = "Fargate CPU units for the seia-fetcher worker (HIF-252, ADR-0036): a headless Firefox plus the fetch loop."
  type        = number
  default     = 1024
}

variable "seia_fetcher_memory" {
  description = "Fargate memory (MiB) for the seia-fetcher worker: Firefox needs the room."
  type        = number
  default     = 2048
}

variable "ecr_keep_images" {
  description = "Images kept per ECR repository by the lifecycle policy."
  type        = number
  default     = 10
}

variable "ecr_force_delete" {
  description = "Let terraform destroy delete ECR repositories that still hold images (hackathon default)."
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention for every service."
  type        = number
  default     = 14
}

variable "alb_deletion_protection" {
  description = "Deletion protection of the load balancer (off for the hackathon)."
  type        = bool
  default     = false
}

variable "secret_recovery_window_days" {
  description = "Recovery window of the DB password secret. 0 deletes it immediately, so destroy followed by apply is not blocked by a pending deletion."
  type        = number
  default     = 0
}

variable "efs_backup_enabled" {
  description = "Daily AWS Backup of the database file system (EFS automatic backups, 35-day retention)."
  type        = bool
  default     = true
}

variable "enable_execute_command" {
  description = "Allow aws ecs execute-command on the tasks (adds SSM permissions to the task roles). On since HIF-244: an SSM port forward through a one-off documents task is how a laptop reaches the private database."
  type        = bool
  default     = true
}

variable "container_insights" {
  description = "Enable CloudWatch Container Insights on the cluster (extra cost)."
  type        = bool
  default     = false
}

variable "cognito_self_signup" {
  description = "Let anyone create an account from the sign-in page (ADR-0029). Off: an operator invites each person (infra/README.md)."
  type        = bool
  default     = false
}

variable "cognito_local_redirect_urls" {
  description = "Extra sign-in and sign-out redirect URLs besides each app's https://<host>/, so a developer can sign in against the real pool from the dev server."
  type        = list(string)
  default     = ["http://localhost:5173/"]
}

variable "cognito_ses_email" {
  description = "Send Cognito's mails (verification code, forgot password, invitation) through this account's SES as \"Territoria <no-responder@<domain_name>>\" (email_sending_account = DEVELOPER). Off: Cognito's default sender. Turn it on only after SES production access is granted (infra/README.md)."
  type        = bool
  default     = false
}

variable "cognito_deletion_protection" {
  description = "Refuse to delete the user pool (deleting it deletes every account)."
  type        = bool
  default     = true
}

variable "auth_subdomain" {
  description = "Cognito's sign-in domain is <auth_subdomain>.<domain_name> (Cognito custom domain, served from CloudFront)."
  type        = string
  default     = "auth"
}

variable "app_secrets" {
  description = "Secrets the api containers read as env vars: env var name => secret name under the project prefix (hif/<name>). Each becomes a Secrets Manager secret created with a placeholder; set the value by hand (infra/app_secrets.tf). Names are the ones in .env.sample."
  type        = map(string)
  default = {
    RESEND_API_KEY = "resend-api-key"
    # Production only: the agents that run in the deployed code. Not in .env or Compose (development).
    PLATFORM_VELUM_API_KEY  = "velum-labs-api-key" # the name the code reads (HIF-109, platform_api.settings)
    PLATFORM_OPENAI_API_KEY = "openai-api-key"     # the name the code reads (HIF-147, platform_api.settings)
  }
}

variable "extra_dns_records" {
  description = "Extra records in the Route 53 zone, for example the SPF/DKIM/MX records Resend asks for to verify the sending domain. name is relative to domain_name (empty = the apex)."
  type = list(object({
    name    = string
    type    = string
    ttl     = optional(number, 300)
    records = list(string)
  }))
  default = []
}

variable "notify_from_local_part" {
  description = "Local part of the From address of notification e-mails (see notify_from_subdomain)."
  type        = string
  default     = "notificaciones"
}

variable "notify_from_subdomain" {
  description = "Subdomain of domain_name verified in Resend; notification e-mails are sent from <notify_from_local_part>@<notify_from_subdomain>.<domain_name>."
  type        = string
  default     = "notifications"
}
