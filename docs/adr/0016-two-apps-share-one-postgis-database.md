# 0016. Run two apps on one shared PostgreSQL 18 + PostGIS database
- Status: Superseded by 0022
- Date: 2026-12-05
- Linear: HIF-6

## Context
The starter had one backend and one frontend on a local single-file database. That file cannot
be shared by several containers, and it does not persist on ECS, where the apps will be hosted.

The hackathon needs two applications, each with its own backend and frontend: an operator
platform (submission to the SEIA, adversarial evaluation, search, classify, notify) and a
citizen platform. Their folders must be separate, so an agent working on one app does not need
the other's context. Both apps need the same data, and the team prefers speed over isolation.

Citizens will say where they live and which geographic features (rivers, for example) are near
them, and be notified when a project affects them: that is spatial data, so PostGIS is needed
from the start. The official `postgis/postgis:18-3.7` image is amd64 only (Docker Hub, 2026-12-06),
which would force emulation on the team's Apple Silicon machines and rule out Graviton on ECS, so
`packages/db/postgis/Dockerfile` builds PostgreSQL 18 + PostGIS 3.7 for both architectures from
PGDG packages (CI keeps the official image as its service container). PostgreSQL 18 images keep their data
under `/var/lib/postgresql`, not `/var/lib/postgresql/data` as before.

## Decision
We will lay the repository out as `apps/platform/{api,web}`, `apps/citizen/{api,web}` and a
shared `packages/db`, on one PostgreSQL 18 + PostGIS database that every backend may read and
write:

- **Shared models and migrations** live in `packages/db`: the uv member `hif-db` (import package
  `hif_db`: settings, models, session, repositories, health check) and the single Alembic
  history in `packages/db/migrations/`. `alembic.ini` stays at the root. There is one schema,
  one history and one head.
- **One uv workspace** with one `uv.lock` at the root. The root project is virtual and holds the
  dev tools and their config; the members are `packages/db`, `apps/platform/api`
  (`platform_api`) and `apps/citizen/api` (`citizen_api`). Each API image installs only its
  member (`uv sync --package`).
- **Connection settings** come from `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and
  `DB_PASSWORD`, set as container env vars (on ECS, from parameters and secrets). Only backends
  touch the database; each frontend calls only its own API.
- **Migrations in Compose**: each API container runs `alembic upgrade head` before it starts;
  `env.py` takes a Postgres advisory lock, so two APIs starting together run it one at a time.
- **gen-api per app**: `make gen-api` writes `apps/<app>/web/openapi.json` from each app and
  regenerates that web's `schema.gen.ts`; `make check-api-drift` diffs all four files.
- **Layers per app**: import-linter keeps `<app>_api.api` → `<app>_api.services` → `hif_db` for
  each app, the two apps independent of each other, and `hif_db` free of app imports.
- **Tests run on real Postgres**, in the test database `hif_test` on the same server (created on
  the Compose volume's first start; in CI by the service container). The test session migrates
  it once and wraps each test in a rolled-back transaction.

This moves the paths of ADR-0003 (layers) and ADR-0004 (generated API types) into each app;
their decisions still hold.

## Alternatives considered
- **Keep the file database**: cannot be shared by containers or persisted on ECS, and has no
  spatial extension we would use in production.
- **One database or schema per app**: cleaner ownership, but the apps need the same data now and
  cross-app queries would need an API; too slow for the time box.
- **One uv project per app, each with its own lock**: versions could drift between apps, and the
  shared package would be installed three ways.
- **A one-shot `migrate` container, or only one API migrating**: a sixth container, or an
  implicit start-up order between the APIs; the advisory lock gives the same safety.
- **npm workspaces for the two webs**: couples their dependency upgrades; two small
  independent projects are easier to hand to separate agents.

## Consequences
- Tests and `make check` need Postgres: `make db` starts it (Docker).
- We maintain a small Dockerfile for the database image instead of pulling the official one.
- A hosted Postgres (ECS later) must have `CREATE EXTENSION postgis` run once.
- Two apps writing the same tables can step on each other: conventions, not the database,
  keep them apart for now.
- Enforced by the lint-imports contracts (`uv run lint-imports`), `make check-migrations`
  (one head, round trip, models match), `make check-api-drift` and `tests/db/test_postgis.py`.
