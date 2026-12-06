# infra: Terraform for AWS (ECS Fargate)

Decisions and trade-offs: [ADR-0017](../docs/adr/0017-host-on-ecs-fargate-with-postgres-on-efs.md).

## What this creates

Everything is new and prefixed `hif-` in one account and region (default `us-east-1`). Nothing that already exists in
the account is read, imported or changed.

- A VPC with two public subnets (ALB, one NAT gateway) and two private subnets (every ECS task).
- An ECS cluster `hif` on Fargate with one `db` service (`postgis/postgis:18-3.7`, data on EFS, reachable at
  `db.hif.local`) and, per app (`platform`, `citizen`), an `<app>-api` and an `<app>-web` service.
- An ALB: HTTPS with an ACM certificate for the domain and `*.<domain>`, HTTP redirects to HTTPS. On `<app>.<domain>`,
  `/api/*` goes to the backend and everything else to the frontend.
- A Route 53 public hosted zone for the domain, ECR repositories (`hif-<app>-api`, `hif-<app>-web`), a Secrets Manager
  secret with a generated database password, IAM roles, CloudWatch log groups (14 days).
- A one-off task definition `hif-migrate` that runs Alembic.

Two roots: `infra/bootstrap/` creates only the S3 bucket for the state (local state); `infra/` is the stack (state in
that bucket).

## Prerequisites

- Terraform 1.11 or later (`use_lockfile` needs it).
- AWS credentials in `.awscredentials` at the repo root (git-ignored), as lines of `export NAME=value`.
- `dig` to check the DNS delegation.

## 1. Bootstrap (once)

From the repo root:

```sh
eval "$(cat .awscredentials)"
cd infra/bootstrap
terraform init
terraform apply
terraform output -raw backend_hcl > ../backend.hcl
```

The bucket is named `hif-tfstate-<account id>`; the account id comes from your credentials, it is not in the repo.
Bootstrap keeps its state in `infra/bootstrap/terraform.tfstate` (git-ignored). Keep that file safe: if it is lost,
run `terraform init` again and import the bucket and its companion resources (`terraform import
aws_s3_bucket.state hif-tfstate-<account id>`, and the same for each `aws_s3_bucket_*` resource in `main.tf`). The
bucket has `prevent_destroy`.

## 2. Initialise the stack

```sh
cd ..   # infra/
terraform init -backend-config=backend.hcl
```

`backend.hcl` holds only the bucket name (`backend.hcl.example` shows the shape). It is git-ignored.

## 3. First apply, in two steps

ACM validates the certificate with DNS records in the new zone, which only works once the domain is delegated to it.

1. Create the zone only:

   ```sh
   terraform apply -target=aws_route53_zone.main
   terraform output name_servers
   ```

2. At the DNS provider of `hedgie.cl`, create NS records for `territoria.hedgie.cl` (the value of `domain_name`) with
   the four name servers printed above.
3. Wait until the delegation answers:

   ```sh
   dig NS territoria.hedgie.cl +short
   ```

   It must list the four `awsdns` servers.
4. Apply everything:

   ```sh
   terraform apply
   ```

The apply succeeds with no images in ECR. The services start failing to pull images until CI pushes them
(see Troubleshooting).

## Change the domain

`domain_name` in `variables.tf` is the only place (or pass `-var domain_name=...`, or set it in `terraform.tfvars`). A
new domain needs a new delegation: repeat step 3 for it. The certificate, the zone and the app hostnames follow.
Changing it replaces the zone, so its name servers change.

## Add an app

Add an entry to `apps` in `variables.tf` with a free listener `priority` (multiples of 10; the api rule uses it, the
web rule uses `priority + 1`) and push `<app>-api` and `<app>-web` images. Keys: at most 12 lowercase letters or digits.

## What CI needs

GitHub secrets: only `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Everything else is a default in the repo.
Read these values from the outputs (`terraform output`):

| Need | Output |
|---|---|
| Cluster | `cluster_name` |
| Services (`platform-api`, `platform-web`, `citizen-api`, `citizen-web`, `db`) | `service_names` |
| Task definition families (`hif-<service>`, `hif-migrate`) | `task_definition_families` |
| Container names (`api`, `web`, `migrate`, `db`) | `container_names` |
| ECR image repositories and registry host | `ecr_repository_urls`, `ecr_registry` |
| Subnets and security group for `run-task` | `private_subnet_ids`, `api_security_group_id` |

Deploy: `scripts/deploy.sh` does everything, on a laptop and in GitHub Actions:
`terraform apply`, `docker compose build` for `linux/arm64`, push every image to ECR as the commit SHA and `latest`,
`aws ecs update-service --force-new-deployment` for the four app services (they pull `latest`; each backend runs
`alembic upgrade head` at start, under a lock), wait until stable, then `curl /api/health` on both hosts. Terraform
ignores each service's task definition, so it never reverts what the deploy rolled. The database service is left alone
(restarting it means downtime); `--db` rebuilds its image and restarts it.
- Laptop: `scripts/deploy.sh` (reads `.awscredentials` when the AWS variables are not set). Options:
  `--skip-terraform`, `--skip-images`, `--db`.
- GitHub: `.github/workflows/deploy.yml` runs it on every push to `main`, on an ARM runner. Set the two repository
  secrets once (Settings, Secrets and variables, Actions): `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.
Reference for a custom pipeline (the exact command is the output `migrate_run_task_command`).
Standalone migration task (not needed by `deploy.sh`; the backends migrate on start):

```sh
aws ecs run-task --cluster hif --launch-type FARGATE --task-definition hif-migrate --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[<private_subnet_ids>],securityGroups=[<api_security_group_id>],assignPublicIp=DISABLED}"
aws ecs wait tasks-stopped --cluster hif --tasks <task arn>
aws ecs describe-tasks --cluster hif --tasks <task arn> --query 'tasks[0].containers[0].exitCode'   # must be 0
```

The migration task uses the `hif-platform-api` image (the api image carries Alembic). The backends also run
`alembic upgrade head` at start.

### Optional: least-privilege policy for the deploy IAM user

The IAM user whose keys go to GitHub is not managed here. Its policy may stay broad for the hackathon. If you want to
narrow it, it needs:

- `ecr:GetAuthorizationToken` (resource `*`); `ecr:BatchCheckLayerAvailability`, `ecr:InitiateLayerUpload`,
  `ecr:UploadLayerPart`, `ecr:CompleteLayerUpload`, `ecr:PutImage`, `ecr:BatchGetImage`,
  `ecr:GetDownloadUrlForLayer` on `hif-*` repositories.
- `ecs:RegisterTaskDefinition`, `ecs:DescribeTaskDefinition` (resource `*`); `ecs:UpdateService`,
  `ecs:DescribeServices`, `ecs:RunTask`, `ecs:DescribeTasks`, `ecs:ListTasks` on the `hif` cluster, its services and
  `hif-*` task definitions.
- `iam:PassRole` on the outputs `execution_role_arn` and `task_role_arns` (`hif-ecs-execution`, `hif-task-app`,
  `hif-task-db`), with condition `iam:PassedToService = ecs-tasks.amazonaws.com`.
- `logs:GetLogEvents`, `logs:DescribeLogStreams` on `/ecs/hif/*` (to print migration logs).

## Cost

Rough us-east-1 list prices; check current pricing. With the defaults the stack costs about US$3 to 4 a day:

- NAT gateway: about US$0.045 an hour plus data processed.
- ALB: about US$0.0225 an hour plus load balancer capacity units.
- Fargate x86: about US$0.0405 per vCPU-hour and US$0.0044 per GB-hour. Defaults: db 0.5 vCPU / 1 GB, five app
  tasks of 0.25 vCPU / 0.5 GB.
- EFS: per GB-month stored, plus AWS Backup storage. Route 53: US$0.50 a month for the zone.

## Destroy

```sh
terraform destroy
```

This deletes the EFS file system, so **the database and its data are lost**, together with the secret, the ECR
repositories with their images and the hosted zone. To keep the data, remove the file system from state first
(`terraform state rm aws_efs_file_system.db`, then clean it up by hand later) or back it up. The bootstrap bucket has
`prevent_destroy`; delete it by hand last, after emptying its versions. Remember to remove the NS records at
`hedgie.cl` as well.

## Troubleshooting

- **Apply waits on `aws_acm_certificate_validation`, or ACM shows `PENDING_VALIDATION`**: the delegation is not live.
  Check `dig NS <domain> +short` against `terraform output name_servers`, fix the NS records at `hedgie.cl`, then
  run `terraform apply` again.
- **Tasks stuck or failing with `CannotPullContainerError` before the first CI push**: expected, the ECR
  repositories are empty. After CI pushes `latest`, run
  `aws ecs update-service --cluster hif --service <service> --force-new-deployment`.
- **The db task takes a while to become healthy on the first start**: `initdb` and PostGIS extension setup run once.
  Give it a minute or two and read `/ecs/hif/db` in CloudWatch Logs.
- **Changed `db_user`, `db_name` or the password and the db rejects it**: `POSTGRES_USER`, `POSTGRES_DB` and
  `POSTGRES_PASSWORD` only apply when the data directory is first created. Never taint or replace
  `random_password.db` once the database holds data.
- **The db task cannot pull its image (`toomanyrequests`)**: Docker Hub rate limit on anonymous pulls through the NAT
  IP. Wait, or mirror `postgis/postgis:18-3.7` into ECR and set `db_image`.
- **Backends restart while the db restarts**: expected, the db is a single task with downtime on each restart.
- **A Terraform change to a task definition does not roll out**: Terraform ignores the services' task definition.
  The next CI deploy picks up the new revision.
- **Postgres cannot start on EFS (permission errors on the data directory)**: the file system is mounted without an
  access point so the image's entrypoint can `chown` its data directory. Read `/ecs/hif/db`.
