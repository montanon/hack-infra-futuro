# hack-infra-futuro

[![CI](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml/badge.svg)](https://github.com/montanon/hack-infra-futuro/actions/workflows/ci.yml)

A starter for teams that build with AI agents: a Python backend, a TypeScript frontend, and the
guardrails that let several agents and people commit to one repository without breaking it.
Built for the Hack Infra Futuro 2026 hackathon (Santiago, 5-6 December).

- **New to the team?** Start with [ONBOARDING.md](ONBOARDING.md).
- **An agent?** Read [AGENTS.md](AGENTS.md).

## Quick start
```bash
make setup   # deps, pre-push hook, .claude/ links, local .env (from .env.sample)
make up      # the whole stack in Docker: database, platform API, platform web
make check   # every gate CI runs (needs the database: make db or make up)
make down    # stop the stack; the data stays
```
One app, `apps/platform` (operators), with its own API and web frontend, runs on a PostgreSQL 18 +
PostGIS database ([ADR-0022](docs/adr/0022-run-only-the-platform-app-park-citizen.md)). The citizen
app is parked in `archive/citizen/`.
Requires git, uv, Node 22, Docker with Compose, the GitHub CLI 2.90+, jq and the `gh-stack`
extension (`gh extension install github/gh-stack`); Docker or Java 11+ for `make tla`.
## Run with Docker
Needs Docker and Docker Compose (`docker compose version`).
1. Create `.env` once: `make setup`, or just `cp .env.sample .env`. Compose reads the database
   settings (`DB_NAME`, `DB_USER`, `DB_PASSWORD`) and the host ports from it.
2. Start everything: `make up` (same as `docker compose up -d --build --wait`). It builds three
   images, starts three containers and returns once all of them are healthy. The API applies
   the Alembic migrations when it starts.
3. Open the app:
| Service | URL | Host port variable | Port in the container |
|---|---|---|---|
| platform-web | http://localhost:5173 | `PLATFORM_WEB_PORT` (5173) | 8080 |
| platform-api | http://localhost:8000/docs | `PLATFORM_API_PORT` (8000) | 8000 |
| db | localhost:5432 | `DB_PORT` (5432) | 5432 |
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
## Run without Docker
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
## Branches and releases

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
- A push to `main` deploys (`.github/workflows/deploy.yml`, through the `DEPLOY_HOOK_URL` secret).

## Swarm stacks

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

**Still to do:** a dry run on a small L issue before the hackathon. Record what breaks in
`docs/field-guide/index.md`.

## Guardrails

| Guard | What it does |
|---|---|
| Red-first | On `fix/*` branches, CI runs the new tests on the old code: they must fail there |
| API drift | CI regenerates the frontend's API types and fails on any difference |
| Migrations | One Alembic history (`packages/db/migrations/`), one head; upgrade, downgrade, upgrade on `hif_test`; models match migrations |
| TLA+ | Each spec passes, and a planted-bug variant must fail (`specs/`) |
| Hooks | Block rewrites of `main`, merges into it and `gh stack merge`; format Python; send back unproven "ready" claims |

## Layout

```
apps/platform/api/   operator API (api → services → db)  apps/platform/web/  its React + Vite frontend
packages/db/         shared models + migrations           compose.yaml        db, API and web
packages/web/        shared frontend: design system, data layer, lint (ADR-0021)
archive/citizen/     parked citizen app (ADR-0022)
tests/               backend and tooling tests            scripts/            checks and generators
specs/               TLA+ models                          docs/adr/           decisions
.agents/             skills, rules, hooks, corpus (every agent)
```

The `corpus` skill (`.agents/skills/corpus/`) holds the sourced facts about the hackathon,
sponsors, SEIA and this stack.

## License

[MIT](LICENSE).
