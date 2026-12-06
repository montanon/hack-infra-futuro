# The shared data kernel and the SEIA seed snapshot
- Sources: packages/db/hif_db/ (models, repositories, importing.py), packages/db/migrations/versions/, data/seed/seia/, docs/data/seia-seed.md, docs/adr/0018-0021 (read on branch ricky, 2026-12-06)
- Last verified: 2026-12-06
- Confidence: official

Facts about this repository's own shared data layer (`packages/db/hif_db`), merged into `dev`
on 2026-12-05/06 (ADR-0018 workflow kernel, ADR-0019 seed snapshot, ADR-0020 data model,
ADR-0021 frontend foundation). Read the code for detail; this file is the map and the traps.

## Traps first

- **A placeholder point is never near anything.** `ExpedienteRepository.near` filters
  `location_quality = 'surveyed'` (repositories/project.py): a placeholder (a whole-degree
  point standing in for an unknown location) or a missing one is never near anything. In the
  seed, 483 rows have whole-degree `LON`/`LAT` and the seed's own rules say to treat them as
  unlocated (docs/data/seia-seed.md). **Not in code yet** (2026-12-06): no adapter loads the
  seed — the runner exists, the loader is a later issue (docs/data/seia-seed.md names HIF-27
  for the models it loads into).
- **`id_expediente` exceeds int4** (values reach 2,170,179,278 — ADR-0020): `seia_id` is
  `BIGINT`. In the seed files, ids are strings (`13` sits next to ten-digit ids).
- **`listing_status` is stored as e-SEIA states it, never inferred** (models/project.py). No
  fact table keeps a process status: where a case *is* lives only in `seia_case.state` and its
  `case_event` history (ADR-0020); deadlines are computed from events and the holiday table.
- **`1900-01-01` means unknown** in `FECHA_CALIFICACION_ISO` (806 rows of the seed): load it as
  NULL (docs/data/seia-seed.md).
- **Nothing is repointed.** An expediente's `project_id` is insert-only; when two projects turn
  out to be one, the absorbed one gets `merged_into_id` and readers follow that one hop
  (models/project.py). A re-run of an import never undoes a merge.
- **Kernel vocabulary is text, not database enums**: case states/events/actors are stored as
  the generated StrEnum values with no CHECK and no Postgres enum, so a new Lean constructor
  needs no migration (models/case.py, ADR-0020). The platform refuses to start on a stored
  value its generated enums lack.

## Scopes and access pattern (ADR-0020)

SQLModel tables, one module per scope in `packages/db/hif_db/models/`, all on
`SQLModel.metadata` with a constraint naming convention (models/_base.py): provenance,
territory, parties, project, case, document (plus the legacy starter `items`). Data access goes
through one repository per scope on `BaseRepository` (natural-key upsert; inserted/updated/
unchanged counts; `insert_only` columns never overwritten) and a single sync `DatabaseService`.
Surrogate keys are `BIGINT`, except where an official code is the key (region code, comuna CUT).
Spatial: points are `geography(Point, 4326)` with a plain GiST index ("within N metres" needs
no cast); polygons are `geometry(..., 4326)`. Every SRID is 4326 (models/_base.py).

## Territory (models/territory.py, repositories/territory.py)

- **Region** keyed by `code` 1-16 (`SmallInteger` primary key, no autoincrement), unique roman
  numeral; MULTIPOLYGON geometry. D.S. 1.115/2018 makes the CUT the only coding State bodies
  may use.
- **Comuna** keyed by `cut`, `CHAR(5)` five zero-padded digits (checked `^[0-9]{5}$`; the INE
  ships it as an integer). `name_key` is lowercase with accents removed and unique nationally —
  the 345 INE names are unique across the country, so adapters match names on it even when a
  source labels a comuna with the region it was in before a split. Comunas the INE layer lacks
  (Antártica, 12202) are seeded without geometry so foreign keys never fail.
- `ComunaRepository.containing(lon, lat)`: the comuna whose outline covers the point, border
  included (`ST_Covers`); a point on a shared border gets the lower code, so the answer is
  stable. `by_name_key(name_key)` matches across the whole country.
- **ComunaAlias**: another name a source gives a comuna (e.g. `paiguano` for Paihuano), keyed
  by the same normalisation as `name_key` (lowercase, no accents, single spaces).
  `ComunaAliasRepository.comuna_for(name_key)` resolves a name the way adapters should: the
  comuna's own `name_key` first, then an alias (migration 0006, HIF-86).
- **Holiday**: a non-working day (national when `region_code` is null), unique on
  `(day, region_code)` with NULLS NOT DISTINCT — input to días hábiles arithmetic.

## Projects and expedientes (models/project.py)

An **expediente** is what e-SEIA records under one `id_expediente` (titular, location,
typology, status as e-SEIA states it); importers write it, never the kernel. A **project** is
the undertaking one or more expedientes evaluate — a thin group, since no source gives project
identity.

- **Project.key** formats: `seia:<seia_id>` for the first expediente, `<kind>:<source_ref>` for
  a proceeding with no expediente (a pertinencia), `draft:<uuid>` for a platform draft; the
  database checks `key ~ '^[a-z_]+:.+$'`. Merge: the survivor is the project of the
  earliest-filed expediente; `merge_basis` ∈ modification_of / refiling_of / filed_as / curated
  is set iff `merged_into_id` is set, and both are insert-only.
- **Expediente**: `seia_id` unique, positive, present iff `origin = 'seia'` (origin ∈
  seia/platform; platform rows are our drafts). `instrument` ∈ DIA/EIA (`CHAR(3)`).
  `listing_status` ∈ the eleven e-SEIA values: En Admisión, En Calificación, Aprobado,
  Rechazado, No Admitido a Tramitación, No calificado, Desistido, Abandonado, Caducado,
  Revocado, Renuncia RCA. `location` is `geography(Point, 4326)`; `location_quality` ∈
  surveyed/placeholder/missing with the check `(location IS NULL) = (quality = 'missing')`.
  `investment_usd` is `Numeric(18,2)`, ≥ 0. `typology_letter` (e.g. `c.`, `i.4`) plus
  `typology_name`. `titular_name` stays as e-SEIA publishes it (team decision, HIF-26).
  Dates: `filed_on`, `qualified_on`, `modified_on`. Curated-but-unpromoted fields live in the
  `attributes` JSONB; provenance in `content_sha256` + `import_run_id`.
- **ExpedienteComuna**: composite key (expediente_id, comuna_cut, basis); basis ∈ listed
  (named by the source) / point (found from the point).
- **ExpedienteLink**: kind ∈ modification_of / refiling_of / filed_as (`filed_as`: a platform
  draft and the e-SEIA expediente it became), unique per (from, to, kind), never self.
- **Typology**: unique (code, regulation) — one row per regulation version because thresholds
  change (DS 17/2025); optional validity window `valid_from`/`valid_to`.

## List queries (repositories/project.py)

- `ExpedienteRepository.by_seia_id`; `in_comuna(cut)` and `in_region(code)` list newest filing
  first (`filed_on` desc, nulls last), paginated with `limit` 1..500 (`MAX_PAGE`).
- `near(lon, lat, radius_m)`: within radius in metres, nearest first, each row with its
  distance in metres — **surveyed points only** (see Traps).
- `ExpedienteFilter` (listing_statuses, instrument, filed range) validates before querying:
  unknown statuses or instruments raise `ValueError`.
- `ProjectRepository` and `ExpedienteRepository` mark the merge and project columns
  insert-only; `ExpedienteComunaRepository` is all-key, so a re-run counts rows as unchanged.

## The import runner (importing.py)

One loop for every source; a new source is only an adapter:

- An **Adapter** (`data_source_slug`, `version`, `records()`) yields **SourceRecord**s: the
  record's id in its source, its payload (already redacted) and the canonical rows it maps to.
- `content_sha256` hashes the row's canonical values plus the adapter version, with every
  reference to another row by that row's **natural key** (an expediente's `seia_id`, a comuna's
  `cut`), never a surrogate id — so the hash is stable across databases and a re-pointed
  reference is a change. Insert-only columns stay out of the hash. Re-running an unchanged
  source is a no-op: every row counts as unchanged.
- Rows upsert table by table in the caller-given order (parents first). The optional **Resolver**
  hook fills foreign keys by natural-key lookup once parents are written; rows it drops count
  as rejected, so a record must carry every parent its rows need (or the adapter loads parents
  first).
- A real run commits batch by batch (default 1,000 records): a failed batch rolls back, the
  batches before it stay, and the run stops with `ImportRunError` carrying the committed
  counts. A **dry run** does everything in one transaction and rolls it back: real counts,
  nothing written, provenance not told.
- Rows repeating a natural key within one batch are merged, the last one winning, counted as
  duplicates.

## Cases and the verified kernel (ADR-0018, models/case.py)

- The whole SEIA process is defined once as a Lean 4 transition table under `formal/lean/`
  (state, event, actor, guard, target, legal source), with proofs; the Python machine is
  **generated** into `apps/platform/api/platform_api/services/seia_fsm_gen.py` by
  `scripts/gen_fsm.py` (`make gen-fsm`), committed, never edited by hand — its header names the
  Lean source hash.
- A `seia_case` is one run of the kernel over an expediente (replay, live evaluation or
  simulation). Its state changes only through `CaseWriter.apply_transition`, which locks the
  case, returns the original event for a repeated idempotency key, and appends one
  `case_event` (kinds: step, rejection, assumption). **Not in code yet** (2026-12-06): the
  writer itself — `seia_fsm_gen.py` exists, `CaseWriter` is so far only specified in ADR-0020
  and the model docstrings.

## The seed snapshot (ADR-0019, data/seed/seia/)

- An **unmodified snapshot** of the SEA's public ArcGIS service
  (`WEBServices/ProyectosSEIA/MapServer`, no token), retrieved 2026-12-02; 13 files, ~75 MB,
  committed in this public repository. `TITULAR` and `USUARIO` are kept as published (team
  decision, HIF-26). Files change only by replacing the whole snapshot in one PR. Unlike the
  2 GB geodata download (private submodule, ADR-0014), this snapshot is in-repo so CI and every
  clone have it.
- `manifest.json` holds bytes, SHA-256 and record count of every file;
  `uv run python -m scripts.seia_seed_manifest --check` and `tests/seed/test_seia_seed.py`
  fail on any edit.
- **`proyectos_seia.csv`** (30,002 rows, one per `ID_EXPEDIENTE`) is the file to load. Columns
  include `LETRA_TIPOLOGIA`/`NOMBRE_TIPOLOGIA` (art. 10 typology letter such as `c.` or `i.4`,
  and its text), `COMUNAS` (dash-joined, no commas — e.g. `Quillota-Salamanca-Putaendo`),
  `INVERSION_US` (USD decimal string; empty in 426 rows), `REGION` (roman numeral or
  `Interregional`, 744 rows), `ESTADO_EVALUACION` (10 of the 11 listing statuses appear;
  `En Admisión` has no rows), `LON`/`LAT` (use these; `X`/`Y` hold the original point,
  `NUEVO_X`/`NUEVO_Y` the corrected one), the `_ISO` date columns (never the raw millisecond
  ones) and `URL_EXPEDIENTE`. Full column table and usage rules: `docs/data/seia-seed.md`.
- Also in the seed: one project's real polygons (`geometrias/`, join `ID_PROY` to
  `ID_EXPEDIENTE`), the 2,076-row ArcGIS layer catalog (only `WEBServices/ProyectosSEIA` is
  open; `Produccion/*` needs a temporary token), and one expediente's document index, timeline,
  file links and artefact inspection (`expedientes/expediente_2147933035_*`, Parque Terra
  Energía Renovable).

## Migrations

One Alembic history in `packages/db/migrations/versions/` (one shared PostGIS database and one
uv workspace, carried over unchanged by ADR-0022): `20261129_0001_create_items` →
`20261206_0002_s1_provenance_territory` →
`20261206_0003_s1_organisations_projects_expedientes` → `20261206_0004_s3_documents_parties` →
`20261206_0005_s4_cases` → `20261206_0006_comuna_alias`. One head, enforced by
`make check-migrations`; every model change ships with a migration.

## Frontend foundation (ADR-0021)

One shared package `packages/web` (`@hif/web`) in npm workspaces with a single lockfile:
`tokens.css` is the only place a colour, size, shadow or duration literal is allowed; `ui/`
holds domain-free components; TanStack Query with `QueryView` renders distinct loading, error,
empty and data states; the ESLint preset, Vite/Vitest config and base tsconfig live in the
package. Inside each app, `src/` has four levels and imports only go down: `main.tsx → app/ →
features/<name>/ → @hif/web/ui`, with `api/` (generated client) and `lib/` on the side.
ADR-0022 parked the citizen app in `archive/citizen/`, leaving `apps/platform/web`; the shared
package stays.
