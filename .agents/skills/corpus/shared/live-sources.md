# Live sources
- Sources: the URLs below, each checked on the date given
- Last verified: 2026-12-06
- Confidence: official

The official page behind each topic. Fetch one when a corpus file does not cover what you
need, then fold what you learned back into the file.

## Hackathon

| What | URL | Automated fetch |
|---|---|---|
| Landing page and FAQ (dates, prizes, sponsors, tracks) | https://hackinfrafuturo.cl | Browser only. FAQ answers open one at a time; read them with a small script that clicks each question |
| Opening deck from the kickoff (tracks, prize split, rubric, judging, submission) | https://hackinfrafuturo.cl/welcome | Browser only; one slide per URL hash (`#1` to `#32`): set `location.hash` and read `document.body.innerText` |
| Participant platform (team, track selection, coupons, schedule, rubric, map) | https://platform.hackinfrafuturo.cl | Browser only, **signed in**. Never click "Inscribir a mi equipo" (it locks the team's track) |
| Sponsor deck (schedule, organisers, tiers) | https://hackinfrafuturo.cl/deck | Browser only; one slide at a time (arrow keys), slides 1-9 |
| Application and its conditions | https://hackinfrafuturo.cl/apply | Browser only. Do not accept the conditions on someone's behalf |
| Application edits | https://hackinfrafuturo.cl/postulacion | Browser only |
| Pre-event leaderboard | https://hackinfrafuturo.cl/leaderboard | Browser only |
| Code of conduct | https://indies.la/conducta/ | Yes |
| Earlier landing source (superseded, Nov dates) | https://github.com/indies-cl/infrastructure-hackathon | Yes (`gh api`) |
| Participant notes (second-hand, partly superseded) | https://github.com/domingobarandar-lang/hack-infra-futuro | Yes |

The judging rubric was published at the kickoff (2026-12-05) in the opening deck and on the platform.

## Sponsors

| Sponsor | What | URL | Automated fetch |
|---|---|---|---|
| Payku | Full docs as one Markdown file for AI tools | https://docs.payku.com/ai/payku-docs-es.md | Yes (large: read it in parts) |
| Payku | Chile introduction, per-section pages | https://docs.payku.com/cl/introduction/ | Yes |
| Payku | `Sign` header | https://docs.payku.com/cl/signature/ | Yes |
| Payku | Wallet and payouts | https://docs.payku.com/cl/api/wallet/ | Yes |
| Payku | OpenAPI spec (Chile) | https://docs.payku.com/specs/openapi-cl-es-v1.yaml | Yes |
| Flyra | Docs for LLMs | https://developers.flyra.io/llms.txt | Yes |
| Flyra | MCP setup | https://developers.flyra.io/developers/mcp | Yes |
| Flyra | OpenAPI 3.1 | https://developers.flyra.io/openapi.json | Yes |
| Flyra | Pricing | https://flyra.io/pricing | Not tried |
| Croma | Docs, LLM index | https://docs.usecroma.com/ , https://docs.usecroma.com/llms.txt | Yes (the bare root usecroma.com returned 404 on 2026-11-29) |
| Croma | Participant guide for the event (sources, endpoints, Browser, credits) | https://usecroma.com/es/blog/croma-en-hack-infra-futuro | Read in a browser 2026-12-05; automated fetch not tried |
| ElevenLabs | Docs, LLM index | https://elevenlabs.io/docs , https://elevenlabs.io/docs/llms.txt | Yes |
| Firecrawl | Docs, OpenAPI | https://docs.firecrawl.dev , https://docs.firecrawl.dev/api-reference/v2-openapi.json | Yes |
| Organisers and other sponsors | Own sites | see `sponsors/profiles.md` | Mostly yes; Payku, Alianza Emprende and Smart Plus Robotics render only in a browser |

## Geodata (Chile)

Endpoints for each layer are in `geodata/`; these are the roots.

| What | URL | Automated fetch |
|---|---|---|
| INE Censo 2024 downloads (public bucket) | https://storage.googleapis.com/storage/v1/b/bktdescargascenso2024/o | Yes |
| INE ArcGIS services (census, DPA, SIEDU) | https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services | Yes |
| BCN mapas vectoriales | https://www.bcn.cl/siit/mapas_vectoriales/index_html | Yes, with an honest descriptive User-Agent (curl's default gets 401) |
| MINVU GeoIDE (IPT zoning, urban limits, catastros) | https://geoide.minvu.cl/server/rest/services | Yes. GET only: some layers accept anonymous edits |
| MOP ArcGIS (DGA, Vialidad, DPA) | https://rest-sit.mop.gob.cl/arcgis/rest/services | Yes, slow, occasional 500; no `f=geojson` |
| DGA Mapoteca digital | https://dga.mop.gob.cl/mapoteca-digital/ | Yes, slow (about 150 KB/s) |
| MMA GeoServer (per workspace) | https://ide.mma.gob.cl/geoserver/Medio_ambiente/wfs | Yes; the root `/geoserver/wfs` lists only demo layers |
| SMA IDE ArcGIS | https://ideserver.sma.gob.cl/arcgis/rest/services/IDE | Yes; `f=json` only |
| SNIFA open data | https://snifa.sma.gob.cl/DatosAbiertos | Yes (files on Google Drive) |
| SEA SIG, project map | https://sig.sea.gob.cl/ | Its ArcGIS layer needs a token (499): not usable. The token-free route is the e-SEIA KMZ export below |
| CMN geoportal (ArcGIS Online) | https://services2.arcgis.com/mQ0T5ijzGExuCc9o/arcgis/rest/services | Yes |
| IDE Energía | https://ide-energia.minenergia.cl/server/rest/services | Yes |
| SENAPRED (Visor Chile Preparado) | https://services5.arcgis.com/i7S5PSnIJAUcWvSE/arcgis/rest/services | Yes |
| CIREN (CONAF land use, wildfires) | https://esri.ciren.cl/server/rest/services | Yes |
| IDE Chile geoportal (catalogue) | https://www.geoportal.cl/catalog | Search is browser only |
| OpenFreeMap basemap styles | https://tiles.openfreemap.org/styles/liberty | Yes, no key |
| e-SEIA KMZ export (every SEIA project as a point) | https://seia.sea.gob.cl/mapa/generarKMZ.php?validado=1 | Yes, after a search in the same cookie session; see `geodata/environment-seia.md` |
| Portal IPT API (planning instruments in force, ordinance PDFs) | https://portalipt-api.minvu.cl/instrumentos | Yes; undocumented; page by `tipo` (an unfiltered call returns 504) |
| INE building permits, georeferenced | https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/CRF_PE_v2/FeatureServer | Yes |
| SERNAGEOMIN on ArcGIS Online (its own servers time out) | https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services | Yes |
| MMA RCE species list | https://clasificacionespecies.mma.gob.cl/ | Yes |
| MMA Centro de Descargas (SNAP/SNASPE shapefiles) | https://sna.mma.gob.cl/centro-de-descargas | Yes (page); individual zips not tested |
| IDE MBN catalogue (SNAP metadata, SHP download) | https://idembn.bienes.cl/idembn/catalog/8/SNAP%20%28antiguo%20SNASPE%29 | Metadata page yes; the download URL did not answer curl (2026-12-06) |
| IDE Minagri layer downloads | https://ide.minagri.gob.cl/descarga-de-capas-shp/medio-ambiente/ | Yes (page) |
| CONADI SIIC / SITI | https://siic.conadi.cl/ | SIIC landing yes; `siti.conadi.cl` refuses connections |
| SBAP (Servicio de Biodiversidad y Áreas Protegidas) | https://sbap.gob.cl/ | Yes |
| GBIF occurrences | https://api.gbif.org/v1/occurrence/search | Yes, no key |
| Copernicus EMS activations | https://mapping.emergency.copernicus.eu/activations/api/activations/ | Yes |
| SHOA CITSU file list | https://www.shoa.cl/php/citsu | Page lists the KMZ names; guessed names return 403 |
| HydroSHEDS | https://data.hydrosheds.org/file/ | Yes |

## SEIA

| What | URL | Automated fetch |
|---|---|---|
| Ley 19.300, consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 | **Intermittent.** HTTP 401 on 2026-12-05 (asked for an API key); **HTTP 200 again on 2026-12-06** with a descriptive User-Agent, and the JSON endpoint `https://nuevo.leychile.cl/servicios/Navegar/get_norma_json?idNorma=<id>` too. If it refuses, read the law on bcn.cl/leychile in a browser (HTML is browser only) |
| Reglamento DS 40/2012, consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 | Intermittent, as above (200 on 2026-12-06) |
| Ley 19.880 (procedimiento administrativo: invalidación, reposición, informes), consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=210676 | Yes on 2026-12-06 (BCN version 2026-10-17) |
| Ley 20.600 (Tribunales Ambientales), consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1041361 | Yes on 2026-12-06 (BCN version 2026-10-17) |
| DS 66/2013 (Reglamento de consulta indígena), consolidated (XML) | https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1059961 | Yes on 2026-12-06 (version 2014-03-04) |
| SEA instructivo on administrative procedures in e-SEIA (May 2025) | https://www.sea.gob.cl/sites/default/files/imce/archivos/2025/05/14/Instructivo%20Procedimientos%20Administrativos%202025.pdf | Yes (PDF, 79 pages; `pdftotext` works) |
| SEA PCPI instructivo (signed 2025-12-24) | https://www.sea.gob.cl/sites/default/files/imce/archivos/2025/12/26/instructivo%20PCPI%20241225.pdf | Yes (PDF, 65 pages) |
| SEA Guía de Participación Ciudadana en el SEIA (2023) | https://www.sea.gob.cl/sites/default/files/imce/archivos/2023/09/14/Resolucion_202399101698_Guia_participacion_ciudadana_SEA.pdf | Yes (PDF, 7 MB) |
| Holiday laws, consolidated (XML): Ley 2.977, 19.668, 19.973, 20.148, 20.215, 20.299, 20.983, 21.357, 21.482 | https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=<number> (Ley 21.482: `idNorma=1181203`) | Intermittent: WebFetch got the text on 2026-12-05/06, with some HTTP 401 that a retry cleared. `seia/holidays.md` |
| Dirección del Trabajo, holidays in force (Ord. N°594/23) | http://www.dt.gob.cl/legislacion/1624/w3-article-126661.html | Yes (2026-12-05) |
| Government holiday API | https://apis.digital.gob.cl/fl/feriados/<year> | No: the host no longer resolves (2026-12-05) |
| SEA process page and diagrams | https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental | Text yes; diagrams are images (`/sites/default/files/imce/2.2.png`, `3.1.png`, `3.1v2.png`): view them in a browser |
| SEA pages (SEIA, PAC, pertinencia, norms, guides, reports, terms) | https://www.sea.gob.cl/ | Yes |
| SEIA project search | https://seia.sea.gob.cl/busqueda/buscarProyecto.php | Browser only (automated fetches got HTTP 500); results come from a POST form |
| Expediente document index (and its PAC tab) | https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=<id> | Browser only; the table loads after clicking "Buscar" (2026-12-05) |
| Expediente deadlines (Plazos) | https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=<id> | Browser (read as text 2026-12-05); automated fetch not tried |
| DIA form XML ("Descargar XML") | https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=<yyyy/mm/dd/uuid> | Yes: `curl` with a browser user agent returned `text/xml` (2026-12-05) |
| Expediente documents (PDFs) | https://seia.sea.gob.cl/archivos/... , https://firma.sea.gob.cl/publicaciones/... | Yes: `curl` with a browser user agent returned the PDF (2026-12-05); blank when opened in Chrome |
| Pertinencias | https://pertinencia.sea.gob.cl/ , https://seia.sea.gob.cl/pertinencia/buscar.php | Not tried |
| SMA and SNIFA (enforcement, open data) | https://portal.sma.gob.cl/ , https://snifa.sma.gob.cl/DatosAbiertos | Yes |
| Tribunales Ambientales | https://tribunalambiental.cl/ , https://www.1ta.cl/ , https://3ta.cl/ | Yes |
| Bill status (reforms) | https://tramitacion.senado.cl , https://www.camara.cl | Senado partial; Cámara refuses (403). Use a browser |

## Reference products

| What | URL | Automated fetch |
|---|---|---|
| Oneleet product docs | https://docs.oneleet.com/ | Yes (2026-12-05) |
| Oneleet OpenAPI specs (main, auditor) | https://api.oneleet.com/api/v1/public/openapi.json , https://api.oneleet.com/api/v1/public/auditor/openapi.json | Yes; large, read in parts |
| Oneleet's own Trust Center | https://security.oneleet.com/ | Browser only (client-rendered; no text without JavaScript) |
| Oneleet marketing site | https://www.oneleet.com/ | Yes |
| G2 reviews, Vendr pricing | https://www.g2.com/products/oneleet , https://www.vendr.com/marketplace/oneleet | No (HTTP 403) |

## Stack

| What | URL |
|---|---|
| uv | https://docs.astral.sh/uv/ |
| FastAPI | https://fastapi.tiangolo.com |
| SQLAlchemy 2 | https://docs.sqlalchemy.org/en/20/ |
| Alembic | https://alembic.sqlalchemy.org |
| typescript-eslint (supported TypeScript range) | https://typescript-eslint.io/users/dependency-versions |
| openapi-typescript / openapi-fetch | https://openapi-ts.dev |
| Vitest | https://vitest.dev |
| TLA+ tools releases | https://github.com/tlaplus/tlaplus/releases |
| Stacked PRs, gh stack | https://docs.github.com/en/pull-requests/get-started/about-stacked-prs , https://docs.github.com/en/pull-requests/reference/stacked-prs-cli-commands |
