# 0017. Host the apps on ECS Fargate with PostgreSQL on EFS
- Status: Accepted
- Date: 2026-12-05
- Linear: HIF-7
- Accepted 2026-12-06 (HIF-186): implemented in `infra/` (`ecs.tf`, `efs.tf`, `alb.tf`), applied by `scripts/deploy.sh` from `.github/workflows/deploy.yml`. ADR-0022 overrides its per-app hosts.
## Context
ADR-0015 puts two apps (each with a backend and a frontend) on one PostgreSQL 18 + PostGIS
database, run locally with Docker Compose. The team wants the same shape on AWS, hosted on ECS,
deployed from GitHub Actions on every push to `main`, with ECR for images and a domain with a
certificate. There is no RDS in the plan: the local setup must be simulated as it is. The code
is public (ADR-0008), so no account id, password or key may be committed.

Facts that shaped the choices:
- AWS ECS developer guide, "Use Amazon EBS volumes with Amazon ECS" (read 2026-12-05):
  "Volumes that are attached to tasks that are managed by a service aren't preserved and are
  always deleted upon task termination." An existing EBS volume cannot be attached to a task;
  only a new one, optionally restored from a snapshot.
- `postgis/postgis:18-3.7` is amd64 only (HIF-6 checked the manifest), so tasks run on `X86_64`.
- PostgreSQL 18 images keep data under `/var/lib/postgresql/18/docker`; a volume mount root can
  contain `lost+found`, which `initdb` refuses.
- Terraform 1.11 or later supports S3 state locking with a lock file (`use_lockfile`).

## Decision
We will host every container on ECS Fargate in a new VPC, in `infra/` (Terraform, S3 backend
created by `infra/bootstrap/`).

**Database on Fargate, data on EFS.** One `db` service (`desired_count = 1`, minimum healthy
0 %, maximum 100 %: stop before start) runs `postgis/postgis:18-3.7` and mounts an encrypted EFS
file system at `/var/lib/postgresql`, with `PGDATA=/var/lib/postgresql/18/docker` (a
subdirectory, as in Compose). The apps reach it at `db.hif.local` (Cloud Map private DNS) and only
from the backend security group. `DB_HOST`, `DB_PORT`, `DB_NAME` and `DB_USER` are plain
container variables; `DB_PASSWORD` comes from Secrets Manager, where Terraform stores a
`random_password`. The db container takes `POSTGRES_USER`, `POSTGRES_DB` and `POSTGRES_PASSWORD`
from the same values.

**Network.** Two AZs; public subnets hold the ALB and one NAT gateway; every task runs in a
private subnet. Security groups: internet to ALB on 80/443, ALB to app tasks, backends to the
database, database to EFS (2049).

**Entry.** One ALB. HTTP redirects to HTTPS. An ACM certificate (DNS validation) covers
`territoria.hedgie.cl` and `*.territoria.hedgie.cl`. Each app is served at
`<app>.<domain>`: `/api/*` goes to its backend target group, everything else to its frontend.
Terraform creates the Route 53 hosted zone; a person delegates it with NS records at
`hedgie.cl`, so the first apply is in two steps (zone first, then the rest). The domain is the
variable `domain_name`.

**Images and deploys.** One ECR repository per image (`hif-<app>-api`, `hif-<app>-web`), scan on
push, mutable tags, last 10 images kept. CI pushes the commit SHA and `latest`, registers a new
task definition revision and updates the service. Terraform owns the services but ignores
their `task_definition`, so it does not revert CI. On the first apply no image exists; the
tasks fail to pull and ECS keeps retrying until CI pushes. A one-off `hif-migrate` task
definition (the platform api image running `alembic upgrade head`) is run by CI with
`aws ecs run-task`.

**Credentials.** GitHub Actions uses static keys of an existing IAM user, stored as the only two
GitHub secrets. Alonso chose this over OIDC for speed. The keys are long-lived: rotate or
delete them after the event. The account's existing OIDC provider is left untouched.

## Alternatives considered
- **ECS-managed EBS volume for the database** (preferred at first): EBS is faster and is the
  usual block storage for Postgres. Rejected: for a service, the volume is deleted with the
  task, so every restart or deploy would erase the data unless a snapshot-and-restore step ran
  on each start.
- **Standalone task (`run-task`) with EBS kept after termination**: no self-healing and not a
  service; rejected.
- **EC2 launch type with a host EBS volume**: persistent, but the team asked for Fargate.
- **RDS**: ruled out by the team (the local setup must be simulated as it is).
- **A NAT gateway per AZ**: no single point of failure for egress, about double the cost.
  Rejected for a hackathon.
- **Public subnets with public IPs for tasks, or VPC endpoints instead of NAT**: public IPs
  drop the "tasks in private subnets" requirement; endpoints cost about as much as a NAT and
  cannot reach Docker Hub.
- **One ALB per app**: more cost for no gain; host rules on one ALB are enough.
- **GitHub OIDC role instead of static keys**: safer, but the team chose static keys for speed.
- **DynamoDB lock table for the state**: not needed with `use_lockfile`.

## Consequences
- **Downtime of the database**: every db deploy or task restart takes it down for roughly
  30 to 90 seconds (stop, start, Postgres recovery). The backends run `alembic upgrade head`
  at start, so they restart until the database is back; their health check calls the database,
  so their targets turn unhealthy meanwhile. Acceptable for the hackathon.
- **EFS trade-offs**: PostgreSQL on NFS is supported but not recommended: fsync-heavy writes
  are slower. Elastic throughput avoids burst-credit starvation. The single-task,
  stop-before-start setting is what keeps two postmasters off one data directory.
- **Backups**: EFS automatic backups (AWS Backup, daily, 35 days) are on by default
  (`efs_backup_enabled`). There are no logical dumps and no point-in-time recovery. Deleting
  the file system with `terraform destroy` deletes the data; `terraform state rm
  aws_efs_file_system.db` first keeps it.
- **No ECS infrastructure role** is created: it exists only for managed EBS volumes.
- **Docker Hub rate limit**: the db image is pulled anonymously through the NAT gateway's single
  IP. A pull failure while the limit is hit stops the db from restarting. Mirror the image into
  ECR if it happens.
- **Secrets in state**: the generated password is in the Terraform state, in a private, encrypted
  S3 bucket. `POSTGRES_PASSWORD` only applies when the data directory is first created, so the
  `random_password` must not be replaced once the database has data.
- **One NAT gateway** costs about US$33 a month plus data and makes egress depend on one AZ.
- **Web proxy**: the frontend image's nginx needs `API_UPSTREAM` to start, but the ALB sends
  `/api/*` straight to the backend, so the proxy is unused. It is set to `127.0.0.1:8000`; a
  direct request to `/api/` on a frontend task would fail with a 502.
- **Rollouts**: a Terraform edit to a task definition registers a revision that no service uses
  until CI deploys again. CI must start from the family's latest revision.
- **Checks**: `terraform fmt -check`, `terraform init -backend=false` and `terraform validate` in
  `infra/` and `infra/bootstrap/`. Nothing in `make check` covers `infra/`.
