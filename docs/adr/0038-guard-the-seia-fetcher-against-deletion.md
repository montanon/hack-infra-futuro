# 0038. Guard the seia-fetcher worker against deletion from outside the stack
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-275

## Context
The stack in `infra/` has one state shared by everyone who deploys. A `terraform apply` from a checkout whose code
no longer declares a resource deletes it. On 2026-12-06 the seia-fetcher worker (HIF-252, ADR-0036) was created from
a branch, and 4 minutes later an apply from a checkout without `infra/seia_fetcher.tf` deleted its ECR repository,
log group and ECS service; the fichas went back to waiting forever.

ECR and ECS have no deletion-protection setting. `lifecycle { prevent_destroy }` does not help: when the resource
leaves the code, so does the lifecycle block. Every deployer has `AdministratorAccess`.

## Decision
We will deny the deletion of the worker's ECR repository, ECS service and log group with explicit `Deny` policies:
a repository policy on the ECR repository (any principal) and an inline policy on each deploying IAM user. An
explicit deny beats `AdministratorAccess`. Updates stay allowed, so `deploy.sh` still pushes images and rolls the
service.

The guards live in their own Terraform root, `infra/guards/`, with its own state key (`guards/terraform.tfstate`)
in the same bucket, so no apply of the stack can remove them first.

## Alternatives considered
- **Guards inside `infra/`**: a stale branch's apply would delete the guard and then the resource.
- **An Organizations SCP**: the only control an account admin cannot lift, but it is set from the management account,
  which the team does not run.
- **Deny updates too**: deploys could no longer push or roll the worker.

## Consequences
- An apply from a stale branch now fails with AccessDenied on the guarded resources instead of deleting them; the
  rest of that plan may already be applied. `deploy.sh` should still refuse a plan that destroys anything.
- To delete the worker on purpose: remove it from `infra/guards/`, apply that root, then apply the stack.
- A new deploying IAM user must be added to `deploy_users` (a git-ignored `*.auto.tfvars`), or it is not guarded.
- An admin can still lift the inline policy; this guards against mistakes, not against intent.
