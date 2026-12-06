# infra: Terraform for AWS (ECS Fargate)

Decisions and trade-offs: [ADR-0017](../docs/adr/0017-host-on-ecs-fargate-with-postgres-on-efs.md).

## What this creates

Everything is new and prefixed `hif-` in one account and region (default `us-east-1`). Nothing that already exists in
the account is read, imported or changed.

- A VPC with two public subnets (ALB, one NAT gateway) and two private subnets (every ECS task).
- An ECS cluster `hif` on Fargate with one `db` service (`postgis/postgis:18-3.7`, data on EFS, reachable at
  `db.hif.local`) and, per app (only `platform` now), an `<app>-api` and an `<app>-web` service.
- An ALB: HTTPS with an ACM certificate for the domain and `*.<domain>`, HTTP redirects to HTTPS. On the bare domain (or `<subdomain>.<domain>` for any further app),
  `/api/*` goes to the backend and everything else to the frontend.
- A Route 53 public hosted zone for the domain, ECR repositories (`hif-<app>-api`, `hif-<app>-web`, `hif-db`,
  `hif-docparse`), a Secrets Manager secret with a generated database password, IAM roles, CloudWatch log groups (14 days).
- A one-off task definition `hif-migrate` that runs Alembic.
- A `docparse` service (ADR-0032, `docparse.tf`) at `docparse.hif.local:8090`, private: 2 vCPU / 16 GiB ARM64, no task
  role, reachable only from the api security group. And a one-off task definition `hif-documents` (the api image,
  0.25 vCPU / 1 GiB, `python -m hif_documents parse`) that queues and parses the stored documents. See
  [Documents: import and parse](#documents-import-and-parse-hif-244).

Three roots: `infra/bootstrap/` creates only the S3 bucket for the state (local state); `infra/` is the stack (state in
that bucket); `infra/guards/` denies deleting the seia-fetcher worker, with its own state key so no apply of the stack
can remove it (ADR-0038). Apply it with `terraform -chdir=infra/guards init -backend-config="bucket=hif-tfstate-<account id>"`,
then `plan` and `apply`, with the deploying IAM users in a git-ignored `infra/guards/users.auto.tfvars`.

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
The first apply keeps its state locally (`infra/bootstrap/terraform.tfstate`, git-ignored). Right after it, move that
state into the bucket so no laptop or worktree holds the only copy (a removed worktree lost it once):
```sh
cp backend.tf.example backend.tf   # git-ignored
terraform init -migrate-state -backend-config="bucket=hif-tfstate-<account id>"
```
Later runs: `cp backend.tf.example backend.tf`, then `terraform init -backend-config="bucket=hif-tfstate-<account id>"`.
The state lives at `bootstrap/terraform.tfstate` in the bucket, next to the stack's `hif/terraform.tfstate`. The bucket
has `prevent_destroy`.
## Tags
Every resource carries `Project = hackathon-infra-futuro` and `ManagedBy = terraform` (provider `default_tags`, variable
`project_tag`). ECS services propagate them to the tasks they run. Filter by `Project` in the AWS console, Resource
Groups or Cost Explorer (activate it as a cost allocation tag once). Resource names keep the `hif-` prefix.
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

## Sign-in (Cognito, ADR-0029)

`cognito.tf` creates a user pool where people sign in with their e-mail, a public app client (authorization code +
PKCE, no secret) and the managed login pages on our own domain, `auth.<domain_name>` (variable `auth_subdomain`; a Cognito custom domain served from CloudFront, using the wildcard ACM certificate; creating it takes 10 to 20 minutes). The forgot-password link is on that page. The api task gets
`PLATFORM_AUTH_MODE=cognito` and the pool's `PLATFORM_COGNITO_*` values; `scripts/deploy.sh` rolls the services onto
the latest task definition revision so they reach the running tasks. Nothing needs setting by hand and CI needs no new
secret. Reads stay public; writes need a signed-in user.

- **Invite a person** (self sign-up is off, `cognito_self_signup`): `terraform output -raw cognito_invite_command`,
  replace both e-mails, run it. Cognito e-mails a temporary password; the first sign-in asks for a new one.
- **Roles** (`cognito_groups.tf`, HIF-145): the groups `vecino`, `evaluador` and `titular` give each user their role
  in the web app. Add a person to one: `aws cognito-idp admin-add-user-to-group --user-pool-id <pool> --username
  <e-mail> --group-name <role>`; they get the role at their next sign-in.
- **Demo users** (one per role): the addresses are not in the repository (it is public) nor in a tfvars file (the
  deploy workflow has none, so its next apply would delete the users). Store each once as an SSM parameter, then apply:
  `aws ssm put-parameter --type String --name /hif/cognito-demo-users/<role> --value '<e-mail>'` for `vecino`,
  `evaluador` and `titular` (lower case; `terraform output cognito_demo_roles` lists the roles that got a user).
  Use team addresses only, such as plus-addresses of a shared inbox, never a person's own: the address is the
  username, so it appears in plain text in plan and apply output, including the public deploy workflow logs.
  Every apply reads the path, so the deploy workflow's IAM user (and yours) needs `ssm:GetParametersByPath` on
  `arn:aws:ssm:<region>:<account>:parameter/hif/cognito-demo-users`; without it the plan fails. Terraform creates each
  user in its group and Cognito e-mails a temporary password, valid 7 days and sent once; sign in once, set the
  password and keep it in the team's password manager. While SES is in sandbox, verify each address in SES first. A
  lost or expired invitation: `aws cognito-idp admin-create-user --user-pool-id <pool> --username <e-mail>
  --message-action RESEND`. Terraform never holds a password. Deleting a parameter deletes that user at the next apply.
- **App secrets** (`app_secrets`, `app_secrets.tf`): the env vars the app reads from `.env` that must not live in the
  repository. Today `RESEND_API_KEY` (`hif/resend-api-key`, set), `PLATFORM_VELUM_API_KEY` (secret `hif/velum-labs-api-key`) and `PLATFORM_OPENAI_API_KEY` (secret `hif/openai-api-key`), the last two for the deployed agents only: production, not in `.env` or Compose; set each once, then roll the api. The model provider is `PLATFORM_LLM_PROVIDER=velum` (OpenAI only to compare) with `PLATFORM_OPENAI_MODEL=gpt-6-luna`, plain env vars in `app_env.tf`. Terraform creates each secret with a placeholder,
  ECS injects it into the api container under the same env var name, and the execution role may read it; Terraform never
  overwrites the value. Set it once, then roll the api:
  `aws secretsmanager put-secret-value --secret-id hif/resend-api-key --secret-string '<key>'` and
  `scripts/deploy.sh --skip-terraform`. Another one (for example `ELEVENLABS_API_KEY`): add `ELEVENLABS_API_KEY =
  "elevenlabs-api-key"` to `app_secrets`, apply, set the value. Docker Compose reads the same names from `.env`.
- **Resend sending domain**: put the records Resend shows (SPF, DKIM, MX) in `extra_dns_records.auto.tfvars` (committed
  on purpose: they are public DNS data, and CI applies with no local tfvars), as `{ name = "<host>", type = "<TXT, MX or
  CNAME>", records = ["<value>"] }`, then apply. Resend only sends the app's notifications; Cognito's own mails (invitation,
  verification, forgot password) go through Cognito's sender (next point).
- **Cognito's mails** (invitation, verification code, forgot password) come from Cognito's default sender,
  `no-reply@verificationemail.com`, while `cognito_ses_email` is `false` (the default): the pool is on `COGNITO_DEFAULT`,
  which rejects a custom From address and has a small daily quota. `cognito_email.tf` keeps a verified SES identity for
  the apex domain (verification TXT and DKIM CNAMEs in Route 53). Setting `cognito_ses_email = true` moves the pool to
  `DEVELOPER` (our SES) with that identity as `source_arn`, sending from `Territoria <no-responder@<domain_name>>`; no SES
  policy is needed, Cognito creates its service-linked role `AWSServiceRoleForAmazonCognitoIdpEmailService` on the first
  switch (the applier needs `iam:CreateServiceLinkedRole`). **Flip it only after SES production access is granted** in
  the region: in the sandbox SES only delivers to verified recipients, so every real account would stop getting its
  forgot-password mail. Production access was requested with `aws sesv2 put-account-details`; check the review with
  `aws sesv2 get-account --region us-east-1 --query '{prod:ProductionAccessEnabled,review:Details.ReviewDetails}'` and
  wait for `prod: true`. Then set the default of `cognito_ses_email` in `variables.tf` to `true` (CI applies with no
  tfvars, so a `-var` alone would be reverted by the next deploy), and apply only the pool:
  `terraform plan -target=aws_cognito_user_pool.main -out=ses.tfplan`, check it changes only `email_configuration`,
  then `terraform apply ses.tfplan`. Test with a forgot-password from the sign-in page. To go back, set it to `false`.
- **Sign in from the dev server against the real pool**: `http://localhost:5173/` is an allowed redirect
  (`cognito_local_redirect_urls`). Run the API with `PLATFORM_AUTH_MODE=cognito` and `PLATFORM_COGNITO_REGION`,
  `PLATFORM_COGNITO_USER_POOL_ID`, `PLATFORM_COGNITO_CLIENT_ID`, `PLATFORM_COGNITO_DOMAIN` from the outputs.
- **Local work without Cognito**: `make dev-platform-api` and Compose default to `PLATFORM_AUTH_MODE=dev`: every
  request is `PLATFORM_DEV_USER_EMAIL` (default `dev@localhost`) and the web app shows that user instead of a sign-in
  button. With no mode set at all, the API refuses writes with 503.
- **Deleting the pool deletes every account**: `cognito_deletion_protection` is on, so `terraform destroy` and any change
  that replaces the pool (e.g. editing its `schema`) fail by design. Turn it off first, knowing every account goes.

## Object store (documents, ADR-0027)
`object_store.tf` creates the private bucket `hif-documents-<account id>` (SSE-S3, public access blocked, TLS only,
incomplete multipart uploads aborted after 7 days, `prevent_destroy`: it holds the document bytes) and lets the app task
role list it and get, put and delete objects. The api container gets `OBJECT_STORE_KIND=s3`, `S3_BUCKET` and
`S3_REGION`; `S3_ENDPOINT_URL` stays unset and the credentials come from the task role (what
`packages/documents/hif_documents/settings.py` expects). Nothing is in the bucket until someone loads it: see
[Documents: import and parse](#documents-import-and-parse-hif-244). The role also signs the presigned download URLs.

## Documents: import and parse (HIF-244)
`data/seia` (ADR-0014, private) stays on the laptop: it is never committed or baked into an image (the root
`.dockerignore` keeps it out of the api image; docparse's build context is `services/docparse`). `import-seia` runs on the
laptop, uploads to the bucket with your credentials and records the blobs in the database through an SSM port forward
(`enable_execute_command` is on for this). Needs the `session-manager-plugin`.

1. **Tunnel task**: a `hif-documents` task that only sleeps, with ECS Exec on (it survives api deploys):
   ```sh
   RUN="$(terraform output -raw documents_run_task_command)"
   TUNNEL="$(eval "$RUN --enable-execute-command --started-by tunnel --overrides '{\"containerOverrides\":[{\"name\":\"documents\",\"command\":[\"sleep\",\"36000\"]}]}' --query 'tasks[0].taskArn' --output text")"
   aws ecs describe-tasks --cluster hif --tasks "$TUNNEL" --query 'tasks[0].containers[0].[runtimeId,managedAgents[0].lastStatus]'
   ```
   Wait until the agent is `RUNNING`, then forward the database (and, to check docparse, `docparse.hif.local:8090`):
   ```sh
   aws ssm start-session --target "ecs:hif_<task id>_<runtime id>" --document-name AWS-StartPortForwardingSessionToRemoteHost \
     --parameters '{"host":["db.hif.local"],"portNumber":["5432"],"localPortNumber":["15432"]}'
   ```
2. **Import**, from a directory with no `.env` (pydantic-settings reads `./.env`), with `DB_HOST=127.0.0.1 DB_PORT=15432
   DB_NAME=hif DB_USER=hif`, `DB_PASSWORD` from the secret `hif/db-password`, `OBJECT_STORE_KIND=s3`,
   `S3_BUCKET=hif-documents-<account>`, `S3_REGION=us-east-1`:
   `uv run --project <repo> python -m hif_documents import-seia --root <repo>/data/seia --expediente <id>` (repeat
   `--expediente`, or none for every file). It is idempotent: objects already stored are only checked.
3. **Parse**: `eval "$RUN"` runs one pass (it queues every blob, unpacks archives, parses until the queue is empty). A
   steady worker: override the command with `["sh","-c","while :; do python -m hif_documents parse; sleep 60; done"]`.
4. **Bulk parse**: `aws ecs update-service --cluster hif --service docparse --desired-count <n>` (Terraform ignores the
   count), then one worker per docparse task, each pinned to that task's private IP by overriding `DOCPARSE_URL`
   (`http://<task ip>:8090`). Behind the one DNS name, a worker's `/ready` and `/parse` can reach different tasks, and a
   request can wait behind another task's 15-minute parse. When the queue is empty: stop the workers, scale back to 1,
   start one steady worker on the DNS name, stop the tunnel task. Fargate vCPU quota: 2.5 vCPU per docparse and worker
   pair, next to the base stack's 2.

## The e-SEIA fetcher worker (HIF-252, ADR-0036)

`seia_fetcher.tf` runs `seia-fetcher` as an ECS service (1 task, 1 vCPU / 2 GiB ARM64, image `hif-seia-fetcher`, built by
`scripts/deploy.sh` from `packages/seia_fetch/Dockerfile`). It consumes the `expediente_fetch` queue: a headless Firefox
fetches one expediente at a time, at most one page every 4 s, and writes the result to the database. It has no port and no
load balancer; it reaches the database through the api's security group and e-SEIA through the NAT gateway. Keep it at one
task: two would double the request rate.

- Logs: `aws logs tail /ecs/hif/seia-fetcher --follow`.
- Risk: e-SEIA may block the NAT gateway's public IP. The worker then marks the job `blocked` and stops; it never evades the
  anti-bot. Read the log and the job rows before anything else.

## Change the domain

`domain_name` in `variables.tf` is the only place (or pass `-var domain_name=...`, or set it in `terraform.tfvars`). A
new domain needs a new delegation: repeat step 3 for it. The certificate, the zone and the app hostnames follow.
Changing it replaces the zone, so its name servers change.

## Add an app

Add an entry to `apps` in `variables.tf` with a free listener `priority` (multiples of 10; the api rule uses it, the
web rule uses `priority + 1`) and push `<app>-api` and `<app>-web` images. Keys: at most 12 lowercase letters or digits.
The `citizen` entry is parked as a comment there (ADR-0022): uncomment it after moving `archive/citizen` back to
`apps/citizen` (see `archive/citizen/README.md`).

## Parking the citizen app (HIF-80): what the next apply destroys
The `citizen` entry left the `apps` map ([ADR-0022](../docs/adr/0022-run-only-the-platform-app-park-citizen.md)). The
next `terraform apply` destroys these 15 resources (derived from the code: every one is an instance of an `apps`
loop). Check `terraform plan` before applying:
| Resource address | What it is |
|---|---|
| `aws_ecs_service.app["citizen-api"]`, `["citizen-web"]` | ECS services `citizen-api`, `citizen-web` |
| `aws_ecs_task_definition.app["citizen-api"]`, `["citizen-web"]` | task definitions `hif-citizen-api`, `hif-citizen-web` (Terraform's revision) |
| `aws_lb_target_group.api["citizen"]`, `aws_lb_target_group.web["citizen"]` | target groups `hif-citizen-api`, `hif-citizen-web` |
| `aws_lb_listener_rule.api["citizen"]`, `aws_lb_listener_rule.web["citizen"]` | HTTPS listener rules, priorities 20 and 21, host `ciudadania.<domain>` |
| `aws_route53_record.app["citizen"]` | DNS record `ciudadania.<domain>` |
| `aws_ecr_repository.image["citizen-api"]`, `["citizen-web"]` | ECR repositories with every image (`ecr_force_delete = true`) |
| `aws_ecr_lifecycle_policy.image["citizen-api"]`, `["citizen-web"]` | their lifecycle policies |
| `aws_cloudwatch_log_group.service["citizen-api"]`, `["citizen-web"]` | `/ecs/hif/citizen-api`, `/ecs/hif/citizen-web` and their logs |
The `platform` app, the `db` service, EFS, the ALB, the certificate, the zone and the bare-domain record are not
touched. The outputs `app_urls`, `service_names`, `task_definition_families` and `ecr_repository_urls` lose their
`citizen` keys. Bringing the app back recreates these resources empty: push its images again.
## What CI needs

GitHub secrets: only `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`. Everything else is a default in the repo.
Read these values from the outputs (`terraform output`):

| Need | Output |
|---|---|
| Cluster | `cluster_name` |
| Services (`platform-api`, `platform-web`, `db`, `docparse`) | `service_names` |
| Task definition families (`hif-<service>`, `hif-migrate`, `hif-documents`) | `task_definition_families` |
| Container names (`api`, `web`, `migrate`, `db`, `docparse`, `documents`) | `container_names` |
| ECR image repositories and registry host | `ecr_repository_urls`, `ecr_registry` |
| Subnets and security group for `run-task` | `private_subnet_ids`, `api_security_group_id` |

Deploy: `scripts/deploy.sh` does everything, on a laptop and in GitHub Actions:
`terraform apply`, `docker compose build` for `linux/arm64`, push every image to ECR as the commit SHA and `latest`,
`aws ecs update-service --force-new-deployment` for the two app services (they pull `latest`; the API runs
`alembic upgrade head` at start, under a lock), wait until stable, then `curl /api/health` on the platform host. Terraform
ignores each service's task definition, so it never reverts what the deploy rolled. The database service is left alone
(restarting it means downtime); `--db` rebuilds its image and restarts it. The docparse image is built from
`services/docparse`, tagged `docparse-<git tree hash of services/docparse>`, and built, pushed and rolled only when ECR
lacks that tag (a roll restarts every parse in flight; the first build takes the longest).
- Laptop: `scripts/deploy.sh` (reads `.awscredentials` when the AWS variables are not set). Options:
  `--skip-terraform`, `--skip-images`, `--db`.
- GitHub: `.github/workflows/deploy.yml` runs it on every push to `main`, on an ARM runner. Set the two repository
  secrets once (Settings, Secrets and variables, Actions): `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.
Reference for a custom pipeline (the exact command is the output `migrate_run_task_command`).
Standalone migration task (not needed by `deploy.sh`; the API migrates on start):

```sh
aws ecs run-task --cluster hif --launch-type FARGATE --task-definition hif-migrate --count 1 \
  --network-configuration "awsvpcConfiguration={subnets=[<private_subnet_ids>],securityGroups=[<api_security_group_id>],assignPublicIp=DISABLED}"
aws ecs wait tasks-stopped --cluster hif --tasks <task arn>
aws ecs describe-tasks --cluster hif --tasks <task arn> --query 'tasks[0].containers[0].exitCode'   # must be 0
```

The migration task uses the `hif-platform-api` image (the api image carries Alembic). The API also runs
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

Rough us-east-1 list prices; check current pricing. With the defaults the stack costs about US$6 to 7 a day (US$3 to 4 without docparse):

- NAT gateway: about US$0.045 an hour plus data processed.
- ALB: about US$0.0225 an hour plus load balancer capacity units.
- Fargate ARM (Graviton): about US$0.032 per vCPU-hour and US$0.0036 per GB-hour. Defaults: db 1 vCPU / 2 GB, the
  api and the web 0.5 vCPU / 1 GB each (2 vCPU and 4 GB in total, about US$57 a month). docparse, 2 vCPU / 16 GB:
  about US$0.12 an hour (US$2.9 a day) per task; a documents worker about US$0.012 an hour.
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
- **The API restarts while the db restarts**: expected, the db is a single task with downtime on each restart.
- **A Terraform change to a task definition does not roll out**: Terraform ignores the services' task definition.
  The next CI deploy picks up the new revision.
- **Postgres cannot start on EFS (permission errors on the data directory)**: the file system is mounted without an
  access point so the image's entrypoint can `chown` its data directory. Read `/ecs/hif/db`.
