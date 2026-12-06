# Territoria
[![CI](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml/badge.svg)](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml)

Territoria puts the three parties of a Chilean environmental assessment (SEIA) on one shared case:
the company that files the project (titular), the evaluator (SEA and the agencies) and the
neighbours (ciudadanía). Every step a case takes goes through one state machine whose rules are
written and proved in Lean 4, and each step cites its article of law. Built at
[Hack Infra Futuro 2026](https://hackinfrafuturo.cl) (Santiago, 5-6 December), Track 01
"Sociedad, Ciudades y Territorio".

- **Production:** https://territoria.hedgie.cl, deployed from `main` ([Deploy](#architecture)).
- **New to the team?** [ONBOARDING.md](ONBOARDING.md). **An agent?** [AGENTS.md](AGENTS.md).

## The problem

- **US$99.793 M of investment, 373 projects, were waiting for an environmental verdict** on
  2026-07-29, about 28% of Chile's 2025 GDP (our calculation). Source: BioBioChile on the SEA's
  Cuenta Pública, second-hand; GDP from the World Bank ([`pitch/sources.md`](pitch/sources.md) N3, N4).
- **An EIA took 790 calendar days on average in 2025**, against a legal term of 120 días hábiles
  (USS report, second-hand; Ley 19.300; [`pitch/sources.md`](pitch/sources.md) T1, T2). In two real
  expedientes we read, 67-69% of that time was spent waiting for the titular (T8).

The three parties never share one surface: each reads its own copy of the expediente, and nothing
checks that a step is legal before it is taken.

## Who it is for

| User | What Territoria gives them today |
|---|---|
| **Titular** (the company) | Its project and case, the real ICSARA observations to answer one by one, and the Adenda filed as a kernel step |
| **Evaluador** (SEA, agencies) | The case's stage and the moves the law allows from it, each with its "Fundamento"; a move the law forbids is refused with its reason |
| **Ciudadanía** (vecinos) | Projects on a map, the case's stage in plain words, and an observation sent while a participation window is open |

## What works today

On `dev`, with the demo database loaded (see [Demo](#demo-in-5-steps)):

- **A map of the SEIA's projects** from the national inventory (ADR-0019), served by
  `GET /api/map/projects`.
- **Similar projects with citations:** a point on the map returns the most similar real
  expedientes and the observations they received, each citing its document (ADR-0023, ADR-0025).
- **One case, three roles:** the Kimal - Lo Aguirre simulation runs end to end, from admission
  through ICSARA, Adenda and closing the citizen participation to the ICE
  ([`docs/demo/runbook.md`](docs/demo/runbook.md)).
- **A verified kernel:** the SEIA procedure is a table in Lean 4 (`formal/lean/`, 74 theorems, no
  `sorry`); the Python the API runs is generated from it, and CI fails on any drift (ADR-0018).
  TLA+ model-checks the parallel steps (`specs/seia_procedure/`).
- **Replay against real cases:** 142 of 180 real steps from three public expedientes are accepted
  by the kernel ([`pitch/evidence/replay-2026-12-06.txt`](pitch/evidence/replay-2026-12-06.txt)).
- **Sign-in** with Amazon Cognito (ADR-0029), **document upload** with parsing (ADR-0027,
  ADR-0032) and **notifications** from a Postgres outbox (ADR-0028).

Known gaps are listed in the runbook (section 4) and in Linear project P-HIF-7. Two matter for
anyone running it: the demo data needs the private `data/seia` submodule (HIF-190), and the API's
Docker image does not build yet (HIF-187), so run the API without Docker.

## Demo in 5 steps

The demo data comes from the private submodule `data/seia` (ADR-0014). Without access to it, the
app starts but its map and cases are empty.

1. `make setup`, then `git submodule update --init data/seia`.
2. `make db` and `docker compose up -d s3 s3-init` (the database and the object store).
3. `make demo-up` (3 to 5 minutes, safe to re-run), then `make demo-reset CASE=kimal`, which
   prints the simulation's case number `N`.
4. In two terminals: `make dev-platform-api` (http://localhost:8000/docs) and
   `make dev-platform-web` (http://localhost:5173).
5. Open http://localhost:5173/?screen=mapa for the map, then follow the click path in
   [`docs/demo/runbook.md`](docs/demo/runbook.md) with one tab per role:
   `?screen=vecino&rol=vecino`, `?screen=evaluador&rol=evaluador` (type `N`) and
   `?screen=titular&rol=titular`.

## What exists, and what we do differently

| Tool | What it does | Where Territoria differs |
|---|---|---|
| **e-SEIA** (SEA, https://seia.sea.gob.cl) | The official registry and electronic expediente: documents and their dates | Territoria reads those public documents, and adds what e-SEIA does not have: one case shared by the three parties, and a check that each step is legal before it is recorded |
| **Prisma** (Sofofa, https://prisma.sofofa.cl) | Published analysis of SEIA times and observations, after the fact | Territoria works on a live case: the legal moves, the guards still missing and the observations similar projects received |
| **Revi** (CChC) | AI-assisted review of building permits | A different permit: Territoria covers the environmental assessment (SEIA), not municipal building permits |

Sources: [`.agents/skills/corpus/sponsors/profiles.md`](.agents/skills/corpus/sponsors/profiles.md)
(Revi), [`pitch/sources.md`](pitch/sources.md) T5, T9, T10 (Prisma).

## Architecture

```mermaid
flowchart LR
  user(["Browser"])
  subgraph aws ["AWS us-east-1 (Terraform in infra/)"]
    r53["Route 53<br/>territoria.hedgie.cl"]
    acm["ACM certificate<br/>territoria.hedgie.cl, *.territoria.hedgie.cl"]
    alb["Application Load Balancer<br/>HTTPS"]
    cognito["Cognito user pool<br/>auth.territoria.hedgie.cl"]
    subgraph ecs ["ECS Fargate cluster hif, private subnets"]
      web["platform-web<br/>nginx + React"]
      api["platform-api<br/>FastAPI, SEIA kernel,<br/>notification worker"]
      db[("db<br/>PostgreSQL 18 + PostGIS<br/>db.hif.local")]
      migrate["hif-migrate<br/>one-off Alembic task"]
    end
    efs[("EFS<br/>database files, backups")]
    s3[("S3<br/>document bytes")]
    secrets["Secrets Manager<br/>DB password, API keys"]
    ecr["ECR<br/>arm64 images"]
    logs["CloudWatch Logs"]
    nat["NAT gateway"]
  end
  resend["Resend<br/>notification e-mail"]
  gha["GitHub Actions<br/>deploy.yml on push to main"]

  user -->|"territoria.hedgie.cl"| r53
  r53 --> alb
  acm -.-> alb
  user -->|"sign-in"| cognito
  alb -->|"/api/*"| api
  alb -->|"everything else"| web
  api --> db
  migrate --> db
  db --- efs
  api --> s3
  api -->|"checks access tokens"| cognito
  secrets -.-> api
  api --> nat --> resend
  web & api & db -.-> logs
  gha -->|"scripts/deploy.sh: terraform apply,<br/>push images, roll services"| ecr
  ecr --> web & api
```

- **Request path:** Route 53 resolves `territoria.hedgie.cl` to the load balancer, which sends
  `/api/*` to the API and everything else to the web app. Only the API reaches the database.
- **Deploy:** a push to `main` runs `.github/workflows/deploy.yml`, which runs `scripts/deploy.sh`:
  `terraform apply`, build and push the arm64 images to ECR, roll the ECS services, then smoke-test
  the public URL (ADR-0017).
- **Locally**, `compose.yaml` runs the same pieces without AWS: `db`, `platform-api`,
  `platform-web`, and RustFS (`s3`, `s3-init`) for the object store.
- **In code:** the API is layered `api → services → packages/db` (ADR-0003, enforced by
  `lint-imports`); the frontend does HTTP only in `apps/platform/web/src/api/`, typed from the
  OpenAPI schema (ADR-0004). Model calls go through one layer, `platform_api.services.llm` (ADR-0026).

## Built at the event, and what came from a template

- Teams started at 17:30 on Saturday 5 December
  ([schedule](.agents/skills/corpus/hackathon/schedule.md)). The first commit, `9806f68`
  (17:47), copies the team's own template, `montanon/agentic-infra` at `2245277` (MIT):
  tooling, CI, agent skills, ADRs 0001-0012 and the hackathon corpus. 192 files, no application code.
- Everything after it was written at the event: the app, the Lean kernel and TLA+ specs, the data
  model and importers, the similares matcher, the AWS infrastructure, the research and the pitch.

## Team

| Person | Branch | Main work |
|---|---|---|
| Sebastián Montagna | `seba` | SEIA kernel (Lean, TLA+), API and data model, role screens, SEIA corpus research |
| Ricardo Olalquiaga | `ricky` | The map and the similares matcher and report |
| Alonso Utreras | `alonso` | The pitch and its sourced numbers, AWS infrastructure (Terraform) |
| Trini | `trini` | Research on citizen participation ([`docs/research/participacion-ciudadana/`](docs/research/participacion-ciudadana/)) |

## How we built it

Four people and several AI agents commit to one repository. The rules every agent follows are in
[AGENTS.md](AGENTS.md); the skills, rules and hooks are in `.agents/`; work is tracked in Linear;
decisions are ADRs in [`docs/adr/`](docs/adr/README.md); sourced facts about the event, the
sponsors and the SEIA are in the `corpus` skill (`.agents/skills/corpus/`).

### Guardrails

| Guard | What it does |
|---|---|
| Red-first | On `fix/*` branches, CI runs the new tests on the old code: they must fail there |
| API drift | CI regenerates the frontend's API types and fails on any difference |
| Kernel drift | CI builds the Lean kernel, checks its proofs and regenerates `seia_fsm_gen.py`; any difference fails |
| Migrations | One Alembic history (`packages/db/migrations/`), one head; upgrade, downgrade, upgrade on `hif_test`; models match migrations |
| TLA+ | Each spec passes, and a planted-bug variant must fail (`specs/`) |
| Secrets | gitleaks scans the full history in CI |
| Hooks | Block rewrites of `main`, merges into it and `gh stack merge`; format Python; send back unproven "ready" claims |

### Branches and releases

```
feat/* and fix/* (stacks) → ricky | seba | alonso | trini → dev → main → production
```

- Each person works on their own branch ([ADR-0013](docs/adr/0013-personal-branches-feed-dev.md)):
  run `git config hif.person <your-name>` once per clone. Feature branches start from
  `origin/<person>` and their PRs target `<person>`.
- Release your slices with a `<person> → dev` PR; release `dev` with a `dev → main` PR. Both are
  merged with a **merge commit**, by a person.
- After each release to `dev`, `dev` is merged back into every personal branch. Those sync PRs
  (for example #56) look huge because they carry other people's already-merged work, not new code.
- Who is working on what: `make who` (open PRs by person; agents open draft PRs as soon as they
  start, [ADR-0015](docs/adr/0015-work-in-the-open.md)).
- A push to `main` deploys (`.github/workflows/deploy.yml` runs `scripts/deploy.sh`, with the
  repository's AWS credentials).

### Swarm stacks

L issues are built by the `swarm` skill and delivered as a stack of PRs, one per worker task
([ADR-0010](docs/adr/0010-swarm-delivers-a-stack.md),
[how stacks behave](.agents/skills/corpus/stack/gh-stack.md)). A person reviews each layer once
`bash .agents/scripts/pr.sh ready-stack <top PR>` prints `READY` for it, then merges the top PR.
Agents never merge; the hooks block it.

## Run it

**To run:** git, uv, Node 22, Docker with Compose. **To contribute:** also the GitHub CLI 2.90+
with the `gh-stack` extension (`gh extension install github/gh-stack`), jq, Docker or Java 11+ for
`make tla`, and elan for `make lean`.

```bash
make setup   # deps, pre-push hook, .claude/ links, local .env (from .env.sample)
make check   # every gate CI runs (needs the database: make db)
```

### Without Docker (works today)

1. `make setup` (Python and web dependencies, hooks, `.env`).
2. A database: `make db` starts only the Compose database, or use a native PostgreSQL 18 with
   PostGIS. Point `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` in `.env` at it.
3. `make migrate` applies the migrations; `make demo-up` also loads the demo data (needs
   `data/seia` and the object store: `OBJECT_STORE_KIND=s3-compatible` and
   `docker compose up -d s3 s3-init`). `make seed-demos` reloads the four benchmark cases;
   `make demo-reset [CASE=kimal]` starts a fresh simulation, history kept.
4. In two terminals: `make dev-platform-api` (http://localhost:8000/docs) and
   `make dev-platform-web` (http://localhost:5173, proxies `/api` to :8000).
5. Tests and `make check` use a second database, `hif_test`. The Compose database creates it on
   its first start (`packages/db/initdb/20-create-test-db.sql`). On a native server create it
   once: `CREATE DATABASE hif_test;`, then, connected to it, `CREATE EXTENSION postgis;`.

### With Docker

`make up` (same as `docker compose up -d --build --wait`) builds the images and starts five
services: `db`, `platform-api`, `platform-web`, `s3` and `s3-init`. **It fails today:** the API
image leaves out a workspace package it imports (HIF-187). Until that is fixed, use the steps
above. `make down` stops the stack; the database volume `db-data` is kept
(`docker compose down -v` deletes it).

| Service | URL | Host port variable | Port in the container |
|---|---|---|---|
| platform-web | http://localhost:5173 | `PLATFORM_WEB_PORT` (5173) | 8080 |
| platform-api | http://localhost:8000/docs | `PLATFORM_API_PORT` (8000) | 8000 |
| db | localhost:5432 | `DB_PORT` (5432) | 5432 |

A port is taken? Set its variable in `.env` or the shell, for example `DB_PORT=55432 make up`.
`GET /api/health` reports whether the database is reachable. The database image is
`packages/db/postgis/Dockerfile` (PostgreSQL 18 + PostGIS 3.7 from the PGDG packages; native on
Apple Silicon and amd64).

## Layout

```
apps/platform/api/   the API (api → services → db)        apps/platform/web/  its React + Vite frontend
packages/db/         models, repositories, importers, migrations
packages/similares/  the similar-projects matcher and its committed expediente data
packages/documents/  document storage (S3) and text
packages/web/        shared frontend: design system, data layer, lint (ADR-0021)
packages/map-data/   the map dataset's manifest and licences
services/docparse/   the document parsing service (docling, ADR-0032)
formal/lean/         the SEIA kernel in Lean 4 (ADR-0018)   specs/   TLA+ models
infra/               Terraform for AWS (ADR-0017)           compose.yaml   the local stack
pitch/               the pitch: slides, sourced numbers, evidence
data/seed/           public seed data (SEIA snapshot, references)
data/seia/           private submodule: raw SEIA documents (ADR-0014)
archive/citizen/     the parked citizen app (ADR-0022)
tests/               backend and tooling tests            scripts/           checks, importers, replay
docs/                ADRs, demo runbook, data notes, design, research, hand-offs
.agents/             skills, rules, hooks, corpus (every agent)
```

## Data and licence

The code is under the [MIT licence](LICENSE). The data is not:

- `data/seed/seia/` is the SEA's public ArcGIS inventory and references, stored unchanged; the SEA
  publishes no licence for it ([`docs/data/seia-seed.md`](docs/data/seia-seed.md), ADR-0019).
- `packages/similares/hif_similares/data/` holds facts mined from public e-SEIA expedientes
  (ADR-0025).
- `packages/map-data/` lists each source and its terms in its own
  [README](packages/map-data/README.md).
- All project data is treated as public (ADR-0024); no secrets are in the repository (ADR-0008).
