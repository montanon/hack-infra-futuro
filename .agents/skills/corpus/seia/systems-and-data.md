# Systems, search and data
- Sources: https://seia.sea.gob.cl/busqueda/buscarProyecto.php (form read in a browser, 2026-11-29), https://www.sea.gob.cl/soporte/preguntas-frecuentes-e-seia, https://www.sea.gob.cl/consulta-de-pertinencia, https://www.sea.gob.cl/documentacion/reportes, https://www.sea.gob.cl/documentacion/guias-y-criterios, https://www.sea.gob.cl/terminos-y-condiciones
- Last verified: 2026-11-29
- Confidence: official

## Traps first

- **No API.** No official API, RSS feed or CSV export was found for the SEIA. The project
  search is an HTML form that answers a **POST**; automated fetches of the search pages
  returned HTTP 500, while the same page works in a browser.
- The terms say e-SEIA is "gratuito y público" and every file can be consulted by anyone
  (terms clauses 7-8, last updated 2017-12-05), but **they say nothing about automated
  access**. Fetch politely (low rate, cache results) and prefer the downloadable reports.
- Expedientes show names and contacts of proponents and observers; the terms (clause 14) mention
  personal data. The team treats the data as public (ADR-0024).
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

**Not verified:** the results' columns and the expediente URL pattern (commonly
`https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=<id>`; confirm before
relying on it), and the document list inside an expediente (ICSARA, Adenda, ICE, RCA, PAC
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
