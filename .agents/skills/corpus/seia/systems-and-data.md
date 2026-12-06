# Systems, search and data
- Sources: https://seia.sea.gob.cl/busqueda/buscarProyecto.php (form read in a browser, 2026-11-29), https://www.sea.gob.cl/soporte/preguntas-frecuentes-e-seia, https://www.sea.gob.cl/consulta-de-pertinencia, https://www.sea.gob.cl/documentacion/reportes, https://www.sea.gob.cl/documentacion/guias-y-criterios, https://www.sea.gob.cl/terminos-y-condiciones, data/seed/seia/proyectos_seia.csv (SEA public inventory export 2026-12-02)
- Last verified: 2026-12-06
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

**"No calificado" most likely means early termination** (second-hand: inferred from the
SEA's public project inventory, `data/seed/seia/proyectos_seia.csv`, export of 2026-12-02,
measured 2026-12-06; the SEA's pages give no definition):
- **Counts:** 681 projects carry the status, 627 DIAs and 54 EIAs.
- **Filing years:** none was filed before 2010 except one in 1999. Early termination
  exists only since Ley 19.300 arts. 18 bis (DIA) and 15 bis (EIA), so the 1999 row predates
  the mechanism: a legacy status or a data anomaly. The inference covers the other 680.
- **Time from filing to the status date** (`FECHA_CALIFICACION`, from filing; the windows run
  from admission, about 5 días hábiles later):
  - DIAs: median 43 calendar days (p10 39, p90 49), about 30 días hábiles.
  - EIAs: median 58 (p10 56, p90 85), about 40.
  - The median cases sit at the early-termination windows, DIA 30 días and EIA 40
    (`procedure.md`). The EIA tail (p90 85) runs past it, probably because of suspensions.
- **What the model does with it** (second-hand): the case importer proposed in HIF-139 maps the
  status to the kernel's `early_terminated`. Treat that as inferred until an SEA resolution on
  one of these expedientes confirms it.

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

- **The "validated location" export is not actually validated** (found 2026-12-06, measured on
  the export captured 2026-12-05; confidence: official for the export's contents — it is the
  SEA's own file — while the corruption mechanism is our inference).
  - The `generarKMZ.php?validado=1` export is labelled "Proyectos con información de
    localización validada", yet at least 17 continental land-use projects sit in the open
    Pacific, hundreds of kilometres offshore.
  - The signature is a corrupted second longitude digit: lon -76.x/-77.x where -70.x/-71.x is
    expected. Evidence: expedientes 2149274883 (Mirador Santa Sofía, lon -76.547776 lat
    -33.361024, some 500 km offshore), 2152000654 (División Andina, lon -76.268825 lat
    -33.138314) and 2141535007 (Edificio Estacionamientos Plaza Gabriela, lon -77.33772 lat
    -29.952331). One further row carries projected metre coordinates in the lon/lat fields
    (expediente 2147991491).
  - Our map pipeline therefore re-validates every coordinate against the INE comuna polygons
    plus a **100 km** marine buffer and flags failures `location_suspect` (HIF-70); flagged rows
    stay in the dataset with their coordinates unmodified. Why 100 km: the INE comuna polygons
    end at the coastline, so the salmon-farming heartland of the Los Lagos–Aysén inner seas sits
    legitimately tens of kilometres from the nearest polygon edge (a 25 km buffer flags ~900
    rows, almost all real aquaculture centres), while every corrupted-digit row lies more than
    120 km offshore. At 100 km exactly 19 rows are flagged (the 17 continental ones, one row
    with projected metre coordinates, one far-offshore Magallanes well). The accepted
    trade-off: a genuinely wrong point 50-90 km offshore passes unflagged.
- Enforcement and RCAs as enforced: SNIFA and its open-data downloads (`enforcement.md`).
- **Not verified:** SEIA datasets on datos.gob.cl (the catalogue refused automated requests).
- The Ley and the Reglamento as XML, which an agent can fetch:
  `https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667` (Ley 19.300) and
  `...idNorma=1053563` (DS 40). The bcn.cl HTML pages render only in a browser.
