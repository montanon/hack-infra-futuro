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

**In two minutes:**

| Look at | Where |
|---|---|
| The SEIA's 29,519 projects on a map, with similar past expedientes and the observations they got | https://territoria.hedgie.cl/?screen=mapa (public) |
| One case moved by three roles, each step checked by the kernel and citing its article | [Demo in 5 steps](#demo-in-5-steps); in production the role screens need an invited account |
| The rules of the procedure, proved | [`formal/lean/`](formal/lean/) (74 theorems, no `sorry`), the Python generated from them, and CI failing on drift |
| The kernel against real expedientes | [`pitch/evidence/replay-2026-12-06.txt`](pitch/evidence/replay-2026-12-06.txt): 142 of 180 real steps accepted |
| Why each decision was taken | [`docs/adr/`](docs/adr/README.md) |
| The numbers behind the claims | [Results](#results) |
| The platform working, recorded | [Videos](#videos) |

### Un expediente, tres miradas

```mermaid
flowchart TB
    E["Empresas con proyectos<br/>Titulares"]
    G["Agentes de gobierno<br/>Evaluadores y servicios"]
    C["Ciudadanía<br/>Vecinas, vecinos y organizaciones"]
    EXP["Un expediente<br/>y la fuente legal de cada paso"]
    E ---|"Ingreso y observaciones"| G
    G ---|"Participación ciudadana"| C
    C ---|"Transparencia del proyecto"| E
    EXP -.- E
    EXP -.- G
    EXP -.- C
```

This is the triad from the landing page ([`apps/platform/web/src/features/landing/Triad.tsx`](apps/platform/web/src/features/landing/Triad.tsx), labels from `audiences.ts`): three parties around one expediente, each step tied to its legal source.

| Party | What it gets | Moment |
|---|---|---|
| Empresas con proyectos | Llega a la evaluación sabiendo qué te van a pedir. | Antes de ingresar |
| Agentes de gobierno | Avanza el expediente solo por los pasos que la ley permite. | Durante la evaluación |
| Ciudadanía | Entiende qué se quiere construir cerca de ti, y opina con base. | En tu territorio |

## The problem

All figures are sourced, dated and rated in [`pitch/sources.md`](pitch/sources.md) (IDs in brackets).

| | |
|---|---|
| Legal deadline for an evaluation | DIA 60 días hábiles, EIA 120 (Ley 19.300; [T1], official) |
| Real average time in 2025 | DIA **304 days**, EIA **790 days**, calendar days (USS 2026; [T2, T3], second-hand) |
| Projects past their legal terms | **77%** in 2025 (USS 2026; [T6], second-hand) |
| Investment waiting for a verdict | **US$99.8 billion** in 373 projects on 2026-07-29, about 28% of Chile's 2025 GDP (SEA via BioBioChile; GDP from the World Bank, our calculation; [N3, N4], second-hand) |
| Cost of the delay | **US$1.3 billion** (U. de Chile, 2025, partial) to **US$2.96 billion** (USS 2026, for 2025) a year ([C1, C2], second-hand) |
| Time spent waiting for the titular's answers | **67%** of Kimal - Lo Aguirre's 744 days, 69% of a data-centre DIA's (e-SEIA Plazos views; [T8], our reading, N = 2) |

Much of that time is the case waiting for the titular's answers to rounds of observations (ICSARA
and Adenda), and the three parties never share one surface: each reads its own copy of the
expediente, and nothing checks that a step is legal before it is taken.

## Who it is for

| User | What Territoria gives them today |
|---|---|
| **Titular** (the company) | Its project and case, the real ICSARA observations to answer one by one, and the Adenda filed as a kernel step |
| **Evaluador** (SEA, agencies) | The case's stage and the moves the law allows from it, each with its "Fundamento"; a move the law forbids is refused with its reason |
| **Ciudadanía** (vecinos) | Projects on a map, the case's stage in plain words, and an observation sent while a participation window is open |

## How it works

A case moves through five layers, each one a part of this repository:

1. **Data in.** The SEA's public ArcGIS inventory (29,519 projects, `data/seed/seia/`) feeds the map.
   Public e-SEIA expedientes are mined into facts for the similar-projects matcher
   (`packages/similares/`, ADR-0025), and their documents go to the object store, where `docparse` reads them
   (ADR-0027, ADR-0032).
2. **One shared case.** A titular files a project. The case, its documents and its history live in
   PostgreSQL + PostGIS (`packages/db/`), and the titular, the evaluador and the vecinos all read the same case.
3. **The kernel decides every step.** A step (admit, issue an ICSARA, file the Adenda, close the
   participation, issue the ICE) is an event sent to the SEIA state machine. The machine is a table in Lean 4
   (`formal/lean/`), and the Python the API runs is generated from it (ADR-0018). The kernel either accepts
   the step, citing its article of law, or refuses it and names the guard still missing ("Falta acreditar:
   …"). Nothing else changes a case's state.
4. **Each role sees what it can do.**
   - The **evaluador** sees only the moves the law allows from the current stage, each with its
     "Fundamento".
   - The **titular** answers the real ICSARA observations one by one and files the Adenda.
   - **Vecinos** follow the stage in plain words and send observations while the participation
     window is open.
5. **Help from precedents.** Before filing, the titular can run an agent that reads the draft DIA against
   what the SEA asked comparable projects in their first ICSARA. The evaluador gets an independent review
   guide for the same case. Model calls go through one layer, `platform_api.services.llm` (ADR-0026).

Around them: a step that concerns someone queues an e-mail in the same transaction (a Postgres outbox,
ADR-0028), sign-in is Amazon Cognito (ADR-0029), and the whole stack runs on AWS ECS from `main`
([Architecture](#architecture)).

## What works today

On `main`, with the demo database loaded (see [Demo](#demo-in-5-steps)):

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
- **Precedent review before filing** (HIF-246): the "Nuevo ingreso" form reviews a draft DIA chapter by
  chapter, against the first ICSARA of comparable projects. The evaluador gets a review guide
  ("Guía de revisión"), and "Prueba ciega ST5" replays the blind test ([Results](#results);
  [runbook §6](docs/demo/runbook.md)).
- **A real expediente played live** (HIF-248): `make demo-live CASE=kimal` replays a real record onto a new
  simulation case, one document at a time, with its PDFs, while the three role screens follow it (local only:
  the PDFs come from the private submodule).
- **Sign-in** with Amazon Cognito (ADR-0029), **document upload** with parsing (ADR-0027,
  ADR-0032) and **notifications** from a Postgres outbox (ADR-0028).

## Results

Measured on 2026-12-06. Each figure links to the file or command it comes from.

| What | Result | Source |
|---|---|---|
| Backend tests (pytest) | **2,450** tests, green in CI on every PR | `uv run pytest --collect-only -q`; [CI](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml) |
| Frontend tests (Vitest) | **829** tests, green in CI | `cd apps/platform/web && npx vitest list` |
| Proofs of the procedure | **74** Lean 4 theorems, no `sorry`; CI rebuilds them and fails if the generated Python drifts | [`formal/lean/`](formal/lean/) |
| Model checking | 2 TLA+ specs (`seia_procedure`, `case_writer`) pass, and each one's planted-bug variant fails, as it should | [`specs/`](specs/), `make tla` |
| Kernel against real expedientes | **142 of 180** real steps accepted (79%): Cerrillos 63/83, ST5 51/69, EDCSCL11 28/28. The final state equals the real outcome in **2 of 3** cases. ST5 stops at the Adenda review, because PAC requests are not modelled yet | [`pitch/evidence/replay-2026-12-06.txt`](pitch/evidence/replay-2026-12-06.txt), `uv run python -m scripts.seia_replay.replay`; [`pitch/sources.md`](pitch/sources.md) B1 |
| What the kernel refuses, and why | Every rejection is a procedure outside the model, named with its article: invalidación (Ley 19.880 art. 53), or a recurso de reposición outside early termination (art. 59) | the same replay file |
| Precedent review, blind test on ST5 | The agent never saw ST5's real ICSARA. Its warnings matched **18 of the 125** real observations of the first ICSARA: a second model proposed 20 matches, and we discarded 2 by hand. Of the 26 observations our gold set rates as detectable from the DIA, it matched **2**. Only one comparable project had a first ICSARA, so n is small, and the screen says so | `measured` in [`fixture.json`](apps/platform/web/src/features/precedents/fixture.json); [runbook §6](docs/demo/runbook.md) |
| Pitch | 10 scenes at 1920x1080 and 1366x768: 0 console errors, 0 external requests, 0 overflowing texts | [`pitch/evidence/report.md`](pitch/evidence/report.md) |

## Demo in 5 steps

Set up the demo database first ([Run it](#the-demo)). The full click path, talking points and
fallbacks are in [`docs/demo/runbook.md`](docs/demo/runbook.md). Start with
`make demo-reset CASE=kimal`; it prints the simulation's case number `N`. Use one tab per role:
`?screen=vecino&rol=vecino`, `?screen=evaluador&rol=evaluador` and `?screen=titular&rol=titular`.

1. **Vecino**: open the Kimal card ("Ver el proyecto"). The PAC window is "Abierta"; write an
   observation and send it ("Recibimos tu observación").
2. **Evaluador**: open case `N`. Each possible step shows its "Fundamento"; "Emitir ICSARA" cites
   RSEIA arts. 38, 50. The case moves to "Esperando Adenda".
3. **Titular**: open Kimal, tab "Preguntas del SEA (ICSARA)": 346 real round-1 observations (a labelled sample
   of the 1,697). Answer a few, attach a PDF, "Presentar la Adenda".
4. **Evaluador**: "Emitir ICE" is refused, "Falta acreditar: que se cierre la participación ciudadana": the kernel will
   not issue the ICE while the PAC is open. "Cerrar participación ciudadana", then "Emitir ICE".
5. **Vecino**: reload. The timeline says "Se cerró la participación ciudadana", the window reads
   "Cerrada", and a late observation is refused.

## Videos

Clips recorded from the running platform, with no mock-ups (`pitch/tools/record-demos.mjs`, see
[`pitch/README.md`](pitch/README.md)):

| Clip | What it shows | Length |
|---|---|---|
| [Mapa de proyectos](pitch/demos/clips/mapa.mp4) | Filter the SEIA's projects, fly to Kimal and open its card | 14 s |
| [Vista del titular](pitch/demos/clips/titular.mp4) | The case's stage and what the titular must do next, with the law | 14 s |
| [Observaciones del ICSARA](pitch/demos/clips/observaciones.mp4) | Answering the real ICSARA, chapter by chapter | 15 s |
| [Vista del evaluador](pitch/demos/clips/evaluador.mp4) | The ICE waits until the citizen participation closes | 15 s |

Longer walkthroughs of the whole platform will be added here.

## What exists, and what we do differently

| Tool | What it does | Where Territoria differs |
|---|---|---|
| **e-SEIA** (SEA, https://seia.sea.gob.cl) | The official registry and electronic expediente: public search of expedientes, their documents and dates; citizens follow open participation there. No API | Territoria reads those public documents, and adds what e-SEIA does not have: one case shared by the three parties, and a check that each step is legal before it is recorded |
| **Prisma** (Sofofa, https://prisma.sofofa.cl) | Published analysis of SEIA times and observations, after the fact | Territoria works on a live case: the legal moves, the guards still missing and the observations similar projects received |
| **Revi** (CChC) | AI-assisted review of building permits | A different permit: Territoria covers the environmental assessment (SEIA), not municipal building permits |

Sources: [`.agents/skills/corpus/seia/systems-and-data.md`](.agents/skills/corpus/seia/systems-and-data.md)
(e-SEIA), [`.agents/skills/corpus/sponsors/profiles.md`](.agents/skills/corpus/sponsors/profiles.md)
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

The event's rules accept a general-purpose template when the README declares it (corpus
[`hackathon/rules-and-judging.md`](.agents/skills/corpus/hackathon/rules-and-judging.md), "Safe
assumptions"). Teams started at 17:30 on Saturday 5 December
([schedule](.agents/skills/corpus/hackathon/schedule.md)). The first commit, `9806f68`
(2026-12-05 17:47, "chore: start from the agentic-infra template", 192 files), copies the team's
own template, `montanon/agentic-infra` at `2245277` (MIT):

- **From the template**: the agent tooling (`AGENTS.md`, `.agents/` skills, rules, hooks and
  subagents, the `.claude/`, `.codex/`, `.devin/` and `.kiro/` adapters), the CI gates and their
  scripts (lint, types, API drift, migrations, red-first, gitleaks, the ADR index), ADRs 0001-0012,
  an example FastAPI + React "items" app, an example TLA+ spec (`specs/webhook_idempotency`), and a
  first corpus of public facts on the event, its sponsors and the SEIA, researched before the event.
- **Built at the event**, every commit after `9806f68`: the platform app (`apps/platform`), the Lean
  kernel and its proofs (`formal/lean`), the generator and drift check, the SEIA TLA+ specs, the
  data model and migrations, the importers, the similar-projects matcher, the document pipeline
  and `docparse`, the map dataset, the AWS infrastructure, ADRs 0013 onwards, most of the corpus
  (benchmark cases, gold sets, holidays, process map), the research and the pitch.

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

### The demo

```bash
make setup                                   # deps, hooks, local .env (from .env.sample)
docker compose up -d --wait db s3 s3-init    # PostgreSQL 18 + PostGIS, and the object store
make demo-up                                 # migrations, data, the demo cases, then make demo-check (3-5 min, safe to re-run)
make demo-reset CASE=kimal                   # a fresh Kimal simulation; prints its case number N
make dev-platform-api                        # http://localhost:8000/docs
make dev-platform-web                        # in another terminal: http://localhost:5173; the map is at /?screen=mapa
```

From a public clone, `make demo-up` builds the **public demo** (Kimal - Lo Aguirre and ST5, from
the committed seed data and the corpus) and says so. With the private submodule `data/seia` (the
team's archive of real SEIA expedientes, access by invitation; ADR-0014;
`git submodule update --init data/seia`) it builds all four demos with the full replay. The
[runbook](docs/demo/runbook.md) lists what each path contains.

### Local development

1. `make setup` (Python and web dependencies, hooks, `.env`).
2. A database: `make db` starts only the Compose database, or use a native PostgreSQL 18 with
   PostGIS. Point `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` in `.env` at it.
3. `make migrate` applies the migrations; `make demo-up` also loads the demo data (needs the
   object store: `docker compose up -d --wait s3 s3-init`; see [The demo](#the-demo)).
   `make seed-demos` reloads the four benchmark cases (needs `data/seia`);
   `make demo-reset [CASE=kimal]` starts a fresh simulation, history kept.
4. In two terminals: `make dev-platform-api` (http://localhost:8000/docs) and
   `make dev-platform-web` (http://localhost:5173, proxies `/api` to :8000).
5. Tests and `make check` use a second database, `hif_test`. The Compose database creates it on
   its first start (`packages/db/initdb/20-create-test-db.sql`). On a native server create it
   once: `CREATE DATABASE hif_test;`, then, connected to it, `CREATE EXTENSION postgis;`.

### With Docker

`compose.yaml` defines the whole local stack as six services: `db`, `platform-api`,
`platform-web`, `s3`, `s3-init` (a one-shot that creates the bucket) and `seia-fetcher` (on-demand
expediente downloads, ADR-0036). `make up` builds and
starts them and returns once they are healthy; the API applies the Alembic migrations when it
starts. `make down` stops them and keeps the database volume `db-data`; `docker compose down -v`
deletes it and every row in it. Production runs the same services on ECS Fargate.

| Service | URL | Host port variable | Port in the container |
|---|---|---|---|
| platform-web | http://localhost:5173 | `PLATFORM_WEB_PORT` (5173) | 8080 |
| platform-api | http://localhost:8000/docs | `PLATFORM_API_PORT` (8000) | 8000 |
| db | localhost:5432 | `DB_PORT` (5432) | 5432 |
| s3 (RustFS) | localhost:9000 | `S3_PORT` (9000) | 9000 |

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
packages/seia_fetch/ the on-demand expediente fetcher (ADR-0036)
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
