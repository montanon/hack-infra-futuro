# hack-infra-futuro: una plataforma para el SEIA

[![CI](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml/badge.svg)](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml)

A platform for Chile's environmental assessment system (SEIA) where the three parties to an
assessment work on the same case: the **titular** who files the project, the **evaluador** at the
SEA who assesses it, and the **vecino** who lives next to it. Built at Hack Infra Futuro 2026
(Santiago, 5-6 December), Track 01 Sociedad, Ciudades y Territorio.

What makes it different:
- **A verified kernel.** The SEIA procedure is a table of rules in Lean 4, each row citing its
  article of Ley 19.300 or the RSEIA. Lean checks proofs about the table (for example
  `every_row_cites_a_source`, `no_rca_without_ice`, `terminal_states_are_dead_ends`), and the
  Python the API runs is **generated** from it (`make gen-fsm`); CI fails on any drift. A case
  changes state only through the kernel; a refused step comes back with its legal reason (HTTP 409).
  TLA+ model-checks the concurrent parts and replays its behaviours against the generated Python.
- **Three role UIs on one case**: vecino, evaluador and titular, demonstrated on a simulation of a
  real expediente, the HVDC line **Kimal - Lo Aguirre** (an EIA across 5 regions, 448 documents,
  real ICSARA round 1).
- **Real public data**: SEIA projects on a map, similar past projects and the observations they
  received, and a replay of real expedientes through the kernel.

## The problem

All figures are sourced, dated and rated in [`pitch/sources.md`](pitch/sources.md) (IDs in brackets).

| | |
|---|---|
| Legal deadline for an evaluation | DIA 60 días hábiles, EIA 120 (Ley 19.300; [T1], official) |
| Real average time in 2025 | DIA **304 days**, EIA **790 days**, calendar days (USS 2026; [T2, T3], second-hand) |
| Projects past their legal terms | **77%** in 2025 (USS 2026; [T6], second-hand) |
| Investment waiting for a verdict | **US$99.793 M** in 373 projects, July 2026 (SEA via BioBioChile; [N3], second-hand) |
| Cost of the delay | **US$1.300 M** (U. de Chile, 2025, partial) to **US$2.960 M** (USS, 2025) a year ([C1, C2], second-hand) |
| Time spent waiting for the titular's answers | **67%** of Kimal - Lo Aguirre's 744 days, 69% of a data-centre DIA's (e-SEIA Plazos views; [T8], our reading, N = 2) |

Much of that time is the case waiting for the titular's answers to rounds of observations (ICSARA
and Adenda), and the three parties never share one view of where the case stands, what the law
allows next, and why.

## Who it is for

| Role | Screen | What they get today |
|---|---|---|
| **Vecino** (citizen) | "Vecino" | The case's stage and history, its participation windows, and an observation form that accepts input only while the PAC is open |
| **Evaluador** (SEA) | "Evaluación" | The case's current stage and every step the law allows from it, each with its "Fundamento" (article); guarded steps say what is missing |
| **Titular** (proponent) | "Titular" | Their projects, the real ICSARA's observations to answer one by one, the Adenda filing and document uploads |

Plus a map of SEIA projects (`?screen=mapa`) and a similar-projects consulta.

## Demo in 5 steps

The full click path, talking points and fallbacks are in [`docs/demo/runbook.md`](docs/demo/runbook.md).
Start with `make demo-reset CASE=kimal`; it prints the simulation's case id `N`.

1. **Vecino**: open the Kimal card ("Ver el proyecto"). The PAC window is "Abierta"; write an
   observation and send it ("Recibimos tu observación").
2. **Evaluador**: open case `N`. Each possible step shows its "Fundamento"; "Emitir ICSARA" cites
   RSEIA arts. 38, 50. The case moves to "Esperando Adenda".
3. **Titular**: open Kimal, tab "Responder ICSARA": the 346 real round-1 observations. Answer a few,
   attach a PDF, "Presentar Adenda".
4. **Evaluador**: "Emitir ICE" is refused, "Falta acreditar: participation_closed": the kernel will
   not issue the ICE while the PAC is open. "Cerrar participación ciudadana", then "Emitir ICE".
5. **Vecino**: reload. The timeline says "Se cerró la participación ciudadana", the window reads
   "Cerrada", and a late observation is refused.

## Run it

Requires git, uv, Node 22 and Docker with Compose.

**The demo, with the private data submodule** (`data/seia`, access by invitation; ADR-0014):

```bash
make setup                   # deps, hooks, local .env (from .env.sample)
make db                      # PostgreSQL 18 + PostGIS
# in .env: OBJECT_STORE_KIND=s3-compatible (demo-up stops if the object store is missing)
docker compose up -d s3 s3-init   # the object store the titular's uploads go to
make demo-up                 # migrations, public snapshot, cases, the four demo cases; then checks counts (3-5 min)
make demo-reset CASE=kimal   # a fresh Kimal simulation; prints its case id
make dev-platform-api        # http://localhost:8000/docs
make dev-platform-web        # http://localhost:5173
```

**The whole stack in Docker**: `make up` builds and starts five services (`db`, `platform-api`,
`platform-web`, `s3` and `s3-init`, which creates the bucket and exits) and returns once they are
healthy; the web app is on http://localhost:5173. Without the submodule the map works from the
committed dataset, but the demo cases are not seeded.

## How it compares

| Tool | What it does | What this adds |
|---|---|---|
| **e-SEIA** (SEA) | The official file system: public search of expedientes and their documents; citizens follow open participation there. No API (corpus `seia/systems-and-data.md`) | One case shared by the three parties, the steps the law allows next with their articles, and rules that are proved and generated rather than hand-coded |
| **Prisma** (Sofofa) | Statistics on SEIA processing times and observations (`pitch/sources.md` T5, T9, T10) | Works on a single case as it moves, not on aggregates |
| **Revi** (CChC) | AI-assisted review of building permits, not environmental assessment (corpus `sponsors/profiles.md`) | The SEIA procedure itself |

## What came from a template, and what was built at the event

The event's rules accept a general-purpose template when the README declares it (corpus
`hackathon/rules-and-judging.md`, "Safe assumptions"). The first commit, `9806f68`
(2026-12-05 17:47, "chore: start from the agentic-infra template", 192 files), is that template:

- **From the template**: the agent tooling (`AGENTS.md`, `.agents/` skills, rules, hooks and
  subagents, the `.claude/`, `.codex/`, `.devin/` and `.kiro/` adapters), the CI gates and their
  scripts (lint, types, API drift, migrations, red-first, gitleaks, the ADR index), ADRs 0001-0012,
  an example FastAPI + React "items" app, an example TLA+ spec (`specs/webhook_idempotency`), and a
  first corpus of public facts on the event, its sponsors and the SEIA, researched before the event.
- **Built at the event**, every commit after `9806f68`: the platform app (`apps/platform`), the Lean
  kernel and its proofs (`formal/lean`), the generator and drift check, the SEIA TLA+ specs, the
  data model and migrations, the importers, the similar-projects matcher, the document pipeline
  and `docparse`, the map dataset, the AWS infrastructure, ADRs 0013 onwards, most of the corpus
  (benchmark cases, gold sets, holidays, process map) and the pitch.

## How we built it

Four people and their coding agents, working through Linear issues, small PRs and an independent
review lens on every change. [ONBOARDING.md](ONBOARDING.md) is for people, [AGENTS.md](AGENTS.md)
for agents.

To contribute you also need the GitHub CLI 2.90+, jq and the `gh-stack` extension
(`gh extension install github/gh-stack`); Docker or Java 11+ for `make tla`, elan for `make lean`.
`make check` runs every gate CI runs (it needs the database: `make db` or `make up`).

### Run with Docker, in detail
Needs Docker and Docker Compose (`docker compose version`).
1. Create `.env` once: `make setup`, or just `cp .env.sample .env`. Compose reads the database
   settings (`DB_NAME`, `DB_USER`, `DB_PASSWORD`) and the host ports from it.
2. Start everything: `make up` (same as `docker compose up -d --build --wait`). It starts five
   services, `db`, `platform-api`, `platform-web`, `s3` and `s3-init` (a one-shot that creates the
   bucket), and returns once they are healthy. The API applies
   the Alembic migrations when it starts.
3. Open the app:
| Service | URL | Host port variable | Port in the container |
|---|---|---|---|
| platform-web | http://localhost:5173 | `PLATFORM_WEB_PORT` (5173) | 8080 |
| platform-api | http://localhost:8000/docs | `PLATFORM_API_PORT` (8000) | 8000 |
| db | localhost:5432 | `DB_PORT` (5432) | 5432 |
| s3 (RustFS) | localhost:9000 | `S3_PORT` (9000) | 9000 |
A port is taken on your machine? Set its variable in `.env` or the shell, for example
`DB_PORT=55432 make up`. The web app serves the frontend and forwards `/api` to the API;
only the API talks to the database. `GET /api/health` on the API (or through the web app)
reports whether the database is reachable.
- **Data persists**: the database lives in the named volume `db-data`, so it survives
  `make down` / `docker compose down` and the next `make up`. `docker compose down -v` deletes
  the volume and every row in it.
- **Logs and status**: `docker compose ps`, `docker compose logs -f platform-api`.
- **Database image**: `packages/db/postgis/Dockerfile` (PostgreSQL 18 + PostGIS 3.7 from the PGDG
  packages). It builds natively on Apple Silicon and on amd64. The official `postgis/postgis:18-*`
  images are amd64 only. If you ran an earlier version of this stack, a volume made by that image
  still works; if it does not start, `docker compose down -v` recreates it (test data only).
### Run without Docker
The app runs on your machine; they still need a PostgreSQL 18 + PostGIS server.
1. `make setup` (Python and web dependencies, hooks, `.env`).
2. A database: `make db` starts only the Compose database, or use a native PostgreSQL 18 with
   PostGIS installed. Point `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` in
   `.env` at it.
3. `make migrate` applies the migrations to the dev database.
4. Run each piece in its own terminal:
```bash
make dev-platform-api   # http://localhost:8000/docs
make dev-platform-web   # http://localhost:5173 (proxies /api to :8000)
```
   The demo database from scratch, then its counts checked: `make demo-up` (about 5 min, also on a re-run). It needs the private `data/seia` submodule and the object store the titular's uploads go to: `OBJECT_STORE_KIND=s3-compatible`, the RustFS container from `compose.yaml` (`docker compose up -d s3 s3-init`, HIF-104); it stops first if either is missing.
   Demo data (needs `data/seia`): `make seed-demos` loads the four benchmark cases; `make demo-reset [CASE=kimal]` starts a fresh simulation, history kept.
5. Tests and `make check` use a second database, `hif_test`. The Compose database creates it
   on its first start (`packages/db/initdb/20-create-test-db.sql`). On a native server create
   it once: `CREATE DATABASE hif_test;`, then, connected to it, `CREATE EXTENSION postgis;`.
   Then run `make check`.
### Branches and releases

```
feat/* and fix/* (stacks) → ricky | seba | alonso | trini → dev → main → production
```

- Each person works on their own branch ([ADR 0013](docs/adr/0013-personal-branches-feed-dev.md)):
  run `git config hif.person <your-name>` once per clone. Feature branches start from
  `origin/<person>` and their PRs target `<person>`.
- Release your slices with a `<person> → dev` PR; release `dev` with a `dev → main` PR. Both
  are merged with a **merge commit**, by a person, once CI is green.
- After each release to `dev`, merge `dev` back into every personal branch.
- Who is working on what: `make who` (open PRs by person; agents open draft PRs as soon as
  they start, [ADR 0015](docs/adr/0015-work-in-the-open.md)).
- A push to `main` deploys to AWS (`.github/workflows/deploy.yml` runs `scripts/deploy.sh`: Terraform in
  `infra/`, ARM64 images to ECR, ECS Fargate services, a smoke test; ADR-0017). Its only secrets are
  the AWS access keys.

### Swarm stacks

L issues are built by the `swarm` skill and delivered as a stack of PRs, one per worker task
([ADR 0010](docs/adr/0010-swarm-delivers-a-stack.md),
[how stacks behave](.agents/skills/corpus/stack/gh-stack.md)).

**Setup:** nothing to enable on GitHub. On each machine: `gh` 2.90+, the `gh-stack` extension,
Node 22 (also in non-interactive shells, which agents use), and Linear signed in with `/mcp`.

**Each L issue:**
1. Ask your agent to build it with the swarm, and approve the planner's plan.
2. Review the layers once `bash .agents/scripts/pr.sh ready-stack <top PR>` prints `READY` for each.
3. A person merges the top PR (web or `gh stack merge`): one merge lands the whole stack.
   Agents never merge; the hooks block it.

### Guardrails

| Guard | What it does |
|---|---|
| Red-first | On `fix/*` branches, CI runs the new tests on the old code: they must fail there |
| API drift | CI regenerates the frontend's API types and fails on any difference |
| Migrations | One Alembic history (`packages/db/migrations/`), one head; upgrade, downgrade, upgrade on `hif_test`; models match migrations |
| TLA+ | Each spec passes, and a planted-bug variant must fail (`specs/`) |
| Hooks | Block rewrites of `main`, merges into it and `gh stack merge`; format Python; send back unproven "ready" claims |

## Layout

```
apps/platform/api/     the API (api → services → db) and the generated kernel (services/seia_fsm_gen.py)
apps/platform/web/     the React + Vite frontend: landing, map, vecino, evaluador, titular
formal/lean/           the SEIA rules as a Lean 4 table, its proofs and the holiday calendar
specs/                 TLA+ models (seia_procedure, case writer, webhooks), each with a planted bug
packages/db/           shared models, repositories and Alembic migrations
packages/similares/    similar-project matching over committed expediente artifacts
packages/documents/    object store, document import and parse workers
packages/map-data/     the committed map dataset (SEA public export)
packages/web/          shared frontend: design system, data layer, lint (ADR-0021)
services/docparse/     standalone document parser (docling, ADR-0032)
infra/                 Terraform for AWS (ECS Fargate, Cognito, S3)
data/seed/             public SEIA snapshot (ADR-0019); data/seia is the private submodule (ADR-0014)
pitch/                 the pitch deck and its sourced numbers (pitch/sources.md)
archive/citizen/       parked citizen app (ADR-0022)
tests/ scripts/ docs/  tests, checks and generators, ADRs, hand-offs, the demo runbook
.agents/               skills, rules, hooks and the corpus, shared by every coding agent
```

## License

[MIT](LICENSE).
