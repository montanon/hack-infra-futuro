#!/usr/bin/env bash
# Deploy to AWS (ECS Fargate, ARM64): terraform apply, build and push the images to ECR, roll the services,
# smoke-test the public URL. The same script runs in GitHub Actions (.github/workflows/deploy.yml) and on a
# laptop. The docparse image (ADR-0032) is built, pushed and rolled only when services/docparse changed (HIF-244).
# Credentials: AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY from the environment (GitHub secrets), or, when they are
# unset, from the git-ignored `.awscredentials` file at the repo root (lines of `export NAME=value`).
#
#   scripts/deploy.sh                    everything
#   scripts/deploy.sh --skip-terraform   images and services only
#   scripts/deploy.sh --skip-images      terraform only
#   scripts/deploy.sh --db               also rebuild the database image and restart the db service (short downtime)
#   scripts/deploy.sh --seed             also load the public demo into the database (scripts/seed_public.sh, HIF-235)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

REGION="${AWS_REGION:-us-east-1}"
PROJECT="${PROJECT:-hif}"
CLUSTER="${CLUSTER:-$PROJECT}"
APP_SERVICES=(platform-api platform-web)
# The e-SEIA fetcher worker is never built, pushed or rolled here (HIF-275): a redeploy takes about an hour. Terraform
# still declares it (infra/seia_fetcher.tf, ADR-0036), so no deploy deletes it; infra/guards denies deleting it (ADR-0038).
RUN_TERRAFORM=1
RUN_IMAGES=1
RUN_DB=0
RUN_SEED=0

for arg in "$@"; do
  case "$arg" in
    --skip-terraform) RUN_TERRAFORM=0 ;;
    --skip-images) RUN_IMAGES=0 ;;
    --db) RUN_DB=1 ;;
    --seed) RUN_SEED=1 ;;
    -h | --help) sed -n '2,12p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

log() { printf '\n==> %s\n' "$*"; }

if [[ -z "${AWS_ACCESS_KEY_ID:-}" || -z "${AWS_SECRET_ACCESS_KEY:-}" ]]; then
  if [[ -f .awscredentials ]]; then
    # shellcheck disable=SC1091
    eval "$(cat .awscredentials)"
  else
    echo "No AWS credentials: set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or create .awscredentials" >&2
    exit 1
  fi
fi
export AWS_DEFAULT_REGION="$REGION" AWS_REGION="$REGION" AWS_PAGER=""

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
REGISTRY="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
TAG="$(git rev-parse --short HEAD)"
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || TAG="${TAG}-dirty"
log "Deploying ${TAG} to account ${ACCOUNT}, region ${REGION}"

log "Terraform"
terraform -chdir=infra init -input=false -backend-config="bucket=${PROJECT}-tfstate-${ACCOUNT}" >/dev/null
if [[ "$RUN_TERRAFORM" == 1 ]]; then
  terraform -chdir=infra apply -auto-approve -input=false
fi

if [[ "$RUN_IMAGES" == 1 ]]; then
  log "Build (linux/arm64) and push to ECR"
  # The SEA's ICSARA observation texts reach the image only as the git-ignored export (observation_text.py).
  if [[ -d data/seia/docs || -d data/seia/gold ]]; then
    uv run python -m scripts.seia_replay.observation_text export
  else
    echo "data/seia is not checked out: the image goes without the ICSARA observation text"
  fi
  # The ECS tasks are ARM64: build for it everywhere (native on Apple Silicon and on GitHub's ARM runners).
  export DOCKER_DEFAULT_PLATFORM=linux/arm64
  # Compose names images <project>-<service>, and COMPOSE_PROJECT_NAME in the caller's shell would change <project>:
  # the build would then tag other names and the push below would send the previous deploy's image (HIF-221).
  export COMPOSE_PROJECT_NAME="$PROJECT"
  # compose.yaml demands DB_PASSWORD even to build; the build never reads it.
  DB_PASSWORD="${DB_PASSWORD:-build-only}" docker compose build "${APP_SERVICES[@]}"
  aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY" >/dev/null
  push() { # <local image> <ecr repository>
    docker tag "$1" "${REGISTRY}/${2}:${TAG}"
    docker tag "$1" "${REGISTRY}/${2}:latest"
    docker push --quiet "${REGISTRY}/${2}:${TAG}"
    docker push --quiet "${REGISTRY}/${2}:latest"
  }
  for service in "${APP_SERVICES[@]}"; do push "${PROJECT}-${service}" "${PROJECT}-${service}"; done
  # docparse (ADR-0032, HIF-244): rebuilt only when services/docparse changed. The image is large (torch, models) and a
  # roll restarts every parse in flight, so it is tagged with the directory's git tree hash and skipped when ECR has it.
  DOCPARSE_TAG="docparse-$(git rev-parse HEAD:services/docparse)"
  DOCPARSE_DIRTY="$(git status --porcelain -- services/docparse)"
  ROLL_DOCPARSE=0
  if [[ -n "$DOCPARSE_DIRTY" ]] \
    || ! aws ecr describe-images --repository-name "${PROJECT}-docparse" --image-ids imageTag="$DOCPARSE_TAG" >/dev/null 2>&1; then
    docker build --quiet -t "${PROJECT}-docparse:build" services/docparse
    push "${PROJECT}-docparse:build" "${PROJECT}-docparse"
    # A build of uncommitted files is never tagged as the committed tree.
    if [[ -z "$DOCPARSE_DIRTY" ]]; then
      docker tag "${PROJECT}-docparse:build" "${REGISTRY}/${PROJECT}-docparse:${DOCPARSE_TAG}"
      docker push --quiet "${REGISTRY}/${PROJECT}-docparse:${DOCPARSE_TAG}"
    fi
    ROLL_DOCPARSE=1
  fi
  if [[ "$RUN_DB" == 1 ]]; then
    docker build --quiet -t "${PROJECT}-db:build" packages/db/postgis
    push "${PROJECT}-db:build" "${PROJECT}-db"
  fi

  log "Roll the services (they pull :latest; the API migrates on start)"
  # --task-definition <family> picks the family's latest revision, the one Terraform registered last, so a change to a
  # container's environment (e.g. the Cognito settings, ADR-0029) reaches the running tasks.
  for service in "${APP_SERVICES[@]}"; do
    # The family name (no revision) means the latest ACTIVE revision, so env and secret changes made by
    # `terraform apply` reach the service; the services ignore task_definition in Terraform.
    aws ecs update-service --cluster "$CLUSTER" --service "$service" \
      --task-definition "${PROJECT}-${service}" --force-new-deployment >/dev/null
  done
  if [[ "$RUN_DB" == 1 ]]; then
    aws ecs update-service --cluster "$CLUSTER" --service db --force-new-deployment >/dev/null
  fi
  [[ "$ROLL_DOCPARSE" == 0 ]] || aws ecs update-service --cluster "$CLUSTER" --service docparse --task-definition "${PROJECT}-docparse" --force-new-deployment >/dev/null
  aws ecs wait services-stable --cluster "$CLUSTER" --services "${APP_SERVICES[@]}"
  [[ "$RUN_DB" == 0 ]] || aws ecs wait services-stable --cluster "$CLUSTER" --services db
  [[ "$ROLL_DOCPARSE" == 0 ]] || aws ecs wait services-stable --cluster "$CLUSTER" --services docparse
fi

if [[ "$RUN_SEED" == 1 ]]; then
  log "Seed the public demo (one-off task, the migrate task definition with seed_public.sh as its command)"
  run_task="$(terraform -chdir=infra output -raw migrate_run_task_command)"
  task="$(eval "$run_task --overrides '{\"containerOverrides\":[{\"name\":\"migrate\",\"command\":[\"sh\",\"scripts/seed_public.sh\"]}]}' --query 'tasks[0].taskArn' --output text")"
  # run-task exits 0 with no task and a `failures` list when it cannot place one: say so, not a bad-ARN error.
  [[ "$task" == arn:* ]] || { echo "run-task placed no task (${task}): see its failures" >&2; exit 1; }
  echo "task: ${task}"
  aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$task"
  code="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$task" --query 'tasks[0].containers[0].exitCode' --output text)"
  echo "seed exit code: ${code}"
  [[ "$code" == 0 ]] || { echo "the seed failed: read its log in the migrate log group" >&2; exit 1; }
fi

log "Smoke test"
FAILED=0
while read -r app url; do
  code="$(curl -s -o /dev/null -m 20 -w '%{http_code}' "${url}/api/health" || true)"
  echo "${app}: ${url}/api/health -> ${code}"
  [[ "$code" == 200 ]] || FAILED=1
done < <(terraform -chdir=infra output -json app_urls | python3 -c 'import json,sys; print("platform", json.load(sys.stdin)["platform"])')
exit "$FAILED"
