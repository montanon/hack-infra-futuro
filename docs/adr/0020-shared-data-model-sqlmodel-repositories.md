# 0020. Model the platform's data as SQLModel tables per scope, behind repositories and one sync DatabaseService
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-55

- Accepted 2026-12-06 (HIF-186): implemented in `packages/db/hif_db/models/`, `packages/db/hif_db/repositories/` and `packages/db/hif_db/service.py`.
## Context
Both apps share one PostGIS database and one Alembic history (ADR-0016). Until now it holds only
the starter `items` table. The demo needs the 29,368 e-SEIA projects on a map, searchable by
place and stage (HIF-55), then cases moved by the Lean kernel (ADR-0018), their documents, the
ICSARA observations, and the benchmark's gold labels and checker runs. More sources will land
before the submission (Sunday 13:00), among them a project dataset whose shape is not known yet.

The full model, its research and its sources are in
[`docs/design/data-model.md`](../design/data-model.md). Facts that force the decision:
- `id_expediente` values reach 2,170,179,278, above the int4 maximum.
- Every source layer is GeoJSON in EPSG:4326. Citizen and map queries ask for "within N metres".
  PostGIS measures metres on `geography`, and a GiST index serves the query only when it is
  built on the same expression (postgis.net, `ST_DWithin`).
- The kernel's states, events and actors are generated `StrEnum`s in
  `apps/platform/api/platform_api/services/seia_fsm_gen.py`. `hif_db` may not import an app
  (import-linter contract), and the Lean vocabulary grows with every kernel phase.
- The existing code is sync SQLAlchemy 2 with psycopg 3. FastAPI runs plain `def` endpoints in
  a thread pool, so a sync session does not block the event loop (fastapi.tiangolo.com/async).
  Async SQLAlchemy forbids lazy loads and needs another session discipline (SQLAlchemy asyncio
  docs).
- Gold labels are annotators' judgements, with passes and confidence. Documents are facts.
  Checker findings are program output.

## Decision
We will model the data as **SQLModel table models, one module per scope** in
`packages/db/hif_db/models/`: provenance, territory, parties, project, case, document,
evaluation, proceedings, benchmark and geodata. All of them sit on `SQLModel.metadata` with a
constraint naming convention. Each app keeps its API request and response models in its own
`api/schemas.py`. Data access goes through **one repository per scope** on a shared
`BaseRepository[Model]` (natural-key upsert, counts of inserted, updated and unchanged rows).
A single **sync `DatabaseService`** owns the engine and hands out read sessions and write
transactions.

The rules every table follows:
- **Facts, kernel runs and judgements are separate scopes.** An `expediente` holds what e-SEIA
  records; importers write every e-SEIA row and the platform only its own drafts. A `seia_case` is one run of the kernel (replay, live or
  simulation) and only `CaseWriter` writes it. Gold labels and checker findings live in
  their own tables. No fact table keeps a process status: where a case is lives in
  `seia_case.state` and its `case_event` history, nowhere else. Deadlines are computed from
  events and a holiday table, not stored.
- **Kernel vocabulary** is stored as the generated enum **values** in `text` columns, with no
  CHECK constraint and no Postgres enum.
  - The platform service passes the kernel's own transition row to
    `CaseWriter.apply_transition`. That method locks the case, returns the original event for a repeated
    idempotency key of that case, compares its version and state, then appends a
    `case_event`.
  - The platform refuses to start if the database holds a value the generated enums lack.
- **Keys.** `BIGINT` surrogate primary keys, except where an official code is the key (region
  code, comuna CUT, PAS article). Every imported entity has a full unique **natural key**.
  External ids are `BIGINT` or text.
- **Spatial types.** Points are `geography(Point,4326)` with a plain GiST index, so "within N
  metres" and nearest-first need no cast. Polygons and lines are `geometry(...,4326)`, and are
  subdivided into geography parts for distance queries. There are no expression indexes for
  Alembic to miss.
- **Provenance is a layer**: `data_source` → `import_run` → `source_record` (redacted payload,
  hash) → `source_record_entity` (the rows it produced). A new source is rows and an adapter,
  not a migration. Fields not yet used stay in the payload or in an `attributes` JSONB column.
  A field becomes a column only when a query filters, joins or constrains on it.
- **No personal data of a natural person** in any table or payload. People appear as parties
  with a role, keyed by where they appear. Titular names stay as e-SEIA publishes them
  (team decision, HIF-26), on the expediente only.

The starter `items` table is dropped once a slice no longer needs it as an example. Until then,
`env.py` compares both metadatas.

## Alternatives considered
- **Async SQLAlchemy** (`asyncpg`, `AsyncSession`): better concurrency for fan-out I/O. It
  would rewrite the session, the tests and the existing endpoints two days before submission,
  and lazy loads would fail at runtime. Demo load does not need it.
- **Plain SQLAlchemy declarative models, no SQLModel**: one less library. But HIF-55 asks for
  SQLModel, and SQLModel's Pydantic side gives the apps typed reads for free. We keep
  `sa_column` for spatial and array types, where SQLModel alone is not enough.
- **Postgres enums or CHECK constraints for kernel states**: the database would reject a bad
  value. But every new Lean constructor would then need a migration, and the values would be
  defined twice. A contract test against the generated enums gives the same safety without the
  migration storm.
- **One table per geodata layer, or one column per source field**: typed and fast. But there
  are 60+ layers and an unknown incoming schema, so the migration history would grow with every
  download. Generic `geo_feature` and `source_record` tables, with promotion on use, keep it
  stable.
- **One `project` table with the e-SEIA fields on it** (one row per `id_expediente`): simpler,
  but titular, location and typology belong to each filing (RSEIA arts. 18 and 19), and a replay, a
  simulation and the documents would all hang on one row; a fact would need a case to exist.
- **Store geometries in EPSG:32719 (UTM 19S)**: metric without casts. But mainland Chile spans
  UTM zones 18 and 19, the islands need others, and every source arrives in 4326.

## Consequences
- Easier: a new source, layer, label task or kernel state needs no schema change. Re-running
  an import is a no-op with counts. Every row can be traced to the run and the raw record that
  wrote it.
- Harder: queries on fields still in JSONB are not indexed until a field is promoted. The kernel
  vocabulary is checked by a start-up check and a test, not by the database. Autogenerate does
  not compare CHECK constraints, so a test asserts they exist.
- Watch: two apps writing one table. Only the platform writes `seia_case` and `case_event`.
  Natural keys are full unique constraints: Postgres can target a partial one (`ON CONFLICT (cols) WHERE pred`), but `BaseRepository` does not, and a full key is simpler to reason about.
- Enforced by: `make check-migrations` (one head, round trip, models match), the import-linter
  layer contracts, per-slice tests on real PostGIS (constraints, upsert idempotency, `EXPLAIN`
  using the GiST index for "near a point"), a kernel-vocabulary contract test and the platform's start-up check, an import-linter contract
  keeping `citizen_api` away from the case writer (it may use the reader),
  and `review-diff` on each slice.
