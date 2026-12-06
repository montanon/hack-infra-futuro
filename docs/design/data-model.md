# Data model of the platform (HIF-55)

- Status: proposed, 2026-12-06; decision recorded in ADR-0020
- Linear: HIF-55 (umbrella), one issue per slice (section 9)
- Owner of the schema: `packages/db/hif_db/models/`; repositories and `DatabaseService`: `hif_db`
  base layer (data-repository session)

This is the schema both apps share (ADR-0016: one PostGIS database, one Alembic history). It covers
the whole SEIA process as the corpus describes it, the benchmark, and the geodata, and says how a
new source or entity lands without redesign. Section 2 is the research it rests on; sections 3-8
are the model; section 9 is the build order.

## 1. Requirements

What the apps must answer, from HIF-55, the demo options and the corpus:

| # | Query or write | Who |
|---|---|---|
| Q1 | Projects within N metres of a point, nearest first, with status and type | both apps (map, citizen "what is near me") |
| Q2 | Projects in a comuna or region; filters by instrument, e-SEIA status, sector, typology, filing year | platform search |
| Q3 | One expediente by our id or by e-SEIA `id_expediente`, with its project and its cases' kernel state | both |
| Q4 | Geodata features (rivers, protected areas, indigenous lands...) within N metres of a point or intersecting a project buffer | citizen, checker |
| Q5 | A case with its event history (who fired what, when, under which article); its deadlines are computed from it | platform |
| W1 | Move a case only through the generated kernel; reject a stale write | platform |
| Q6 | An expediente's documents in index order, by type and sender; the file behind each | platform, checker |
| Q7 | An ICSARA's observations by chapter, their round-2 children, which agencies raised them, the Adenda's answer to each | platform, benchmark |
| Q8 | A checker run's findings, scored against a gold set, compared across checker versions | benchmark |
| W2 | Re-run any import and get inserted / updated / unchanged counts, never duplicates | all importers |
| W3 | Land a new source (Alonso's project data, SNIFA, a new layer) without changing existing tables | all |

## 2. Research brief (sources)

**The data we have** (read 2026-12-06):

- `data/seia/geodata/layers/sea/seia_proyectos.geojson`: 29,368 Point features (the HIF-55 text
  says 28,605; the file as of data-repo `7b6288d` has 29,368), fields `id_expediente`, `nombre`,
  `estilo`, EPSG:4326, from the e-SEIA KMZ export. `estilo` encodes instrument and status
  (`diaApDot` 17,808, `diaReDot` 10,013, `eiaApDot` 911, `eiaReDot` 579, `diaCaDot` 18, `eiaCaDot`
  16, empty 23); only "Ap" is certain, the rest is *inferred* (corpus
  `geodata/environment-seia.md`). **`id_expediente` reaches 2,170,179,278, above the int4 maximum
  (2,147,483,647): every e-SEIA id is `BIGINT`.** One point lies outside Chile's bounding box.
- `ine-comunas-2024.geojson`: 345 comunas (285 Polygon, 60 MultiPolygon; Antártica 12202 is absent, the official list has 346), `CUT` as an **integer** (`1101`; pad to
  `01101`), `COD_REGION`, `COD_PROVINCIA`, names in upper case, about 200 census variables
  (`geodata/layers-index.md`). No region polygons: regions are the union of their comunas.
- Over 60 more layers (MMA, SMA, CMN, MINVU, Energía, SERNAGEOMIN, INE permits; 4 to 168,507
  features each), all GeoJSON in EPSG:4326, mixed geometry types, some with personal-data fields
  that must be dropped (SMA `Patrimonio_cultural` address, ECMPO `SOLICITANT`, SNIFA facility
  names of natural persons; `data/seia/README.md`).
- Expedientes: manifests are the e-SEIA document index, one row per document: number, official
  number, folio `<year>-<region>-<n>-<row>`, type, sender, recipient, timestamp to the second,
  link ids (`documento:<id>`, `enviados:<id>`). `index.csv` maps rows to files with `sha256`,
  `bytes`, `part` (`evaluacion`, `recursos`, `judicial`) and `tier` (1 ground truth, 2 notices).
  Senders include natural persons (PAC requesters): **personal data, never stored by name**.
- Gold (public, corpus `seia/gold/`): `st5-icsara1.csv` (125 round-1 observations,
  `R1-C<chapter>-<NNN>`, label `pre_filing_detectable` 26 / `expert_judgement` 99, `detect_kind`,
  `evidence_ref` locators), `st5-icsara2.csv` (46 round-2 items, `parent_obs_id`, thread
  `linked`/`pac`/`new`), `st5-adenda-answers.csv` (status complete/partial/deflected/missing),
  `st5-attribution*.csv` (observation → agency codes such as `dga`, `pudahuel`, `sea`, with
  letter row and item). Private: the observation texts (`data/seia/gold/`). Every gold row
  carries annotator, passes (agreed/adjudicated) and confidence: **labels are judgements, kept
  apart from the documents' facts**.
- Scorer (`scripts/benchmark/`): findings `{id, refs[1..5], summary, kind}`; refs are locators
  `<doc>#<anchor>` (`dia-cap1#1.5.1`, `dia-form#Vida Útil`); one finding credits at most one
  observation; result = caught, gold total, noise.

**The process** (corpus `seia/process-map.md`, `expediente-anatomy.md`, `actors.md`,
`benchmark-cases.md`, all sourced to Ley 19.300, DS 40/2012, Ley 20.600, Ley 19.880, LOSMA):
phases 0-5 (pertinencia, filing and admission, evaluation with ICSARA/Adenda rounds, PAC and PCPI
in parallel, qualification and RCA, appeals and courts, RCA life and SMA enforcement). Facts that
shape the schema:

- One **project** can have several **expedientes** (a modification re-enters, Ley art. 10 last
  inciso; a withdrawn DIA can be re-filed). The e-SEIA map lists expedientes, not projects.
- Deadlines are mostly **días hábiles** (Ley art. 88, RSEIA art. 23) with exceptions in días
  corridos (court injunctions); the clock **stops** for the Adenda and new PAC/PCPI rounds. So a
  deadline needs its day kind, its legal source and a holiday calendar.
- ICSARA rounds: ordinary, complementario, and for an EIA one more; the art. 25 septies special
  regime caps rounds. Round-2 observations link back to round 1 (reiterate, complement,
  reformulate). Observations rarely name the agency; attribution is a separate, many-to-many
  judgement.
- Who is an OAECA depends on the project (RSEIA art. 24): agencies are an open set, keyed by a
  stable slug (`actors.md` ids, gold body codes).
- e-SEIA statuses (search form): En Admisión, En Calificación, Aprobado, Rechazado, No Admitido a
  Tramitación, No calificado, Desistido, Abandonado, Caducado, Revocado, Renuncia RCA
  (`systems-and-data.md`, official). This is the **listing status**, not the kernel state.
- Typologies (RSEIA art. 3 letters) change with the regulation (DS 17/2025 changed ñ.3 and b.1):
  a typology code is valid for a regulation version.
- After the RCA, several proceedings can overlap (reposición, reclamación, invalidación, Tribunal,
  casación, SMA sanction, revisión, caducidad).

**The kernel** (ADR-0018; `formal/lean/Seia/Vocab.lean`, generated
`apps/platform/api/platform_api/services/seia_fsm_gen.py`): `Actor`, `State` and `Event` enums (their sizes grow with each kernel phase; PR #42 and #57), and `transition(state, event, actor, facts)` that
returns the target or a `Rejection` with its legal reason. Rows carry `legal_source`, `guards`,
`inferred`. The generated file names the Lean source hash in its header.

**Prior art and platform facts** (fetched 2026-12-05/06):

- No published e-SEIA data model exists; the SEA's datos.gob.cl organisation has four 2015 xlsx
  aggregates (https://datos.gob.cl/api/3/action/package_search?fq=organization:servicio_evaluacion_ambiental).
  SNIFA open data is eight downloads, no API; `UF_Instrumentos.csv` links facilities to SEIA
  ids (`IdSea`) (https://snifa.sma.gob.cl/DatosAbiertos; corpus `geodata/environment-seia.md`):
  a future source for `source_record` and `proceeding`.
- Territorial codes: D.S. 1.115/2018 makes the CUT the only coding State bodies may use
  (https://www.sinim.gov.cl/download/DTO-1115-SEPT_2018.pdf); region (1-16) → province (+1 digit)
  → comuna (+2 digits); Ñuble's 21 comunas moved from 084xx to 161xx-163xx in 2018
  (https://www.subdere.gov.cl/node/76974).
- SRID: the SEA asks proponents for WGS84 UTM, zones 18 and 19 on the mainland
  (Manual de Geoinformación, 2025-09-16, p. 52) — an export format for the checker, not a storage
  choice. `ST_DWithin` takes metres on `geography`, SRID units on `geometry`
  (https://postgis.net/docs/ST_DWithin.html); geography costs more CPU
  (https://postgis.net/docs/using_postgis_dbmanagement.html); points are stored as `geography` with a
  plain GiST index, so no query has to match a cast.
- Upserts: `ON CONFLICT DO UPDATE` needs a unique constraint as arbiter, is atomic under
  concurrency, and fails if one statement touches the same row twice
  (https://www.postgresql.org/docs/18/sql-insert.html). `jsonb` drops key order and duplicate
  keys (https://www.postgresql.org/docs/18/datatype-json.html), so hashes are computed before
  storage.
- Provenance and history: PROV-O's entity / activity / agent (https://www.w3.org/TR/prov-o/)
  maps to source record / import run / data source; event sourcing keeps the current state as a
  rebuildable projection of events (https://martinfowler.com/eaaDev/EventSourcing.html); valid
  time vs record time (https://martinfowler.com/articles/bitemporal-history.html) is
  `occurred_at` vs `recorded_at` on `case_event`.
- Libraries (locked by the base-layer PR): SQLModel 0.0.50 (`sa_column=Column(Geometry(...))`
  works; it cannot be combined with `nullable`, `index`, `foreign_key` on the Field: put them on
  the Column), GeoAlchemy2 0.21.0, SQLAlchemy 2.1. GeoAlchemy2's Alembic helpers
  (`render_item`, `writer`, `include_object`) render spatial types and stop autogenerate from
  emitting duplicate spatial indexes (https://geoalchemy-2.readthedocs.io/en/latest/alembic.html).
- FastAPI runs `def` endpoints in a thread pool and recommends `def` for libraries without
  `await` (https://fastapi.tiangolo.com/async/); async SQLAlchemy forbids lazy loads
  (https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html).

## 3. Decisions in one screen

1. **Sync SQLAlchemy 2 + SQLModel** behind one `DatabaseService` (ADR-0020). Async buys
   nothing at demo load, and it would split the codebase in two days before submission.
2. **Facts, kernel runs, judgements and program output live in separate scopes.**
   - An **expediente** is what e-SEIA records: an id, a titular, a location, documents, and the
     ICSARAs and resolutions inside them. Importers write every `origin = 'seia'` row; the
     platform writes only its own drafts (`origin = 'platform'`, no `seia_id`, project key
     `draft:<uuid>`). A draft never becomes the imported row: when e-SEIA assigns the id, the
     importer creates the `seia` expediente as for any other, and the platform links the two
     (`expediente_link` kind `filed_as`) and folds the draft's project into the imported one.
   - A **case** (`seia_case`) is one run of our kernel: a replay of an expediente, a live
     evaluation, or a simulation. Only `CaseWriter` writes it, from the kernel's answer.
   - A **gold label** is an annotator's judgement about facts. A **finding** is a checker's
     output. Neither overwrites a fact, and a fact never stores a judgement.
3. **The kernel is the only process state.** No fact table has a status column that tracks
   where a case is. What an RCA or a court ruling *said* is a fact about a document; where a
   case *is* is `seia_case.state`, nothing else. Legal deadlines are computed from events and the
   holiday calendar (ADR-0018 puts the días hábiles arithmetic in the kernel); they are not
   stored.
4. **Kernel vocabulary is stored as the generated enum values**, as `text` with no CHECK and no
   Postgres enum, so a new Lean constructor needs no migration. Three checks guard it: the only
   writer, the platform API refusing to start on unknown stored values, and a contract test.
5. **Keys.**
   - `BIGINT` surrogate keys everywhere, except official codes that are themselves the key
     (`region.code`, `comuna.cut`, `pas.article`).
   - Every imported row also has a **full** unique natural key, which upserts target.
   - External ids are `BIGINT` or text, never `INTEGER`.
6. **Geography for distance.**
   - Points are stored as `geography(Point,4326)`, so `ST_DWithin` and KNN `<->` use a plain
     GiST index.
   - Polygons and lines are stored as `geometry(...,4326)`; distance queries run on their parts,
     subdivided into a `geography` table (`geo_feature_part`, 5.10).
   - No expression index has to match a query's cast.
7. **Provenance is a layer**: `data_source` → `import_run` → `source_record` (redacted payload,
   hash, links to the rows it produced). Canonical rows carry only `import_run_id` (their last
   writer) and a `content_sha256`.
8. **Extensibility valves**:
   - a new source is a `data_source` row plus an adapter;
   - unmapped fields stay in `source_record.payload`, curated ones go to the entity's `attributes`;
   - a new layer is rows, not a table;
   - a new label task is a `gold_set`.

   A field becomes a column only when a query filters, joins, sorts or constrains on it.
9. **No personal data of natural persons**, anywhere, payloads included.
   - Natural persons appear only as parties with a role and a key derived from where they
     appear (expediente, document, role), never from their name.
   - Titular names stay as e-SEIA publishes them (the HIF-26 team decision). They live only in
     `expediente.titular_name`, and no organisation row names a natural person.

## 4. Conventions (every table)

- **Modules.** One module per scope under `hif_db/models/`. Every table is on `SQLModel.metadata`,
  whose naming convention is set in `_base.py` before any table is defined:
  `pk_%(table_name)s`, `uq_%(table_name)s_%(column_0_N_name)s`,
  `fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s`, `ix_...`, `ck_%(table_name)s_%(constraint_name)s`.
- **Table models vs API models.** Table models (`table=True`) carry no API concerns. Each app
  builds its own request and response models from them, in `api/schemas.py`.
- **Columns per model.** Shared columns are declared per model through factories (`sa_type` and
  `sa_column_kwargs`), never by sharing a `Column` object. `sqlalchemy.text` is banned in
  `hif_db`, so server defaults use `func.now()` and string literals.
- **Common columns.**
  - `id BIGINT` primary key (`BIGSERIAL`).
  - `created_at` and `updated_at`, `timestamptz` set by the database.
  - `import_run_id` on imported rows.
  - `content_sha256` on imported rows: the hash of the row's canonical values plus the adapter's
    version, computed in the adapter over sorted-key JSON. Fixing an adapter therefore re-maps
    every row.
- **Times.** e-SEIA timestamps are local Chile time; importers convert them from
  `America/Santiago` to `timestamptz`. Legal dates are `date`. A source's sentinel dates
  (`1900-01-01`) load as NULL.
- **Vocabularies.**
  - Closed and ours, or the law's (instrument, part, kind): `text` plus a named CHECK. A test
    asserts each CHECK exists in `pg_constraint`, because autogenerate does not compare CHECKs.
  - Kernel vocabularies: `text` only.
  - Open sets (agencies, document types, PAS, typologies, layers): lookup tables keyed by a slug
    or an official code.
- **JSONB.** `attributes JSONB NOT NULL DEFAULT '{}'`, declared `MutableDict`, on the entities
  that need it: expediente, organization, document, geo_feature. Keys are namespaced by source
  (`attributes->'snapshot'->>'id_tipologia'`). Never personal data.
- **Deletes and foreign keys.** Importers never delete: a vanished record gets
  `source_record.gone_at`. Foreign keys are `ON DELETE RESTRICT`, except `CASCADE` from a parent
  to rows that are only its parts (a document's files, a feature's subdivided parts). History is
  never cascaded away.
- **Unique constraints.** Plain `UNIQUE` lets NULLs repeat, which is what an optional external id
  needs. `NULLS NOT DISTINCT` is used only where one NULL is the meaning ("national").

## 5. The model, by scope

`NK` = natural key (full unique constraint). Indexes listed are beyond PK, FK and NK. Every FK
column is indexed.

### 5.1 provenance (`provenance.py`)

| Table | Columns | Keys |
|---|---|---|
| `data_source` | `slug`, `title`, `publisher`, `url`, `licence`, `personal_data_note`, `kind` (`file`, `api`, `scrape`, `manual`, `gold`) | NK `slug` (`sea-arcgis-snapshot-2026-12-02`, `e-seia-kmz`, `ine-censo-2024`, `e-seia-manifest`, `gold-st5`) |
| `import_run` | `data_source_id`, `adapter_version`, `started_at`, `finished_at`, `status` (`running`, `ok`, `failed`), `params JSONB`, `input_sha256`, `inserted`, `updated`, `unchanged`, `rejected`, `error` | index `(data_source_id, started_at)` |
| `source_record` | `data_source_id`, `source_ref` (the record's id in that source, text), `payload JSONB` (after redaction), `redacted_fields TEXT[]`, `payload_sha256`, `first_run_id`, `last_run_id`, `gone_at` | NK `(data_source_id, source_ref)` |
| `source_record_entity` | `source_record_id`, `entity_type` (table name), `entity_key` (text: the row's id or official code) | NK `(source_record_id, entity_type, entity_key)`; index `(entity_type, entity_key)` |

**One input record** can produce several rows: a snapshot row yields an expediente, links to
comunas, and an organisation. **One row** can come from several sources: an expediente is
listed in the snapshot and in the KMZ. `source_record_entity` links them both ways, with a text
key, so it can point at `comuna.cut` as well as at a `BIGINT` id.

**Payloads are redacted at the adapter.** Fields that can name a natural person (manifest sender
and recipient when they are not organisations, e-SEIA `USUARIO` fields (SEA staff usernames), SNIFA
facility names, layer address fields) are dropped before storage, and their names are listed in `redacted_fields`.

### 5.2 territory (`territory.py`)

| Table | Columns | Keys |
|---|---|---|
| `region` | `code SMALLINT` (1-16, no autoincrement), `name`, `roman` (`I`...`XVI`, `RM`), `geom geometry(MultiPolygon,4326)` (union of its comunas, nullable) | PK `code`; NK `roman`; CHECK `code BETWEEN 1 AND 16`; GiST `geom` |
| `comuna` | `cut CHAR(5)` (`'01101'`), `region_code`, `provincia_code SMALLINT`, `name`, `name_key` (lower case, no accents: for adapters' name matching), `geom geometry(MultiPolygon,4326)` (nullable: Antártica, absent from the INE layer, is seeded without geometry), `census JSONB` | PK `cut`; CHECK `cut ~ '^[0-9]{5}$'`; NK `name_key` (unique nationally, as adapters match it); GiST `geom` |
| `holiday` | `day DATE`, `name`, `scope` (`national`, `regional`), `region_code` (null when national), `legal_source` | NK `(day, region_code)` NULLS NOT DISTINCT; CHECK scope matches `region_code IS NULL` |

- **Codes.** The official codes are the keys: D.S. 1.115/2018 makes the CUT the only coding
  State bodies may use. When codes change, we reload with the current ones; old codes stay as
  `source_record` refs.
- **Geometry types.** INE ships 285 Polygons and 60 MultiPolygons, so the adapter applies
  `ST_Multi`.
- **Missing comuna.** The INE layer has 345 comunas; the 346th (Antártica, 12202) is seeded
  without geometry, so foreign keys from other sources never fail on it.

### 5.3 organizations and parties (`parties.py`)

| Table | Columns | Keys |
|---|---|---|
| `organization` | `slug`, `name`, `kind` (`sea_office`, `sea_commission`, `agency`, `municipality`, `regional_government`, `court`, `ministry`, `company`, `civil_society`, `other`), `rut` (legal persons only), `region_code`, `parent_id`, `attributes` | NK `slug`; UNIQUE `rut`; CHECK `rut ~ '^[0-9]{7,8}-[0-9K]$'` |
| `organization_alias` | `organization_id`, `scheme` (`gold-st5`, `actors-md`, `e-seia-name`), `alias` | NK `(scheme, alias)` |

- **No kernel actor on an organisation.** An agency's actor (OAECA, SEA, court) depends on the
  role it plays in a step. So the kernel actor is recorded on the event (5.5), not here.
- **Aliases.** One organisation row has all its spellings as aliases: a gold body code
  (`seremi_ma`), an actors-register id, and an e-SEIA sender string.
- **Distinct bodies.** The SEA regional office and the Comisión de Evaluación are separate rows
  (the ficha's "Autor" trap).

### 5.4 project and expediente (`project.py`)

The sources list **expedientes** (one e-SEIA `id_expediente` each). A **project** is the
real-world undertaking that one or more expedientes evaluate (a modification re-enters; a
withdrawn DIA can be re-filed). The project is a thin group. Everything e-SEIA states belongs to
the expediente: RSEIA arts. 18 (EIA) and 19 (DIA) make titular, location, investment and typology
part of each filing (corpus `seia/procedure.md`).

| Table | Columns | Keys and indexes |
|---|---|---|
| `project` | `key` (the record that founded it: `seia:<seia_id>`; `<kind>:<source_ref>` for a proceeding with no expediente, such as `pertinencia:<ref>`; `draft:<uuid>` for a platform draft), `name`, `merged_into_id` (the survivor, when folded), `merge_basis` (`modification_of`, `refiling_of`, `filed_as`, `curated`) | NK `key`; CHECK `key ~ '^[a-z_]+:.+$'`; CHECK `merge_basis` set iff `merged_into_id` set; CHECK not into itself |
| `expediente` | `project_id`, `seia_id BIGINT` (null for an expediente the platform drafts before filing), `origin` (`seia`, `platform`), `name`, `instrument` (`DIA`, `EIA`), `listing_status` (e-SEIA status text, exact, only from a source that states it), `titular_name` (as published), `titular_id` (organisation, when identified), `location geography(Point,4326)`, `location_quality` (`surveyed`, `placeholder`, `missing`), `typology_letter`, `typology_name` (as published), `region_label`, `comunas_text` (as published), `evaluating_office_id` (organisation: regional SEA office or Dirección Ejecutiva), `filed_on`, `qualified_on`, `modified_on`, `investment_usd NUMERIC(18,2)`, `url`, `attributes`, `content_sha256`, `import_run_id` | UNIQUE `seia_id`; CHECK `(origin = 'seia') = (seia_id IS NOT NULL)`; CHECK `seia_id > 0`; CHECK location null iff quality `missing`; GiST `location`; btree `listing_status`, `instrument`, `filed_on` |
| `expediente_comuna` | `expediente_id`, `comuna_cut`, `basis` (`listed`, `point`) | PK `(expediente_id, comuna_cut, basis)`; index `comuna_cut` |
| `expediente_link` | `from_expediente_id`, `to_expediente_id`, `kind` (`modification_of`, `refiling_of`, `filed_as`: from the platform draft to the e-SEIA expediente it became) | NK `(from, to, kind)`; CHECK from ≠ to |
| `typology` | `code` (`ñ.3`, `b.1`), `regulation` (`DS40-2012`, `DS17-2025`), `title`, `threshold_text`, `valid_from`, `valid_to` | NK `(code, regulation)` |

Rules the snapshot forces (30,002 rows, PR #45):

- **Upserts key on `seia_id`.** The adapter finds or creates the expediente by `seia_id`. A new
  expediente gets a new project keyed `seia:<seia_id>`. `project_id` is never changed after
  insert (`ExpedienteRepository.insert_only`).
- **Projects are folded, never repointed.** When a modification, a re-filing or a filed draft
  shows that two projects are one, the absorbed project gets `merged_into_id` and
  `merge_basis` (`modification_of`, `refiling_of`, `filed_as`, `curated`); an
  `expediente_link` records the evidence. The survivor is the project of the earliest-filed
  expediente, so a rebuild in any order picks the same one. It is one hop: folding into an
  absorbed project moves its own absorbed projects too.
  - **One writer, one hop.** Only `ProjectWriter.fold(absorbed, survivor)` sets
    `merged_into_id`. It locks both rows in id order, resolves `survivor` to its own survivor
    first (folding into an absorbed project means folding into what absorbed it), sets the
    absorbed row, and re-points any project that had been folded into `absorbed`, all in one
    transaction. A test asserts no `merged_into_id` points at a row whose own `merged_into_id`
    is set.
  - **Survivor rule.** The project of the earliest `filed_on` (NULLS LAST), then the lowest
    `key`, so a rebuild in any order picks the same survivor, including for KMZ-only ids and
    drafts with no filing date. Readers resolve
  `coalesce(merged_into_id, id)`; adapters keep finding projects by `key`. Project-level rows
  (a pertinencia's `proceeding`, its documents) stay where they are and are read through the hop.
- **Owners, not copies.** A row that belongs to an expediente points at it alone; it carries a
  `project_id` only when it has no expediente (CHECK exactly one of the two). No copy of a
  project id sits in any key.
- **One writer per column set.** Alonso's snapshot is authoritative for every expediente
  column. The KMZ export (29,368 points; 23 ids it alone has) only inserts ids that are missing,
  with `instrument`, `listing_status` and `filed_on` left NULL; it never updates a snapshot row,
  and its own fields stay in its `source_record`. A later source that adds columns gets its own
  column set, named in its adapter.
- **Several comunas and regions.**
  - `COMUNAS` lists several in 2,114 rows, and `REGION` is `Interregional` in 744 (Kimal-Lo
    Aguirre: 5 regions, 37 comunas).
  - Comuna names resolve to CUT through `name_key`, nationally: the 345 INE names have no
    duplicates, and 27 rows carry a pre-split region label (XIV/X, I/XV, VIII/XVI). Spelling
    variants (`paiguano`, `treguaco`) resolve through a `comuna_alias (alias, comuna_cut)` table,
    created by the snapshot importer's own issue and migration (listed in §9); non-comunas (`malleco`) stay unresolved.
  - An unresolved name stays in `comunas_text` and counts as `rejected` in the run. No code is
    ever guessed.
  - Regions derive from comunas.
- **Statuses.** The snapshot carries ten e-SEIA statuses (`Aprobado` 18,774 ... `Renuncia RCA`
  24), held in a CHECK of the e-SEIA list of eleven.
  - The KMZ export's `estilo` codes are **never** translated into status words. Cerrillos (approved,
    RCA renounced) and EDCSCL11 (withdrawn) are both `diaReDot`. `estilo` stays in the KMZ's
    `source_record`.
  - The listing status is what e-SEIA says; the kernel state of a case is ours. The two never
    share a column.
- **Placeholder points.** 483 rows sit on whole-degree coordinates. They are stored with
  `location_quality = 'placeholder'` and excluded from distance queries. 2,361 points share
  coordinates with another, so distance ties break by `id`.
- **Titular.** It is kept as published. An `organization` is linked only when the titular is
  identified as a legal person.
- **Typology.** The letter is kept as filed, under the rules in force at filing. Relabelling
  under the current RSEIA is a gold or prediction task (5.9), not a fact. `typology` is loaded
  from the RSEIA art. 3 text (its own `data_source`); a FK from `expediente` waits for a
  letter-to-code map, which is itself a curated source.

### 5.5 case and kernel state (`case.py`)

| Table | Columns | Keys and indexes |
|---|---|---|
| `seia_case` | `expediente_id` (null only for a simulation with no expediente), `project_id` (set only when `expediente_id` is null), `mode` (`replay`, `live`, `simulation`), `current BOOL` (the case Q3 shows for its expediente), `state` (kernel `State` value), `facts TEXT[]` (the case's standing guard facts, such as `is_eia`), `version INT`, `kernel_sha256` (generated `KERNEL_SHA256` of the last step), `opened_at`, `state_since` | CHECK exactly one of `expediente_id`, `project_id`; UNIQUE `(expediente_id)` WHERE `current`; index `(state)`, `(project_id)`, `(expediente_id)` |
| `case_event` | `case_id`, `seq INT`, `kind` (`step`, `rejection`, `assumption`), `event`, `actor` (kernel values; NULL for an assumption), `from_state`, `to_state` (NULL for a rejection), `guards TEXT[]` and `inferred BOOL` (from the kernel's `Transition` row), `legal_source`, `rejection_reason`, `kernel_sha256`, `party_id`, `document_id` (the fact that evidences it, if any), `occurred_at` (the act's legal time; NULL for a pre-filing step with no document), `recorded_at`, `idempotency_key` | NK `(case_id, seq)`; UNIQUE `(case_id, idempotency_key)`; CHECK `(to_state IS NULL) = (kind = 'rejection')`; CHECK `(event IS NULL) = (kind = 'assumption')`; CHECK `(actor IS NULL) = (kind = 'assumption')`; index `(case_id, seq)` |

The write path for a case:

- **Only writer.** `CaseWriter` is the only code that writes `seia_case` or `case_event`.
- **Opening.** `open_case(expediente | project, mode, facts, kernel_sha256)` inserts a case in
  `idea`, the kernel's only state with no incoming row. A replay that starts later in the
  process (an expediente already in evaluation when the data begins) opens in `idea` and replays
  the filing events first: the pre-filing steps (`assess_listed`, by the titular) carry no
  document and no `occurred_at`. When the filing events are missing, the writer records an
  `assumption` row (no event or actor, `to_state` the entry state, the reason in
  `legal_source`) and the platform shows it. An assumption has no event or actor, so it is
  never mistaken for a kernel event; its states are still kernel states. The start-up check
  reads every non-null `state`, `from_state`, `to_state`, `event` and `actor`, whatever the
  row's kind.
- **One step.** `apply_transition(case_id, expected_version, source, event, actor, result, idempotency_key, occurred_at, document_id, party_id)`, where `result` is the kernel's `Transition` or `Rejection` (the row's `from_state`, `event` and `actor` come from the arguments, which a `Rejection` does not carry), runs in
  one `transaction()`:
  1. `SELECT ... FOR UPDATE` the case.
  2. If `(case_id, idempotency_key)` already exists, return that event: a retried request gets
     its original result, not a 409, and looking it up after the lock closes the race between
     two retries. Keys are per case, so a replay re-run as a new case writes its own events.
  3. If `version ≠ expected_version` or `state ≠ step.source`, raise `StaleCaseError` (409).
  4. Every recorded row bumps `version` and takes the new version as its `seq`. A step sets
     `state = step.target` and the facts it establishes. A rejection leaves `state` alone and
     stores `rejection_reason` and the rejection's `legal_source`.

  Live requests the kernel rejects are answered (409 with the legal reason) and not stored;
  replay rejections are stored, because they are where a replay stops.

  `step` is the kernel's own row: `fsm.step(...)` returns a `Transition` (`source`, `event`,
  `actor`, `target`, `legal_source`, `guards`, `inferred`) or a `Rejection` (`reason`,
  `legal_source`), and `fsm.KERNEL_SHA256` names the kernel (HIF-74, PR #57). `hif_db`
  declares a structural `Protocol` with those fields and never imports the kernel.
  - **Guard facts.** Each of the kernel's guard facts is classified once, in a table that S4
    ships and the kernel owners review: *standing* (true of the case from its inputs, such as
    `no_art_11_effect`, `indigenous_land_nearby`, `pas_mixed`; given to `open_case(facts)` or
    added by the step that establishes them), *per party* (`actor_has_standing`,
    `actor_filed_reclamacion`; computed from that party's events) and *derived*
    (`icsara_rounds_left`, `participation_closed`, `pac_open`, `pac_unopened`, `pcpi_open`, `invalidacion_pending`, `reposicion_pending`, `adenda_deadline_lapsed`; computed at each
    step from `case_event` and the deadlines, never stored). The case's kind (`is_dia`, `is_eia`)
    comes from its filing step, or from the facts stored when it opened past filing; the regime
    (`law_before_21850`, `law_from_21850`) from the step's legal date (ADR-0033). A caller never
    sets either (HIF-162).
  - **Current case.** `CaseWriter` sets `current` when a replay completes or a live case opens,
    unsetting the previous one in the same transaction; a live case wins over a replay of the
    same expediente.
  - **A filed draft.** The live case stays on the draft expediente; `filed_as` does not move
    it. `CaseReader` answers Q3 for an imported expediente with its own current case, else the
    current case of the draft linked to it by `filed_as`. A replay of the imported expediente
    is not marked current while such a live case exists. Post-filing `case_event.document_id`
    may point at the imported expediente's documents; the reader shows both expedientes' indexes
    under the one project.
- **Enforcement.**
  - The case repository is split into `CaseReader` (Q3, both apps) and `CaseWriter`. An
    import-linter contract forbids `citizen_api` from importing `hif_db.repositories.case_writer`.
    It changes `pyproject.toml`, so it ships with S4 after the coordinator approves.
  - The platform API, at start-up, compares the distinct `state`, `event` and `actor` values
    stored against the generated enums, and refuses to start on an unknown value. This works on
    real data; the CI contract test only proves the check runs.
  - *Open question for the kernel owners:* the generator could also emit a vocabulary module
    into `hif_db`. Then the types would be checked statically too.
- **Replay.**
  - A replay is a new case, with its events in historical order and their real `occurred_at`.
    `seq` is replay order, which is historical order; history is shown by `seq`. Pre-filing
    steps have no `occurred_at`, so ordering by it would put them after the RCA.
  - A document found later does not insert into the middle of a replay: the replay is run
    again as a new case.
  - The kernel applies today's law (`kernel_sha256` names the version). A route that was legal
    then and is closed now (Cerrillos' invalidación to the Tribunal, art. 17 N° 8) is the
    kernel's question, not the schema's. The replay stops there, and the `Rejection` is
    recorded by the platform.
- **Deadlines** are computed, not stored. They come from the case's events, the holiday table
  and the durations in the kernel. The unit set the computation needs is `dias_habiles`,
  `dias_corridos`, `dias_cpc`, `meses` and `anos`, and some deadlines start per party (art. 20
  b: publication for third parties). Clock suspensions, extensions and ampliaciones are
  documents (5.6), and kernel events once the Lean table has them.

### 5.6 documents (`document.py`)

| Table | Columns | Keys and indexes |
|---|---|---|
| `document_type` | `slug`, `name` (e-SEIA label, exact), `category` (`filing`, `request`, `publicity`, `pronouncement`, `icsara`, `adenda`, `clock`, `pac`, `field_visit`, `committee`, `decision`, `rca`, `recurso`, `judicial`, `notice`, `other`) | NK `slug`; UNIQUE `name` |
| `document` | `expediente_id`, `project_id` (exactly one: the project only for a proceeding with no expediente, such as a pertinencia or an SMA elusion case), `source_ref` (stable, built by the adapter: `evaluacion/40`, `recursos/2146311207/7`, `judicial/2024-02-26_Sentencia_R-271-2020`), `index_seia_id BIGINT` (the e-SEIA index the row is listed in: the main expediente or a recurso's own id), `part` (`evaluacion`, `recursos`, `pac`, `judicial`), `row_no`, `folio` (`2024-13-105-40`), `official_number`, `document_type_id`, `sender_party_id`, `generated_at`, `seia_document_id BIGINT`, `parent_document_id`, `tier`, `attributes`, `content_sha256`, `import_run_id` | NK `(expediente_id, project_id, source_ref)` NULLS NOT DISTINCT; CHECK exactly one owner; index `folio` (not unique: a resolution and its notification share one in the seed expediente; empty loads as NULL); index `(expediente_id, part, index_seia_id, row_no)`, `(document_type_id)`, `(generated_at)` |
| `party` | `expediente_id`, `project_id` (exactly one, as for documents), `kind` (`organization`, `natural_person`, `group`), `organization_id`, `role` (actors-register id: `titular`, `observante-pac`, `interesado`, ...), `appearance_ref` (for a natural person or group: the document's source ref plus an ordinal, `evaluacion/38#3`), `member_count` (for a group, such as a PAC request by ten or more natural persons), `label` (non-identifying: "PAC requester 3, row 38") | NK `uq_party_natural_key` `(expediente_id, project_id, role, organization_id, appearance_ref)` NULLS NOT DISTINCT; CHECK exactly one owner; CHECK `organization_id` set iff kind `organization`; `appearance_ref` set iff kind is not `organization`; `member_count` only for `group` |
| `document_recipient` | `document_id`, `party_id` | PK `(document_id, party_id)` |
| `document_file` | `document_id`, `storage` (`data-seia`, `seed`, `object-store`, `seia-url` for a file known only by its e-SEIA URL), `path`, `locator` (the scorer's document name: `dia-cap1`, `dia-form`, `dia-anexo-3.3`, `adenda1`, `icsara1`), `sha256`, `bytes BIGINT`, `media_type` | NK `(storage, path)`; UNIQUE `(document_id, locator)`; index `sha256`, `locator` |

- **Parties live here**, with documents, because senders and recipients are parties and cases
  (S4) refer to both. Recipient lists of up to 57 organisations are one row each; persons get
  one party per ordinal.
- **Document keys.**
  - The Cerrillos recursos index has 21 rows in three sub-expedientes, each numbered from 1, all
    with empty folios. So `row_no` is not a key; `source_ref` is.
  - A file's locator names one file of an index row: `index.csv` has 483 files over 268 rows, up
    to 15 per row.
- **No `kernel_event` on a document type.** Which event a document evidences depends on its
  content (RCA favourable or not, PAC granted or refused). That mapping is platform code over
  facts, not a column.
- **Sender, recipients and title.**
  - Senders and recipients are parties. "N destinatarios" lists become one recipient row per
    organisation, read from the list.
  - Natural persons appear by role.
  - A document has no free-text title column: the type is the title. File and attachment names
    stay in the redacted `source_record` payload, because they can name a person.
  - The schema does not check that a document's sender, recipients and parent share its owner;
    the importer builds them from one index and its tests check it.
  - The seed timeline is the index again with the seed pipeline's event label: each row
    resolves to an index row by document id or URL, so it needs no table.

### 5.6b documents: object storage and parsed text (`storage.py`, `document_text.py`; HIF-104)

Document bytes go to an object store (S3 in AWS) under content-addressed keys. Postgres records which key holds each file and what was read from it. Parsed text goes into Postgres as pages, and as chunks that full-text search can find. 5.6 still owns what a document is (`document`, `document_file`). This subsection owns the bytes and the text. It is written against `origin/dev`, where ADR-0024 makes all project data public.

**What the data says (checked 2026-12-06).**
- **Local copy.** `data/seia/docs/` (a submodule, kept out of the main repo for size: ADR-0014 as amended by ADR-0024; 4 expedientes, 2.1 GB) holds 565 PDFs (559 `.pdf`, 6 `.PDF`), 396 `.xml`, 395 `.html`, 28 `.zip`, 11 `.rar`, 2 `.png`, 1 `.txt` and 1 `.tsv`. Eight files are over 50 MB, and the largest is 162 MB.
- **Shared bytes.** Six SHA-256 values occur twice, each time inside one expediente. For example, `a71_MOP_Coquimbo_1065.pdf` is filed under `evaluacion/366` and `evaluacion/413`. So one blob can back several `document_file` rows.
- **PDFs.** `pdfinfo` reads 549 PDFs, with 11,502 pages in all. In a sample of 140 PDFs, 56 have fewer than 200 non-space characters per page. Most of these are plans and drawings, and some are signed scans. The corpus calls them "text PDFs" (`expediente-anatomy.md`, second-hand). That is true of the main chapters and the ICSARAs, but not of the annexes.
- **e-SEIA XML.** The encoding is ISO-8859-1, with HTML inside CDATA. It carries `<Signers>` with names and RUTs. That data is public (ADR-0024).
- **Archive members.** The first 40 archives hold 963 members. Among them are 9 `.xlsx`, 7 `.kmz` and 6 nested `.zip`, all of them ZIP containers, plus `.exe`, `.bat`, `.db`, `.msg`, `.prn` and `.prt` files.
- **Archive names.** 380 of 545 zip members have non-ASCII names without the UTF-8 flag. RAR names are NFD.
- **RAR quirks.** `bsdtar` lists RAR5 directories without a trailing slash, and in 4 of the 11 `.rar` files, `-xOf` on such an entry fails. In the C locale, `bsdtar` prints non-ASCII names as octal escapes.
- **Tools.**
  - Local: `pdftotext` 26.03.0 (poppler), `tesseract` 5.5.2 with `spa`, `bsdtar`.
  - `apps/platform/api/Dockerfile` (`python:3.12-slim`) has none of them. It copies only `packages/db` and `apps/platform/api` before `uv sync --frozen --package platform-api`.
- **What exists on `origin/dev`.**
  - Storage: there is no documents bucket and no S3 service in `compose.yaml`, and `task_app` has no AWS permissions.
  - Writers: nothing outside the models and tests writes `document_file`, so no importer fills it yet.
  - Schema: `document_file.storage` allows `data-seia`, `seed`, `object-store` and `seia-url` (migration `20261206_0004`), and nothing writes `object-store`.
  - Benchmark: there is no S6 migration yet, so `checker_run_input` does not exist.
- **Clock.** Submission closes Sunday at 13:00 (`hackathon/schedule.md`, official). That leaves about 12.7 h from this review.

#### Decisions

1. **Bytes are content-addressed blobs.**
   - Each distinct content is stored once, at key `blobs/sha256/<h[0:2]>/<h[2:4]>/<h>`, where `h` is the lower-case hex SHA-256.
   - The reason is integrity, not privacy. The same bytes always get the same key, a re-import is a no-op, and no user-supplied name ever becomes a path, so path traversal cannot happen.
   - A `blob` row records `sha256`, `key`, the size, the sniffed content type, `etag` and `version_id`.
   - The bucket is not a column: it is per-environment configuration, so a database dump restores into another environment.
2. **Names are kept (ADR-0024).**
   - `document_file.path` keeps the e-SEIA path or URL.
   - A new `document_file.original_name` keeps the name as filed or uploaded, normalised to NFC.
   - Downloads send `Content-Disposition: attachment; filename*=UTF-8''<original_name>`.
   - Keys and object metadata still carry no names: keys are content-addressed, and one blob can have several names.
3. **Bucket (after the hackathon, D6).**
   - Each environment gets one private bucket, `hif-<env>-documents-<account id>`, with SSE-S3, `BucketOwnerEnforced`, all public access blocked and a TLS-only policy. This mirrors the tfstate bucket.
   - Versioning is on. Lifecycle rules:
     - current versions under `staging/` expire after 1 day;
     - noncurrent versions under `staging/` expire after 1 day;
     - noncurrent versions elsewhere expire after 90 days;
     - incomplete multipart uploads are aborted after 7 days.
   - Reads use presigned GET URLs valid for 300 s, authorised per `document_file`, never per blob.
4. **Dev and CI need no AWS, and use the same S3 code path (ADR-0027).**
   - `make up` runs an S3-compatible container (RustFS, pinned by tag and digest) and creates the bucket; `OBJECT_STORE_KIND=s3-compatible` points `S3ObjectStore` at it. On AWS only the variables change (`OBJECT_STORE_KIND=s3`, no endpoint, task-role credentials).
   - Unit tests use `MemoryObjectStore`; `S3ObjectStore` is tested with `moto`. Both run one contract suite, so CI needs no container.
   - The dev image is replaceable by any S3-compatible image (MinIO is archived: `stack/pitfalls.md`).
5. **Text is parsed once per (blob, pipeline version), and a finished run never changes.**
   - A parse run belongs to the blob, so bytes shared by several files are parsed once.
   - Once a run is `ok` or `partial`, its pages and chunks are immutable. Only `failed` runs, and `running` runs whose lease expired, are retried.
   - Pages and chunks are written only in the run's final transaction, so a failed attempt leaves no rows to delete.
   - Citations use `(parse_run_id, chunk_no)`, never `text_chunk.id`.
6. **Search is Postgres full-text search now; embeddings come later.**
   - `text_chunk.tsv` is a generated `tsvector` built with the `spanish` config, under a GIN index.
   - pgvector is out of scope. It needs an ADR, image changes in three places (`packages/db/postgis`, CI's `postgis/postgis:18-3.7`, ECS), a model and a budget.
   - The benchmark's observations name chapters, annexes and numbered sections, which lexical search plus `heading_path` serves.
7. **A search hit is a chunk, and it can be cited by several files.** Q9 returns one row per chunk, with every `document_file` in the expediente that shares the blob (decision 1). The caller chooses the locator. Chunks never cross a blob.
8. **Archive members become files, keyed on path and content (D8, ADR-0034).**
   - docparse's `POST /unpack` reads the archive and returns its manifest and members; the platform never opens an archive itself.
   - Each included member becomes a `document_file` with `storage = 'archive'`, `parent_file_id`, `member_key` and `member_name` (the manifest's NFC path, `outer.zip/inner.zip/x.pdf` for nested entries).
   - `member_key` = SHA-256 of the path, a NUL, and the member's content SHA-256. This replaces the raw-name hash planned earlier: docparse normalises names before the platform sees them, and one archive can list the same path twice with different bytes. Path normalisation is part of `docparse_output`, so a change to it re-keys members under a new run.
9. **ZIP containers are not archives.** If a `PK\x03\x04` file has `[Content_Types].xml` (OOXML), `mimetype` (ODF) or `doc.kml` (KMZ) at its root, the sniffer gives it its own type. It is stored as a single file with an `unsupported` parse for now, and never expanded.
10. **Code layout.**
    - A new workspace package, `packages/documents` (`hif_documents`), holds this code.
    - `hif_db` gains only tables and repositories: no boto3, no subprocesses, no HTTP. Every app and migration imports `hif_db`, and the parsers need binaries that only the worker image has.
11. **Hackathon cut.**
    - Before 13:00:
      - storage with Local and S3 via moto;
      - `blob` and the `document_file` changes;
      - the `data/seia` importer;
      - text-only PDF parsing, chunks and Q9 over one expediente.
    - Deferred, with Linear issues: Terraform, OCR, XML and HTML parsers, archives, uploads, checker input, cleanup. See "Build order".

#### Tables

| Table | Columns | Keys, CHECKs, indexes |
|---|---|---|
| `blob` | `id BIGINT`, `sha256 CHAR(64)`, `key` (`blobs/sha256/...`; stored so the layout can change without a rewrite), `bytes BIGINT`, `content_type` (sniffed, never the client's claim), `etag` (opaque: multipart ETags are not MD5), `version_id`, `verified_at timestamptz` (last HEAD whose size and checksum matched), `created_at` | NK `sha256`; UNIQUE `key`; CHECK `sha256 ~ '^[0-9a-f]{64}$'`; CHECK `bytes >= 0`; CHECK `content_type IN ('application/pdf','application/zip','application/vnd.rar','application/xml','text/html','text/plain','text/tab-separated-values','image/png','image/jpeg','image/tiff','application/vnd.openxmlformats-officedocument','application/vnd.oasis.opendocument','application/vnd.google-earth.kmz','application/octet-stream')` (the sniffer's vocabulary; the OOXML and ODF families are one value each) |
| `document_file` (5.6, changed) | adds `blob_id` (FK `blob`, RESTRICT; NULL only while a `seia-url` file is not yet downloaded), `original_name`, `parent_file_id` (FK `document_file`, CASCADE), `member_key CHAR(64)` (decision 8), `member_name`, `extracted_by_parse_run_id` (FK `parse_run`), `retired_by_parse_run_id` (FK `parse_run`; set when a later extraction no longer lists the member). `storage` keeps `data-seia`, `seed`, `object-store` (uploads), `seia-url` and adds `archive` | existing NK `(storage, path)` and UNIQUE `(document_id, locator)`; UNIQUE `(id, blob_id)` (target of composite FKs); UNIQUE `(parent_file_id, member_key)`; CHECK `(storage = 'archive') = (parent_file_id IS NOT NULL)`; CHECK `(parent_file_id IS NULL) = (member_key IS NULL)`; CHECK a member has `extracted_by_parse_run_id`; CHECK `member_key` is hex; CHECK `storage = 'seia-url' OR blob_id IS NOT NULL`, added `NOT VALID` in D2 and validated in D11; index `blob_id`. For `archive` rows, `path` = `file:<parent_file_id>!<member_key>`. `parse_run` gains `manifest JSONB`: an unpack run keeps docparse's manifest, skipped members included |
| `upload` (D9) | `id BIGINT`, `staging_key` (`staging/<uuid4>`), `original_name`, `status` (`pending`, `hashing`, `stored`, `rejected`, `expired`), `max_bytes BIGINT`, `expires_at`, `blob_id`, `document_file_id`, `reject_reason` (`too_large`, `type_not_allowed`, `missing`) | NK `staging_key`; CHECK each vocabulary; CHECK `status <> 'stored' OR blob_id IS NOT NULL`; index `(status, expires_at)` |
| `parse_run` | `id BIGINT`, `blob_id` (FK, RESTRICT), `engine JSONB` (docparse's engine map, strings only: Docling and its libraries, the models and `models_sha256`, torch, Tesseract, OCR languages, `docparse_output`), `engine_sha256 CHAR(64)` (sha256 of the canonical engine JSON), `config_sha256 CHAR(64)` (docparse's config), `schema_version SMALLINT` (docparse's response schema), `status` (`queued`, `running`, `ok`, `partial`, `failed`, `unsupported`, `too_large`, `encrypted`), `attempts SMALLINT` (the fencing token), `lease_expires_at`, `started_at`, `finished_at`, `paginated BOOL`, `truncated BOOL`, `page_count INT` (the file's pages), `char_count BIGINT`, `duration_ms INT`, `errors TEXT[]` (docparse components that failed in a partial parse), `error` (docparse's error code, never text), `is_current BOOL` | NK `(blob_id, engine_sha256, config_sha256)`; UNIQUE `(id, blob_id)`; CHECK hex on both sha columns; CHECK `schema_version > 0`; CHECK `attempts BETWEEN 0 AND 3`; CHECK the status vocabulary; CHECK `status IN ('ok','partial') OR NOT is_current`; partial UNIQUE `(blob_id) WHERE is_current`; index `(status, lease_expires_at)`. `text_blob_id` and `text_sha256` come later (§ Later) |
| `parsed_page` | `parse_run_id` (CASCADE), `page_no INT`, `method` (`text`, `ocr`), `text` (indexed), `markdown` (docparse's per-page Markdown; its headings feed `heading_path`), `char_count INT`, `ocr_confidence NUMERIC(4,3)` (Docling's mean over the page's OCR cells, 0..1) | PK `(parse_run_id, page_no)`; CHECK `page_no >= 1`; CHECK `ocr_confidence` between 0 and 1; CHECK `method = 'ocr' OR ocr_confidence IS NULL` |
| `text_chunk` | `id BIGINT`, `parse_run_id` (CASCADE), `chunk_no INT`, `page_from INT`, `page_to INT`, `heading_path TEXT[]`, `text`, `char_count INT`, `has_ocr BOOL`, `tsv tsvector GENERATED ALWAYS AS (to_tsvector('spanish'::regconfig, text)) STORED` | NK `(parse_run_id, chunk_no)`; CHECK `1 <= page_from AND page_from <= page_to`; GIN `tsv` |
| `checker_run_input` (5.9, changed; D10) | adds `document_file_id`, `blob_id`, `parse_run_id` | composite FK `(document_file_id, blob_id)` → `document_file (id, blob_id)`; composite FK `(parse_run_id, blob_id)` → `parse_run (id, blob_id)`, both RESTRICT. The checker's text is therefore provably the file's bytes. The columns are NOT NULL if S6 has not landed, and nullable for older rows if it has |

Notes:
- **Duplicated file columns.** `document_file.sha256`, `bytes` and `media_type` repeat `blob`. The cleanup slice (D11) drops them, after asserting that every row's `sha256` equals its blob's. Until then, the importer writes both.
- **The generated column.** It is declared with `Computed("to_tsvector('spanish'::regconfig, text)", persisted=True)`, as a string, so §4 holds. Autogenerate ignores generation expressions, so a test reads `information_schema.columns.generation_expression`. The two-argument `to_tsvector` is immutable.
- **Moving `is_current`.** In the run's final transaction, clear the old row first, then set the new one. The partial unique index is not deferrable. Engines have no order, so the newest `ok` run of the blob (by `finished_at`, then id) is current. A `partial` run becomes current only when the blob has no `ok` run.
- **Text blob outside the transaction.** The text blob is put before the final transaction. If that transaction rolls back, the object is orphaned. That is harmless, because the key is content-addressed and the next attempt writes the same key.
- **No ingestion status on facts.** Only `parse_run.status` describes work on a blob. Kernel state stays in `seia_case` (§3.3).
- **Deletes.** The app never deletes blobs, parse runs or uploads. Pages and chunks are written once and cascade only from their run.

#### Flows

- **Import from `data/seia`** (`python -m hif_documents import-seia [--expediente N]`, D3).
  1. Read each expediente's `index.csv` (`path, bytes, sha256` per file). Upsert `document`, `document_type` and `document_file` (with `original_name`), and record provenance through `hif_db.importing`. This importer is new work: nothing on `dev` writes `document_file`.
  2. Stream each file, hash it and check the hash against `index.csv`. HEAD the content key, and `put` only if the object is missing, with `ChecksumSHA256`.
  3. Upsert `blob` on `sha256` (`ON CONFLICT DO NOTHING ... RETURNING`), set `document_file.blob_id`, and queue a `parse_run` at the current version.
  4. A second run performs 0 puts and 0 inserts. Inserts are batched (1,000 rows per statement), because GIN maintenance on EFS-backed Postgres is slow.
- **Parsing is docparse's (HIF-107, PR #116).** docparse is a separate service (Docling, its own image, no database). This side owns the bytes, the queue, chunking and search. The contract, agreed with docparse's owner:
  - `POST /parse?first_page=F&max_pages=N` (N at most 500) with the raw bytes as the body and `X-Content-SHA256`; no file name, the type is detected from the bytes. Size limit `DOCPARSE_MAX_BYTES`, 200 MiB by default; 900 s per call, so the client waits 960 s.
  - 200 gives `schema_version` 1: `engine`, `config_sha256`, `status` (`success` or `partial`), `paginated` (false for HTML and Office: one page), `page_count` (always the whole file's), `truncated` (pages follow the window), `pages[]` of `{page_no, text, markdown, ocr, ocr_confidence}`, `errors[]`, `duration_ms`, and an optional DoclingDocument (not requested yet).
  - Errors are `{error, detail}`. Final: 400 (`empty`, `unparseable`, `encrypted` → status `encrypted`, `sha256_mismatch`, `page_out_of_range`), 413 → `too_large`, 415 → `unsupported`, 507. Retried, spending an attempt: 408, 500, 502, 504. 503 (`starting`, `busy`) releases the run without spending one.
  - `GET /ready` (models warm) and `GET /version` (engine and config) let the worker check before claiming and queue a new run when docparse is upgraded.
  - `engine` is a flat map of strings: Docling, docling-core, docling-parse, the models and their `models_sha256`, torch, Tesseract and its OCR languages, and `docparse_output`. `docparse_output` is docparse's own output revision ("2" at the time of writing); docparse bumps it whenever its code changes `text` or `markdown` for the same input, even when no library or model changed. Revision 2 splits paragraphs that cross a page break by Docling's per-page character spans, so each page holds only its own words. Because every field is part of `engine_sha256`, any such change queues a new run per blob. The new run replaces the old text as current once it ends `ok` (or `partial` while the blob has no `ok` run); if it fails, the older revision stays current and its run records which engine it came from.
  - Blank pages are returned, with empty text. A window's pages are contiguous from `first_page`; only a `partial` result (Docling's own timeout) can come back short.
- **Parse worker** (`python -m hif_documents parse`, D4; `hif_documents.parse_worker`).
  1. Queue: `GET /version`, then one `queued` run per parseable blob (PDF, HTML, Office, images) that has none for that engine and config. Upgrading docparse queues a new run per blob; old runs stay, so scored checker runs keep their inputs.
  2. Claim: `UPDATE parse_run SET status='running', attempts=attempts+1, lease_expires_at=now()+lease WHERE id = (SELECT id ... WHERE (status='queued' OR (status='running' AND lease_expires_at < now())) AND attempts < 3 ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id, attempts`. A run that expires at `attempts = 3` is set to `failed` first.
  3. Stream the blob from the object store to docparse, 500 pages at a time while `truncated`, renewing the lease between windows (`UPDATE ... WHERE id=:id AND attempts=:mine AND status='running'`; 0 rows means fenced out: stop and discard). Every window must name the same engine and config as the run (else `engine_changed`), start at the page asked for with contiguous pages, keep the same `page_count`, and not ask for more than `ceil(page_count / window)` windows (else `inconsistent_windows`). A paginated file that ends with fewer pages than `page_count` is stored as `partial` with the error `missing_pages`.
  4. Chunk the pages, then the final transaction: fence first (the update locks the row; on 0 rows, write nothing), insert pages and chunks, set the counts and status, move `is_current`.
- **e-SEIA XML (D7).** The parser honours the XML encoding declaration (ISO-8859-1). It extracts the CDATA HTML as text. It keeps `<Signers>` as a final page, because the data is public (ADR-0024).
- **Archives (D8, ADR-0034).**
  - A ZIP or RAR blob gets an unpack run in the same `parse_run` queue. Its engine is `{docparse_output, operation: "unpack"}` with docparse's `config_sha256`, so it never shares a key with a parse.
  - The worker streams the archive to `/unpack` and checks the answer: `manifest.json` first, every included member present and hashing to its name, the manifest's engine equal to the run's (else `engine_changed`).
  - Each distinct member is stored once as a blob (put-if-absent by SHA-256), then queued for parsing like any blob. Under every file that holds the archive, one `document_file` per included member; skipped members (unsupported, damaged, unsafe path, too large) stay in the manifest only.
  - docparse's limits (2 GiB expanded, 5,000 entries, depth 3) answer 413 and end the run `too_large`; 415 `unsupported`; 400 `encrypted` or `failed`; 504 retries; 503 releases. `complete: false` ends the run `partial` with `incomplete_archive`.
  - ZIP containers are sniffed by root entry (decision 9) and never unpacked.
  - Re-extraction under a new engine upserts members on `(parent_file_id, member_key)` and sets `retired_by_parse_run_id` on members no longer listed. Members are never deleted. An incomplete listing retires nothing: it cannot tell a removed member from an unreadable one.
  - A copy of an archive filed after its blob was unpacked gets its members from the stored manifest when the queue is next filled; it needs no new unpack.
- **Chunking.**
  - Deterministic: about 1,800 characters with a 200-character overlap.
  - It breaks at detected headings (numbered `3.2.1`, `CAPÍTULO`, `ANEXO`), and a chunk stays inside one parse run, so inside one blob.
  - `heading_path` comes from the numbering stack, and `has_ocr` is set when any of the chunk's pages was OCR.
- **Operator upload (D9, after authentication exists).**
  1. `POST /api/uploads` returns a presigned POST for `staging_key`, with a `content-length-range` up to `max_bytes`.
  2. `POST /api/uploads/{id}/complete` only sets `status = 'hashing'` and returns 202. The ALB idle timeout is 60 s, so the API does no hashing.
  3. The worker hashes the object, sniffs its type, copies it to the content key, deletes the staging object, upserts `blob` and attaches a `document_file` with `storage = 'object-store'` and `original_name`.
  4. The client's claimed hash is never trusted.
  5. D9 waits for user authentication and a per-user rate limit. Until then there is no public upload endpoint.

#### Queries

| Query | Shape | Index |
|---|---|---|
| Q9 text search in an expediente | `SELECT c.parse_run_id, c.chunk_no, c.page_from, c.page_to, c.heading_path, ts_rank_cd(c.tsv, q) AS rank, array_agg(f.id ORDER BY f.id) AS file_ids FROM text_chunk c JOIN parse_run r ON r.id = c.parse_run_id AND r.is_current JOIN document_file f ON f.blob_id = r.blob_id JOIN document d ON d.id = f.document_id AND d.expediente_id = :id, websearch_to_tsquery('spanish', :q) q WHERE c.tsv @@ q GROUP BY c.id, q ORDER BY rank DESC, c.parse_run_id, c.chunk_no LIMIT :n`. One row per chunk; `file_ids` lists every citable file | GIN `tsv`; index `document_file.blob_id`; partial UNIQUE `parse_run(blob_id) WHERE is_current` |
| Q10 a file's current text | `document_file.blob_id` → `parse_run WHERE blob_id = :b AND is_current`, then `parsed_page` by PK | partial UNIQUE; PK |
| Q11 work queue | claim `UPDATE` above | `(status, lease_expires_at)` |

Q9 has three tests:
- `EXPLAIN` shows the GIN index in use, as for Q1 and Q4.
- Two documents sharing one blob give one row whose `file_ids` holds both files.
- `LIMIT n` returns n distinct chunks.

#### What is not stored, and why

ADR-0024 makes the data public, so none of these rules is about privacy.

| Not stored | Rule | Reason |
|---|---|---|
| Names in object keys or S3 metadata | Keys are `blobs/sha256/...` or `staging/<uuid4>` | Dedupe, no path traversal; one blob can have several names |
| Document text in `error` or logs | Errors carry the exception class and exit code; logs carry `blob.id`, `sha256` and `document_file.id` | Logs stay small and greppable |
| Object-store contents in git | `var/objects/` is git-ignored, and a `tests/repo` test asserts the ignore | Size (2.1 GB) |
| Fixtures copied from `data/seia` | Tests use synthetic PDFs (`tests/documents/make_pdf.py`), one synthetic OCR image, a synthetic zip bomb, a cp437-named zip and a RAR5 file with a directory entry | The submodule is not checked out in CI |

#### Python interfaces

The package is `packages/documents` (`hif_documents`), added to the root `[tool.uv.workspace]` members, `[tool.uv.sources]`, ruff `src` and the import-linter `root_packages`.

```python
# hif_documents.storage: depends on boto3 only; never imports hif_db or parsing
@dataclass(frozen=True, slots=True)
class StoredObject:
    key: str; bytes: int; etag: str; version_id: str  # Local generates version ids

class ObjectNotFoundError(Exception):

class ObjectStore(Protocol):
    def put(self, key: str, data: BinaryIO, *, size: int, sha256: str, content_type: str) -> StoredObject: ...
    def open(self, key: str) -> AbstractContextManager[BinaryIO]: ...  # streaming get
    def head(self, key: str) -> StoredObject: ...                     # raises ObjectNotFoundError
    def copy(self, src_key: str, dst_key: str) -> StoredObject: ...
    def delete(self, key: str) -> None: ...                           # staging/ only, enforced
    def presign_get(self, key: str, *, expires: timedelta, download_name: str) -> str: ...

def blob_key(sha256: str) -> str: ...  # "blobs/sha256/ab/cd/<sha256>"
# S3ObjectStore(client, bucket), MemoryObjectStore()
# Settings: discriminated union on OBJECT_STORE_KIND = s3 | s3-compatible | memory; no optional fields.
```

```python
# hif_documents.pages and hif_documents.chunking: pure; never import hif_db or storage
@dataclass(frozen=True) class TextPage: page_no: int; text: str; markdown: str = ""; ocr: bool = False; ocr_confidence: float | None = None
@dataclass(frozen=True) class SkippedPage: page_no: int
def chunk(pages: Sequence[TextPage | SkippedPage], *, target_chars: int = 1800, overlap: int = 200) -> list[Chunk]: ...

# hif_documents.docparse: the docparse client (contract above); DOCPARSE_URL required, no default
class Docparse(Protocol):
    def ready(self) -> bool: ...
    def version(self) -> Engine: ...  # engine JSON + config_sha256; Engine.engine_sha256 names it
    def parse(self, data: BinaryIO, *, size: int, sha256: str, first_page: int = 1, max_pages: int = 500) -> ParseResult: ...
# HttpDocparse (standard library HTTP, streams the body); DocparseError carries outcome FINAL | RETRY | WAIT
# and the parse_run status to record. Tests use a fake.
```

`hif_documents.seia_import` and `hif_documents.parse_worker` import `hif_db`, `storage` and `docparse`; the CLI runs them (`import-seia`, `parse`). Q9, Q10 and the blob search live in `hif_db.repositories.TextSearch`. Later: `UploadService`.

The repositories (`BlobRepository`, `ParseRunRepository`, `UploadRepository`) live in `hif_db/repositories/`.

Import-linter contracts:
- `hif_db` never imports `hif_documents`.
- `hif_documents.storage` never imports `hif_db`; `hif_documents.pages` and `chunking` import neither.
- `platform_api.api` never imports `hif_documents`.
- `platform_api.services` → `hif_documents.pipeline` sits above `hif_db` in the layer contract.

Images:
- `apps/platform/api/Dockerfile` adds `COPY packages/documents packages/documents` before `uv sync`. The API needs no system binaries.
- No parser binaries on this side: poppler, Tesseract and Docling live in docparse's image (HIF-107). The worker needs only Python; until it has a compose service it runs as the CLI.
- `stack/versions.md` gets rows for boto3, moto, poppler, tesseract and libarchive-c as each one lands.

#### Build order (one issue, branch and PR each; HIF-104's split)

| Slice | Content | Depends on | When |
|---|---|---|---|
| D0 | This subsection; ADR-0027 | | hackathon (with D1-D3, one PR) |
| D1 | `hif_documents.storage`: protocol, Memory, S3, `blob_key`; one contract suite over both (S3 via moto); the RustFS dev container; settings union; workspace wiring, import-linter contracts, API Dockerfile `COPY` | D0 | hackathon |
| D2 | Schema: `blob`; `document_file` gets `blob_id`, `original_name`, `archive` storage and member columns; storage CHECK rewritten in a new migration (`object-store` kept); blob CHECK `NOT VALID`; `BlobRepository`; CHECK and NK tests | D0 | hackathon |
| D3 | `import-seia`: `index.csv` → `document`/`document_file` → object store → `blob`; idempotency test (second run: 0 puts, 0 inserts); `--expediente` | D1, D2 | hackathon |
| D4 | `parse_run`, `parsed_page`, `text_chunk` migration; docparse client, chunker, fenced worker; generated-column, GIN, fencing (two workers, one expired lease) and immutability tests; Q9 in `TextSearch` with its three tests | D3 | hackathon |
| D5 | Search endpoint on Q9, `make gen-api`, a minimal UI list | D4 | hackathon, if time |
| D6 | Infra: `infra/storage.tf` (bucket, versioning, SSE, public block, TLS policy, lifecycle incl. noncurrent `staging/`), `task_app` S3 policy scoped to `blobs/*` and `staging/*`, ECS variables, `doc-worker` task; `terraform plan` in the PR, applied by a person | D1 | after |
| D7 | e-SEIA XML acts and plain text (docparse answers 415 for both); OCR is docparse's (Docling with Tesseract) | D4 | after |
| D8 | Archives via docparse `/unpack` (ADR-0034): members keyed on path and content, retire rule, manifest on the run; XML and KMZ parseable | D4 | after |
| D9 | Uploads: `upload` table, presigned POST, async completion in the worker, `make gen-api` | D6, authentication | after |
| D10 | `checker_run_input` columns and composite FKs | D4, S6 | after |
| D11 | Cleanup: VALIDATE the blob CHECK; drop the duplicated `document_file.sha256`/`bytes`/`media_type` | D3 run in every environment | after |

D6–D11 are filed as Linear issues and are not started before 13:00. The hackathon cut is demonstrable on a local stack. Text in the deployed environment needs D6.

#### Risks

| Risk | Handling |
|---|---|
| The cut still slips | D5 is optional; D0–D4 are each small; cut scope in Linear, not gates |
| OCR cost: roughly 4,600 low-text pages, 6–19 CPU-hours at 300 dpi | Deferred to D7; plans larger than A3 skipped; 4,000 px cap; per-root cap of 500 pages with `partial`; timed on one expediente first |
| Worker OOM on large pages | Pixel cap; an OOM is a lost lease, retried up to 3 attempts, then `failed` |
| Two workers on one run | Fencing on `attempts`; pages written only in the fenced final transaction |
| A re-parse changes what a scored run read | Finished runs are immutable; versions add runs; D10 pins file, blob and run with composite FKs |
| Duplicate search hits from shared blobs | Q9 groups by chunk and returns all `file_ids`; tested |
| Zip bombs, hostile or mis-encoded names | Streamed, limits checked while streaming, never extracting by name, raw-name identity, depth 2 |
| Tool upgrades change output silently | docparse reports its engine and config; a new engine hash queues a new run per blob, and every window must name the run's engine |
| Erasing a shared blob removes another file's bytes | No erasure now; a later `blob.erased_at` must check for other references and delete every version |
| Autogenerate misses generated columns, partial indexes and `NOT VALID` | Hand-written migrations; tests read `information_schema` and `pg_constraint.convalidated` |
| `spanish` does not fold accents | Accepted; later an `unaccent` config behind an immutable wrapper |
| Bulk GIN writes on EFS | Batched inserts in D3 and D4; the first full import can drop and rebuild the GIN index |
| Dev disk duplicates the 2.1 GB submodule | `--expediente`; `var/objects/` ignored |

#### Later (not in HIF-104)

- `chunk_embedding` (`text_chunk_id` CASCADE, `model`, `dims SMALLINT`, `embedding vector(dims)`), with NK `(text_chunk_id, model)` and an HNSW index. It needs its own ADR, pgvector in three images and a model choice.
- Upload ownership and authentication.
- Erasure.
- An accent-insensitive search config.

#### Review record

| Finding | Answer |
|---|---|
| B1 scope cannot ship by 13:00 | Hackathon cut is D0–D4 (D5 optional): Local and S3-via-moto storage, blob, importer, text-only parsing, Q9. Terraform, OCR, XML/HTML, archives, uploads, checker input and cleanup are D6–D11, after 13:00 |
| B2 D4 calls an importer that does not exist | Confirmed on `dev`. D3 now owns the `index.csv` → `document`/`document_file`/`blob` importer |
| B3 Q9 duplicates hits and leaves citation ambiguous | Q9 groups by chunk and returns `file_ids`; a test uses two documents sharing one blob; chunks are defined per blob; citations use `(parse_run_id, chunk_no)` |
| M1 privacy premise repealed by ADR-0024 | Rebased on `dev`. Names kept (`original_name`, `Content-Disposition`); XML redaction and `redacted_fields` dropped; open question closed as "names allowed"; content-addressed keys kept for dedupe and traversal reasons. The stale `document.py` docstring is noted for a separate issue |
| M2 ZIP sniff expands xlsx, kmz, docx and odt | Sniffer inspects root entries; OOXML, ODF and KMZ get their own types (added to the CHECK), stored whole with an `unsupported` parse |
| M3 RAR handling breaks on real files | Replaced per-member `bsdtar -xOf` with one libarchive pass: directories by entry type, no name patterns, linear cost |
| M4 archive member identity unstable | Members keyed on `(parent_file_id, member_name_sha256)` of raw bytes; `path` built from that hash; `member_no` removed; NFC display name; `extracted_by_`/`retired_by_parse_run_id` with an upsert-and-retire rule |
| M5 lease has no fencing or heartbeat | `attempts` is the fencing token on claim, renewal and the final write; 10-min lease renewed every 20 pages; at most 3 attempts |
| M6 same-version re-parse rewrites chunk ids | `ok` and `partial` runs are immutable; only failed or expired runs retry, and they have no rows; citations use `(parse_run_id, chunk_no)` |
| M7 blob CHECK before backfill | Added `NOT VALID` in D2, validated in D11 after D3 has run everywhere |
| M8 nothing ties checker input to its file | `checker_run_input` stores `document_file_id`, `blob_id` and `parse_run_id`, with composite FKs to `document_file (id, blob_id)` and `parse_run (id, blob_id)`. Correction: S6 has no migration on `dev` yet, so the columns are NOT NULL unless S6 lands first |
| M9 API image will not build | API Dockerfile copies `packages/documents`; workspace, uv sources, ruff `src` and import-linter roots updated in D1 |
| M10 synchronous, unauthenticated upload completion | Completion is async (202, then the worker hashes); D9 waits for authentication and rate limiting; no public upload endpoint before then |
| M11 300 dpi OCR on plans | `-scale-to 4000`; pages larger than A3 are `skipped-large`; OCR cap counted per root blob |
| m1 ADR number | ADR-0027, assigned by the coordinator |
| m2 derived bucket and key | `bucket` dropped (environment config); `key` kept with UNIQUE `key` |
| m3 versioning vs staging lifecycle | Noncurrent `staging/` versions expire after 1 day |
| m4 silent tool upgrades | `TOOL_VERSIONS` test against the image |
| m5 `is_current` to a newer `partial` | `ok` preferred; `partial` current only when no `ok` run exists |
| m6 text blob outside the transaction; index order | Stated in Notes: orphan is harmless; clear old, then set new |
| m7 sniffer too narrow; XML encoding | BOM, whitespace and `<!DOCTYPE html>` handled; XML parser honours the declaration |
| m8 wider litter | Only OS litter is skipped; other files are stored as octet-stream with `unsupported` |
| m9 bsdtar locale | `LANG=C.UTF-8` pinned in the worker image and CI |
| m10 `object-store` rename | Not renamed; uploads use `object-store`; only `archive` is added |
| m11 database size, GIN on EFS | Batched inserts; optional GIN rebuild on the first import |
| m12 base branch | Rewritten against `origin/dev` facts (ADR-0024, migrations 0001–0006, no S6, `object-store` unused) |

### 5.7 evaluation: ICSARA, pronouncements, Adenda, PAS (`evaluation.py`)

Only what the documents state. Every reading that needed an annotator's judgement is in 5.9.

| Table | Columns | Keys |
|---|---|---|
| `icsara` | `expediente_id`, `document_id`, `sequence SMALLINT` (1, 2, 3, ... in the order issued; a court-ordered retroaction adds a new one), `kind` (`icsara`, `complementario`, `additional`), `answer_due_on` | NK `(expediente_id, sequence)`; UNIQUE `document_id` |
| `observation` | `icsara_id`, `obs_key` (`R1-C1-001`, `R2-C1-1.1`), `chapter_no`, `chapter_title`, `number` (text: `1`, `10.7`), `text` (SEA's official text; loaded only from the private submodule, never in fixtures) | NK `(icsara_id, obs_key)` |
| `pronouncement` | `expediente_id`, `document_id`, `organization_id`, `subject` (`dia`, `eia`, `adenda`, `adenda_complementaria`, `ice`), `verdict` (`conforme`, `con_observaciones`, `no_participa`, `inconforme`, `other`; read from the document type), `letter_date` | UNIQUE `document_id` |
| `observation_attribution` | `observation_id`, `organization_id`, `document_id` (where the text says so) | NK `(observation_id, organization_id)` (only attributions the ICSARA text states; 3 rows in ST5 round 1) |
| `adenda` | `expediente_id`, `document_id`, `icsara_id` (the ICSARA it answers), `filed_on` | UNIQUE `document_id`; index `icsara_id` |
| `pas` | `article SMALLINT` (`140`), `title`, `kind` (`environmental`, `mixed`, `pronouncement`) | PK `article` |
| `pas_grantor` | `pas_article`, `organization_id`, `valid_from`, `valid_to`, `inferred BOOL` | NK `(pas_article, organization_id, valid_from)` NULLS NOT DISTINCT (joint grantors, such as 123 with SAG and SBAP, and grantors that change over time) |
| `expediente_permit` | `expediente_id`, `pas_article`, `document_id` (where it is declared or pronounced) | NK `(expediente_id, pas_article)` |
| `pronouncement_pas` | `pronouncement_id`, `pas_article` | PK both |

Each fact table has a full natural key, so its importer upserts and never checks then inserts.

### 5.8 participation, decisions and proceedings (`proceedings.py`)

| Table | Columns | Keys |
|---|---|---|
| `participation_process` | `expediente_id`, `kind` (`pac`, `pac_new_round`, `pcpi`, `pcpi_new_round`, `indigenous_meetings`), `round SMALLINT`, `opens_on`, `closes_on`, `ordered_by_document_id` | NK `(expediente_id, kind, round)` NULLS NOT DISTINCT |
| `citizen_observation` | `participation_process_id`, `party_id` (natural persons by role), `document_id`, `submitted_at` | NK `(participation_process_id, document_id, party_id)` (a compiled PAC document holds several observers) |
| `qualification` | `expediente_id`, `kind` (`ice`, `rca`, `deemed_approval_certificate`, `committee_minutes`), `document_id`, `number`, `issued_on`, `notified_on`, `published_on`, `outcome_stated` (`favourable`, `favourable_with_conditions`, `unfavourable`, `recommends_approval`, `recommends_rejection`; what the document says) | NK `(expediente_id, document_id)` |
| `rca_commitment` | `qualification_id`, `item_ref` (section of the RCA), `kind` (`condition`, `voluntary_commitment`, `monitoring`), `summary` | NK `(qualification_id, item_ref)` |
| `proceeding` | `expediente_id`, `project_id` (exactly one: an SMA elusion case or a pertinencia has no expediente), `source_ref` (the recurso's e-SEIA id, the court rol `R-271-2020`, the SMA case id), `kind` (`reposicion`, `reclamacion`, `invalidacion`, `tribunal_ambiental`, `corte_apelaciones`, `casacion`, `sma_sanction`, `revision`, `caducidad`, `renuncia`, `pertinencia`), `forum_organization_id`, `challenged_document_id`, `parent_proceeding_id`, `filed_on`, `decided_on`, `outcome_stated`, `legal_source` | NK `(expediente_id, project_id, kind, source_ref)` NULLS NOT DISTINCT; CHECK exactly one owner |
| `proceeding_document` | `proceeding_id`, `document_id`, `role` (`filing`, `admissibility`, `ruling`, ...) | PK both |

- **What these tables hold.** Each records what a document says (`outcome_stated`), never where
  a case is.
- **Proceeding vs case.** A proceeding is the e-SEIA or court record of a remedy. Its kernel
  counterpart is the case's events.
- **Remedies.** They share one table because they share their shape. Each targets an act
  (`challenged_document_id`): Cerrillos' reposición challenges the PAC refusal, not the RCA.
  Accumulated court cases share a parent.
- **Pertinencias** are proceedings at the project level, with no expediente.

### 5.9 benchmark and gold (`benchmark.py`)

| Table | Columns | Keys |
|---|---|---|
| `benchmark_case` | `slug` (`st5`, `cerrillos`, `edcscl11`, `kimal-lo-aguirre`), `expediente_id`, `title`, `role` (`positive`, `negative`, `process_path`) | NK `slug` |
| `gold_set` | `slug` (`st5-icsara1`), `version`, `benchmark_case_id`, `task` (`detectability`, `attribution`, `attribution_items`, `adenda_answer`, `round2_thread`), `source_path`, `source_sha256`, `data_source_id` | NK `(slug, version)` |
| `gold_item` | `gold_set_id`, `item_key` (the CSV's row key: `R1-C1-001`, `021/i1`), `observation_id` (null when the item is not an observation: a letter item with no match, a PAC answer), `chapter_no`, `label`, `kind` (set exactly on `pre_filing_detectable` rows), `evidence_refs TEXT[]`, `confidence`, `passes`, `attributes` (task-specific vocabulary columns: `first_label`, `blind_kind`, `thread`, ...; never notes or the annotator) | NK `(gold_set_id, item_key)` |
| `gold_link` | `gold_item_id`, `relation` (`attributed_to`, `parent_observation`, `answered_by`, `matches_observation`), `target_type` (`organization`, `observation`, `document`, `gold_item`), `target_key` (text id), `strength` (`exact`, `partial`) | NK `(gold_item_id, relation, target_type, target_key)` |
| `checker` | `slug`, `version`, `description` | NK `(slug, version)` |
| `checker_run` | `checker_id`, `expediente_id` or `project_id` (exactly one: CHECK `num_nonnulls(project_id, expediente_id) = 1`), `case_id`, `model`, `params JSONB`, `status` (`queued`, `running`, `succeeded`, `failed`, `cancelled`), `findings_sha256` (set exactly when succeeded), `cost_usd NUMERIC(12,4)`, `tokens_in`, `tokens_out` (final totals), `token_budget BIGINT` (default 3,000,000, CHECK `> 0`), `summary TEXT` (the evaluation's 2-3 sentence ICSARA synthesis, null until written) | index `(expediente_id, created_at)`; index `(project_id, created_at)` |
| `checker_run_attempt` | `checker_run_id`, `attempt_no`, `lease_until`, `lease_owner` (the worker, `hostname-pid`; non-empty), `tokens_in`, `tokens_out`, `checkpoint JSONB`, `started_at`, `finished_at`, `error` (null, or one of `budget_exceeded`, `run_timeout`, `invalid_output`, `model_unavailable`, `lease_expired`, `input_unavailable`, `internal_error`, `released`, `cancelled`) | NK `(checker_run_id, attempt_no)`; partial UNIQUE `checker_run_id WHERE finished_at IS NULL` (one attempt holds the lease) |
| `model_response` | `checker_run_attempt_id`, `response_id` (OpenAI's `resp_...`, non-empty), `status` (`queued`, `in_progress`, `completed`, `failed`, `cancelled`, `incomplete`), `tokens_in`, `tokens_out`, `history JSONB` (the messages that resume the poll), `response JSONB` (the model's response, set exactly when completed) | NK `response_id` |
| `checker_run_input` | `checker_run_id`, `document_file_id`, `blob_id`, `parse_run_id` (D10: composite FKs to `document_file (id, blob_id)` and `parse_run (id, blob_id)`) | PK `(checker_run_id, document_file_id)` |
| `finding` | `checker_run_id`, `finding_key` (`f1`), `refs TEXT[]` (CHECK 1-5 non-empty elements), `summary`, `kind` (the gold's `detect_kind` vocabulary), `chapter_no` (as `observation.chapter_no`), `attributes` | NK `(checker_run_id, finding_key)`; index `(checker_run_id, chapter_no)` |
| `run_score` | `checker_run_id`, `gold_set_id`, `scorer_version`, `gold_total`, `caught`, `noise`, `total_findings`, `scored_at` | NK `(checker_run_id, gold_set_id, scorer_version)` |
| `finding_match` | `run_score_id`, `checker_run_id`, `gold_set_id`, `finding_id`, `gold_item_id`, `strength` (1-3), `credited BOOL` | NK `(run_score_id, finding_id)`; composite FKs pin the finding to the scored run and the item to the scored gold set |

- **Many-to-many judgements.** `gold_link` holds the attribution sets (`dga;pudahuel`), the
  letter-item ↔ observation links (31 pairs with several items, 7 items with two observations),
  round-2 parents and PAC threads. Its targets are text keys, so it can point at a PAC answer
  that has no observation row.
- **Re-annotation and re-scoring.** First and blind passes live in `attributes`. A re-annotation
  is a new `gold_set` version, and a re-score is a new `run_score`. Nothing is overwritten.
- **Built in HIF-65, with these changes.** A run's job state (lease, retries, checkpoint) is
  `checker_run_attempt`; `checker_run` is the result. `gold_item` also has `chapter_no`, and
  `kind` is set exactly on `pre_filing_detectable` rows. Several findings may be credited to one
  gold item (SEA's observation split in parts); a repeat is kept with `credited = false`. The
  loader (`hif_db.gold`) loads `st5-icsara1`, `st5-icsara2` and `kimal-icsara1`: keys, chapters,
  labels and locators, never notes or SEA text.
- **Completed for the SEIA evaluator in HIF-233** (migration `0019`). A titular can evaluate a project
  before filing, so a run belongs to an expediente or to a project, never both: a filed project's run
  names the expediente, which already names its project. `cancelled` joins the run statuses. An
  attempt records who holds its lease, and its `error` is the evaluator's code (`released` and
  `cancelled` are end reasons, not errors; `released` spends no attempt). Each Responses API
  response (background mode) is a `model_response` row under its `response_id`, tied to the attempt
  that requested it; the worker polls OpenAI by that id and the frontend polls its stored status. The unique
  `response_id` makes each response's tokens count once against the run's `token_budget`.

### 5.10 geodata layers (`geodata.py`)

| Table | Columns | Keys and indexes |
|---|---|---|
| `geo_layer` | `slug` (manifest id `mma-snaspe`; `sea-arcgis:<service>:<layer id>` for catalogued SEA layers), `title`, `theme`, `art11_letters TEXT[]`, `data_source_id`, `geometry_type`, `feature_count`, `retrieved_at`, `licence`, `redacted_fields TEXT[]`, `query_url`, `requires_token BOOL`, `loaded BOOL` | NK `slug` |
| `geo_feature` | `geo_layer_id`, `source_ref`, `name`, `geom geometry(Geometry,4326)`, `properties JSONB` (whitelisted), `content_sha256`, `import_run_id` | NK `(geo_layer_id, source_ref)`; GiST `geom` |
| `geo_feature_part` | `geo_feature_id` (CASCADE), `geo_layer_id` (denormalised for the composite index), `geog geography(Geometry,4326)` (from `ST_Subdivide(geom, 256)`) | GiST `(geo_layer_id, geog)` (btree_gist) |
| `project_part` | `expediente_id`, `data_source_id`, `source_ref`, `kind` (`work`, `area_of_influence`), `name`, `phase`, `geom geometry(Geometry,4326)`, `area_ha`, `properties JSONB` | NK `(data_source_id, source_ref)`; GiST `geom` |

- **Distance queries** run on `geo_feature_part`. The largest comuna has 497,705 vertices, and
  geography distance on a polygon that size is slow. Subdivided parts keep every test small, and
  the composite index serves "these layers, near this point". Results are grouped back to
  features.
- **Comunas and regions** answer point-in-polygon at import time only, as geometry with GiST.

## 6. Queries and the index each uses

| Query | Shape | Index |
|---|---|---|
| Q1 near a point | `expediente WHERE location_quality = 'surveyed' AND ST_DWithin(location, :pt, :r) ORDER BY location <-> :pt, id LIMIT :n` (geography column: no cast) | GiST `location` |
| Q2 by comuna or region | `expediente_comuna.comuna_cut = :cut` (or `IN` the region's comunas) joined to `expediente` filters | btree `comuna_cut`, `listing_status`, `instrument`, `filed_on` |
| Q3 by `id_expediente` | `expediente.seia_id = :id`, then its cases | UNIQUE `seia_id`; index `seia_case.expediente_id` |
| Q4 features near | `geo_feature_part WHERE geo_layer_id = ANY(:layers) AND ST_DWithin(geog, :pt, :r)`, grouped by feature | GiST `(geo_layer_id, geog)` |
| Q5 case history | `case_event WHERE case_id = :id ORDER BY seq` | NK `(case_id, seq)` |
| Q6 documents | `document WHERE expediente_id = :id ORDER BY part, index_seia_id, row_no` | composite index |
| Q7 observations | `observation` by `icsara_id`; threads through `gold_link` | NK |
| Q8 run vs gold | `finding_match` by `run_score_id` | NK |

Each slice's tests assert with `EXPLAIN` (on a few thousand rows, after `ANALYZE`) that Q1 and Q4
use their GiST index.

## 7. Extensibility rules

1. **New source.** Add a `data_source` row and an adapter. The adapter yields `(source_ref,
   redacted payload, canonical rows)`. No table changes.
2. **New field.** It stays in `source_record.payload`. It moves to `attributes` when an app shows
   it, and becomes a column (with a migration) only when a query filters, joins, sorts or
   constrains on it.
3. **New geodata layer.** Rows in `geo_layer` and `geo_feature`; the importer fills
   `geo_feature_part`.
4. **New kernel state, event or actor.** Nothing changes in the database (decision 4).
5. **New entity.** A module under `hif_db/models/`, its own slice issue, migration and
   repository. It references other scopes by FK and never adds columns to another scope's table
   in the same PR.
6. **New label task or checker.** Rows in `gold_set` or `checker`; task columns go to
   `gold_item.attributes`.
7. **Alonso's snapshot (PR #45).** Its rows land as follows:
   - inventory: `data_source.slug = 'sea-arcgis-snapshot-2026-12-02'`, upserted by `ID_EXPEDIENTE`
     into `expediente.seia_id`;
   - ArcGIS catalog (2,076 rows): `geo_layer` rows with `loaded = false`;
   - footprints: `project_part`;
   - expediente timeline and documents: the S3 document adapter. Its `folio` column is our
     `official_number`, and its `identificador_expediente` is our `folio`. Its timeline
     `evento` labels are hints for a replay, not kernel events.
8. **Planned entities.** Each enters through rule 5:
   - SNIFA unidades fiscalizables (22,515 facilities, M:N to RCAs through `IdSea`):
     `regulated_facility` and `facility_expediente`;
   - Comité Técnico and Comisión sessions and votes (documents today);
   - field visits (documents today);
   - `document_section`, for the checker's stored text.

## 8. Risks and how they are handled

| Risk | Handling |
|---|---|
| Kernel values drift from stored values | One writer; the platform's start-up check over real data; the contract test; a generated vocabulary module for `hif_db` proposed to the kernel owners |
| Two apps write the same table | Only the platform writes `seia_case` and `case_event` (an import-linter contract from S4); importers write facts; the citizen app reads |
| Autogenerate does not compare CHECKs | A test asserts every named CHECK exists in `pg_constraint`; a CHECK change ships its migration by review |
| GeoAlchemy2 and Alembic | Spatial columns use `spatial_index=False`, and every spatial index is explicit; `env.py` uses GeoAlchemy2's `render_item` and chains its `include_object` with ours. No expression indexes |
| An expediente id over int4 | `BIGINT` everywhere, and a test with `2170179278` |
| A source changes its codes or statuses | Old values stay in `source_record`; an unknown status is a rejected row in the run, never a guessed one |
| Personal data through payloads or text | Adapters redact before storage and record what they dropped; parties carry roles only; observation text is loaded only from the private submodule; fixtures are synthetic |

## 9. Build order (one issue, branch and PR each)

| Slice | Issue | Tables |
|---|---|---|
| S0 proposal | HIF-55 | this document, ADR-0020 |
| S1 territory, provenance, organisations, project and expediente | HIF-60 | `data_source`, `import_run`, `source_record`, `source_record_entity`, `region`, `comuna`, `holiday`, `organization`, `organization_alias`, `project`, `expediente`, `expediente_comuna`, `expediente_link`, `typology` |
| S2 geodata and footprints | HIF-61 | `geo_layer`, `geo_feature`, `geo_feature_part`, `project_part` |
| S3 documents and parties | HIF-63 | `document_type`, `document`, `party`, `document_recipient`, `document_file` |
| S4 cases and kernel state | HIF-62 | `seia_case`, `case_event` |
| S5 evaluation | HIF-64 | `icsara`, `observation`, `pronouncement`, `observation_attribution`, `adenda`, `pas`, `pas_grantor`, `expediente_permit`, `pronouncement_pas` |
| S6 benchmark | HIF-65 | `benchmark_case`, `gold_set`, `gold_item`, `gold_link`, `checker`, `checker_run`, `checker_run_input`, `finding`, `run_score`, `finding_match` |
| S7 participation and proceedings | HIF-66 | `participation_process`, `citizen_observation`, `qualification`, `rca_commitment`, `proceeding`, `proceeding_document` |

Each slice's foreign keys point only at earlier slices: documents and parties come before cases,
because `case_event.document_id` and `case_event.party_id` point at them. Importers are separate
issues after the slice whose tables they fill. The first, the snapshot import into S1 (with
`comuna_alias` and the real `ProvenanceRecorder`), is its own PR stacked on S1 and part of
HIF-55's acceptance.

## 10. Review record

An adversarial review on Fable checked four rounds against the corpus, the kernel, the scorer,
the data and the built tables; round 4 found no blocking finding. Its findings and the answers are in the PR body.
