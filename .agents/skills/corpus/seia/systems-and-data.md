# Systems, search and data
- Sources: https://seia.sea.gob.cl/busqueda/buscarProyecto.php (form read in a browser, 2026-11-29), https://www.sea.gob.cl/soporte/preguntas-frecuentes-e-seia, https://www.sea.gob.cl/consulta-de-pertinencia, https://www.sea.gob.cl/documentacion/reportes, https://www.sea.gob.cl/documentacion/guias-y-criterios, https://www.sea.gob.cl/terminos-y-condiciones
- Last verified: 2026-12-04
- Confidence: official

## Traps first

- **No *documented* API, but the search is backed by two endpoints that do answer** (verified
  2026-12-04, ICK-23). There is still no published API, RSS or CSV, and nothing here is
  promised to keep working. What the result page actually uses:
  - `POST busqueda/buscarProyectoResumenAction.php` returns the rows as **JSON**
    (`Content-Type: application/json; charset=ISO-8859-1` — decode as latin-1, not UTF-8),
    with `EXPEDIENTE_ID`, name, region, commune, `WORKFLOW_DESCRIPCION` (DIA/EIA),
    `ESTADO_PROYECTO`, `FECHA_PRESENTACION_FORMAT`, typology, investment and `TITULAR`.
  - `GET mapa/generarKMZ.php?validado=1` returns the **georeferenced points of the search
    currently in the session** as a KMZ; each placemark carries the expediente id in an
    `info.php?id=` URL and a `<coordinates>` point. This is the bulk export; asking for each
    project's point one by one is thousands of requests.
  - Both need a **session cookie** from `buscarProyecto.php` and a browser `User-Agent`.
    Without them the server answers 500 or drops the connection — that is what the earlier
    "no automated access" note here was observing.
  - `offset` counts **tens of rows**, not pages and not rows: the page computes it as
    `(start / 10) + 1` whatever the page size, so with `limit=100` it advances 1, 11, 21.
  - Scale, captured 2026-12-04: **28,605 georeferenced projects nationally**, from 5,239 rows
    in the Metropolitana (5,055 of them georeferenced) down to 364 in Arica y Parinacota.
  - `scripts/fetch_seia_projects.py` in this repository does all of the above, politely.
- The terms say e-SEIA is "gratuito y público" and every file can be consulted by anyone
  (terms clauses 7-8, last updated 2017-12-05), but **they say nothing about automated
  access**. Fetch politely (low rate, cache results) and prefer the downloadable reports.
- Expedientes contain **personal data** of proponents and observers (terms clause 14). Do not
  republish it.
- Some PDFs carry an advanced electronic signature and need a plug-in to validate.

## e-SEIA (the electronic file system)

- Public search, no login: https://seia.sea.gob.cl/busqueda/buscarProyecto.php
- Login for proponents and citizens: https://seia.sea.gob.cl/login.php; citizens follow open
  participation under "Ver Proyectos en PAC".

### Project search form

Form `POST https://seia.sea.gob.cl/busqueda/buscarProyectoResumen.php` with:

| Field | Meaning | Values |
|---|---|---|
| `nombre` | Project name (words in any order) | text |
| `titular` | Proponent | text |
| `folio` | File number | text |
| `selectRegion[]` | Region | 17 options (16 regions + Interregional) |
| `selectComuna[]` | Commune | filled after choosing a region |
| `tipoPresentacion` | Instrument | `DIA`, `EIA`, `Ambos` |
| `projectStatus[]` | Status | En Admisión, En Calificación, Aprobado, Rechazado, No Admitido a Tramitación, No calificado, Desistido, Abandonado, Caducado, Revocado, Renuncia RCA |
| `PresentacionMin` / `PresentacionMax` | Filing date range | dates |
| `CalificaMin` / `CalificaMax` | Qualification date range | dates |
| `sectores_economicos[]` | Sector | Agropecuario, Energía, Equipamiento, Forestal, Infraestructura de Transporte, Infraestructura Hidráulica, Infraestructura Portuaria, Inmobiliarios, Instalaciones fabriles varias, Minería, Pesca y Acuicultura, Planificación Territorial e Inmobiliarios en Zonas, Saneamiento Ambiental, Otros |
| `razoningreso[]` | Route into the SEIA | SMA-approved compliance programme; court ruling; SMA requirement to enter; typology (DS 40 art. 3); voluntary; modification by cambios de consideración |
| `id_tipoexpediente[]` | Typology (RSEIA art. 3 letters and legacy DS 95 types) | 209 options |

**Verified 2026-12-04:** the results' columns are the JSON fields listed above, and the
expediente URL pattern is `https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=<id>`
(`&modo=ficha` for the summary), returned by the endpoint itself as `EXPEDIENTE_URL_PPAL` and
`EXPEDIENTE_URL_FICHA`. **Still not verified:**, and the document list inside an expediente (ICSARA, Adenda, ICE, RCA, PAC
observations). The search was not submitted while ingesting.

## Pertinencias

- File online: https://pertinencia.sea.gob.cl/ (e-Pertinencias, since 2016).
- Search past answers: https://seia.sea.gob.cl/pertinencia/buscar.php (documents 2010-2015 in a
  repository, 2016 onwards electronic).

## Reports and statistics

- Monthly "Reporte Estadístico Mensual de Proyectos en el SEIA" at
  https://www.sea.gob.cl/documentacion/reportes, filterable by name, month and year; URL
  pattern `/documentacion/reportes/reporte-estadistico-mensual-de-proyectos-en-el-seia-{mes}-{año}`
  (latest seen: septiembre 2026, published 2026-10-14). The page also lists a PCPI consultant
  registry, finished procedures and an interactive PAC panel. **Not verified:** the file
  formats (the report page renders for desktop only).

## Guides and criteria

https://www.sea.gob.cl/documentacion/guias-y-criterios (search by keyword, category, year).
Categories: project description guides; art. 11 guides; norms and regulations; area of
influence; citizen participation; methodologies and models; sectoral permits (PAS); plus
instructivos, evaluation criteria, manuals and quality norms. Recent examples: data centres
(2026), birds and bats in transmission lines and wind farms (2026), lithium from salt flats
(2025), terrestrial ecosystems (2025), cumulative and synergistic impacts (2024), climate
change in the SEIA (2024), early citizen participation (2023). PDFs live under
`https://www.sea.gob.cl/sites/default/files/imce/archivos/{yyyy}/{mm}/{dd}/{file}.pdf`.

## Other public data

- Enforcement and RCAs as enforced: SNIFA and its open-data downloads (`enforcement.md`).
- **Not verified:** SEIA datasets on datos.gob.cl (the catalogue refused automated requests).
- The Ley and the Reglamento as XML, which an agent can fetch:
  `https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667` (Ley 19.300) and
  `...idNorma=1053563` (DS 40). The bcn.cl HTML pages render only in a browser.

## Territorial layers, for reading a project against its surroundings

The SMA's ArcGIS server carries the official territorial layers as a single catalogue:
`https://ideserver.sma.gob.cl/arcgis/rest/services/IDE?f=json` lists ~29 services (protected
areas, biodiversity, water and glaciers, cultural heritage, RCAs, sanctions, emission norms,
decontamination plans). Verified 2026-12-04, captured by `scripts/fetch_env_layers.py`.

| Layer | Service / id | Features | State |
|---|---|---|---|
| Cuencas (DGA 2004) | `Recursos_hidricos_glaciares/10` | 136 | captured |
| Zonas saturadas y latentes, aire | `PlanesPrevencionDescontaminacion/0` | 41 | captured |
| SNASPE (áreas protegidas) | `Areas_proteccion_oficial2/41` | 107 | **cannot be fetched**, see below |
| Áreas de Desarrollo Indígena (CONADI 2024) | `Patrimonio_cultural/1` | — | not tried |

Traps, all found the hard way:

- **It is an old ArcGIS: `f=geojson` answers "Output format not supported".** Ask for `f=json`
  (Esri JSON) and convert. Esri winds an outer ring **clockwise** and a hole
  counter-clockwise, the opposite of GeoJSON's right-hand rule; a renderer that trusts the
  winding fills the shape inside out if it is not reversed.
- **`outFields` with named columns answered HTTP 400** where `outFields=*` works.
- Paginate with `resultOffset` / `resultRecordCount`, and stop on `exceededTransferLimit`.
- **The protected-areas service cannot serve its geometry.** `Areas_proteccion_oficial2/41`
  answers `returnCountOnly` with 107, but every geometry request fails: HTTP 500 at five
  features, a timeout with the server's own `maxAllowableOffset` generalisation, the same for
  the per-category layers (35 Parques nacionales, 39 Reservas Nacionales), and eventually
  `returnCountOnly` timed out too. The fallback is the MMA open-data portal's
  `areas-protegidas_geojson.zip` (91 MB, **CC0**) at
  `https://lineasdebasepublicas.mma.gob.cl/datos_abiertos/dataset/areas-protegidas`.
- The zonas saturadas layer carries the useful fields in lowercase — `nombre`, `saturados`
  (the pollutant and averaging period), `latentes`, `tipo`, `Decretos`, `url_ds` — which is
  what makes it the legal fact behind the phrase "zona de sacrificio" rather than a label.
