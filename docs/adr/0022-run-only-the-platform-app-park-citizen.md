# 0022. Run only the platform app; park the citizen app in archive/citizen
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-80
## Context
ADR-0016 put two apps (`apps/platform` and `apps/citizen`, each with an API and a web) on one
shared PostgreSQL 18 + PostGIS database, and ADR-0017 hosted both on ECS Fargate. The team now
only needs the base application, `apps/platform`. The citizen app is not needed yet, and running
it costs CI minutes, images, ECS tasks, ALB rules and a DNS record. HIF-80 first planned to
migrate the citizen pages into one app; Alonso narrowed it: the separate citizen app is retired,
nothing from it is migrated now, and citizen screens will be built later as routes inside the
platform app (one app, one server, one map). The old skeleton is parked for reference only.
## Decision
We will run one app, `apps/platform` (API and web), and park the citizen app in `archive/citizen/`
(`api`, `web`, `tests`, moved with `git mv` so history is kept). The parked code is outside the uv
workspace, Compose, CI, the images, lint and tests, and Terraform.
- **Compose** runs `db`, `platform-api` and `platform-web`.
- **Terraform** `apps` map holds `platform` only. The `citizen` entry stays as a comment with a
  note on how to bring it back.
- **`scripts/deploy.sh` and the deploy workflow** build, push and roll only the platform images and
  smoke-test only the platform URL.
- **gen-api, import-linter and CI** cover `apps/platform` only. The "apps never import each other"
  contract is removed because it needs two modules; `hif_db` stays free of app imports.
Carried over from ADR-0016 unchanged: shared `packages/db` and the single Alembic history,
PostgreSQL 18 + PostGIS built from `packages/db/postgis`, one uv workspace with one `uv.lock`,
tests on real Postgres, migrations at API start-up under an advisory lock. This ADR replaces
ADR-0016's two apps, per-app gen-api and app independence contract. It overrides ADR-0017 only
where it names the citizen app: `ciudadania.<domain>` and the citizen ECS resources no longer
exist. The platform host stays on the bare domain.
**How to bring it back**
1. `git mv archive/citizen/api apps/citizen/api`, `git mv archive/citizen/web apps/citizen/web`,
   `git mv archive/citizen/tests tests/citizen`.
2. Re-add it where `git show d89b73f` shows it: uv workspace and import-linter contracts in
   `pyproject.toml`, Compose, `Makefile`, CI, `scripts/deploy.sh`, ruff `src`, mypy `files`.
3. Uncomment the `citizen` entry in the Terraform `apps` map, run `uv lock` and `make gen-api`,
   then deploy.
**Production consequence.** The next `terraform apply` destroys these 15 resources, all in the
`apps` loop (derived from the code; there was no AWS access when this was written):
- `aws_ecs_service.app["citizen-api"]` and `["citizen-web"]` (ECS services `citizen-api`, `citizen-web`)
- `aws_ecs_task_definition.app["citizen-api"]` and `["citizen-web"]`
- `aws_lb_target_group.api["citizen"]` and `aws_lb_target_group.web["citizen"]`
- `aws_lb_listener_rule.api["citizen"]` and `aws_lb_listener_rule.web["citizen"]` (host `ciudadania.<domain>`)
- `aws_route53_record.app["citizen"]` (DNS record `ciudadania.<domain>`)
- `aws_ecr_repository.image["citizen-api"]` and `["citizen-web"]`, with every image (`ecr_force_delete = true`)
- `aws_ecr_lifecycle_policy.image["citizen-api"]` and `["citizen-web"]`
- `aws_cloudwatch_log_group.service["citizen-api"]` and `["citizen-web"]`, with their logs
The platform app, the `db` service, EFS, the ALB, the certificate and the bare-domain host are not
touched. Restoring the citizen app recreates the resources empty: images must be pushed again.
## Alternatives considered
- **Delete the citizen app outright**: loses the cheap way to restore it.
- **Fold the citizen pages into the platform app as routes now** (the original HIF-80 criterion):
  more work, and the pages are not needed yet. This is still the direction: they return later as
  routes of the platform app, not as a second app.
- **Keep it deployed with `app_desired_count = 0`**: still pays for ALB rules, DNS and ECR, and
  keeps CI, images and docs for an app nobody uses.
## Consequences
- Fewer containers (3), a single web CI job and one set of API types.
- Production loses `ciudadania.<domain>` and the citizen images on the next apply.
- `archive/` is excluded from ruff only (`extend-exclude`); mypy, pytest, ESLint and the other
  checks do not reach it by configuration.
- Enforced by `uv run lint-imports`, `make check-api-drift`, `make contracts` and
  `terraform validate`.
