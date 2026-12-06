# SEIA seed data

Public data from Chile's Sistema de Evaluación de Impacto Ambiental (SEIA), stored unchanged in
`data/seed/seia/`. It is seed material for the apps' database. It is **not loaded into
PostgreSQL yet**: the models are HIF-27 and the loader comes after them. Decision: ADR-0019.

## Provenance

| | |
|---|---|
| Inventory source | SEA ArcGIS service `https://arcgisv11.sea.gob.cl/server/rest/services/WEBServices/ProyectosSEIA/MapServer` (no token needed) |
| Inventory retrieved | 2026-12-02T23:27:20Z (`proyectos_seia_metadata.json`) |
| Layer catalog retrieved | 2026-12-02T23:28:49Z (`arcgis_services_summary.json`) |
| Licence | Not checked. The data is published by the Servicio de Evaluación Ambiental (SEA) on a public service; no licence file ships with it |
| Size | 13 files, 75,360,834 bytes (about 75 MB, 72 MiB) |

The snapshot ends on 2026-12-02: projects submitted or decided later are missing, and
`En Calificación` rows may have a decision by now. The SEA endpoints have no stable contract.
Do not re-scrape to refresh without a Linear issue; if you do, keep a cache and rate-limit.

## Files

All paths are relative to `data/seed/seia/`. `manifest.json` lists bytes, SHA-256 and record count
of every other file; `uv run python -m scripts.seia_seed_manifest --check` verifies it.

| File | Records | What it is |
|---|---|---|
| `proyectos_seia.csv` | 30,002 | National inventory, one row per project (`ID_EXPEDIENTE`). The file to load into a database. |
| `proyectos_seia.geojson` | 30,002 | Same inventory as Point features, with the original upstream property names. |
| `proyectos_seia_map.geojson` | 30,002 | Reduced copy for a map: short lowercase properties (below). Same ids and points. |
| `proyectos_seia_metadata.json` | 1 object | Retrieval time, source URL, counts per layer, a warning about representative points. |
| `geometrias/proyecto_2147933035_eia_geometrias.geojson` | 342 | Real polygons of one project, Parque Terra Energía Renovable. |
| `arcgis_layers_catalog.csv` | 2,076 | Every layer of the SEIA ArcGIS services, to find more thematic layers. |
| `arcgis_services_summary.json` | 1 object | Per-service description and whether it needs a token. |
| `expedientes/expediente_2147933035_documentos.csv`, `.json` | 126 | Documents of that expedition. |
| `expedientes/expediente_2147933035_timeline.csv`, `.json` | 126 | Normalised events: presentation, admission, ICSARA, addenda, ICE, RCA. |
| `expedientes/expediente_2147933035_archivos.csv` | 125 | Downloadable file links found in those documents. |
| `expedientes/expediente_2147933035_artefactos.json` | 51 | Inspection of the key documents (title, content type, file links). |

### Inventory (`proyectos_seia.csv`)

| Column | Meaning |
|---|---|
| `ID_EXPEDIENTE` | Project identifier and primary key. Unique across the file. Digits only, 2 to 10 of them (7 digits in 11,704 rows); keep it as a string. |
| `OBJECTID` | ArcGIS row number. Not a stable key. |
| `NOMBRE_PROYECTO`, `TITULAR` | Project name and owner. `TITULAR` is empty in 25 rows. |
| `FORMA_PRESENTACION`, `VIA_EVALUACION` | `EIA` (1,594) or `DIA` (28,408). The two columns are equal in this snapshot. |
| `LETRA_TIPOLOGIA`, `NOMBRE_TIPOLOGIA` | Article 10 typology (letter code such as `c.` or `i.4`, and its text). |
| `ID_LISTA_TIPOLOGIA`, `ID_TIPOLOGIA`, `ID_ESTADO`, `ID_DOC_EIA_DIA`, `WORK_ID` | Upstream foreign keys. No lookup table is shipped. |
| `REGION` | Roman-numeral region code (`RM`, `II`, `X`, `XVI`, …) or `Interregional` (744 rows). |
| `COMUNAS` | Communes joined with `-` (no commas), for example `Quillota-Salamanca-Putaendo`. Empty in 2 rows. |
| `ESTADO_EVALUACION` | Evaluation status; ten values, listed below. |
| `FECHA_PRESENTACION`, `FECHA_CALIFICACION`, `FECHA_MODIFICACION` | Raw ESRI timestamps in milliseconds since the Unix epoch. Use the `_ISO` columns instead. |
| `FECHA_PRESENTACION_ISO`, `FECHA_CALIFICACION_ISO`, `FECHA_MODIFICACION_ISO` | `YYYY-MM-DD`. See the date rules below. |
| `INVERSION_US` | Investment in US dollars as a decimal string. Empty in 426 rows; `0.0` in 1,167. |
| `URL_EXPEDIENTE` | Official SEA page of the project. |
| `LON`, `LAT` | Representative point in WGS84 (EPSG:4326). Same values as the GeoJSON point. |
| `X`, `Y`, `NUEVO_X`, `NUEVO_Y`, `MODIFICADO`, `USUARIO` | Upstream editing fields for the representative point. `X`/`Y` hold the original point: whole degrees in 20,603 rows, finer values in the other 9,399. `NUEVO_X`/`NUEVO_Y` hold a corrected point (empty in 621 rows; in 1 row it is in metres, not degrees); `LON`/`LAT` equal it in 29,324 of the 29,381 rows that have one. `MODIFICADO` takes the values 1 to 4 and its meaning is not documented upstream. `USUARIO` holds SEA usernames, apparently of whoever edited the point (empty in 510 rows). Use `LON`/`LAT`. |

Status counts: `Aprobado` 18,774; `Desistido` 4,455; `No Admitido a Tramitación` 4,380;
`Rechazado` 1,265; `No calificado` 681; `Caducado` 188; `En Calificación` 116; `Abandonado` 80;
`Revocado` 39; `Renuncia RCA` 24.

### Map GeoJSON (`proyectos_seia_map.geojson`)

Properties, all strings: `id`, `nombre`, `via`, `region`, `comunas`, `titular`, `tipologia`,
`estado`, `presentacion`, `calificacion`, `inversion_us`, `url`. `id` equals `ID_EXPEDIENTE`;
`presentacion` and `calificacion` are the `_ISO` dates, so `calificacion` is `1900-01-01` in the same
806 rows. The schema is the one a Leaflet map prototype read; keep it if a map consumes this file.

### Project geometries

`geometrias/…geojson` holds Polygon features with the upstream attributes of ArcGIS layers 16 (341
features, the project's parts, works and actions) and 71 (1 feature, the air-quality area of
influence). Both come from the service `Capas_SEIA_EIA`. Join `ID_PROY` to `ID_EXPEDIENTE` (both
strings). Useful attributes: `NOM_PYO` (name of the part), `FASE_PROY` (`Operación` in 335 features,
`Construcción` in 7), `TEMPO`, `AREA_HA`, `SU_M2`, `FORMA_ING` (all `EIA`). `PERI_M`, `NOM_ABRE` and
`TIPOLOGIA` are present but empty in every feature. The layer 71 feature has no `NOM_PYO`; it names
itself in `NOMBRE` and `LOCALIDAD`. Properties starting with `_` (`_service`, `_layer_id`) were
added when the data was extracted; they are not SEA attributes. The catalog names layers 14, 15 and
16 `Puntos`, `Lineas` and `Poligonos` (points, lines, polygons) of the same project parts; this
example has features only in 16 and 71.

### Layer catalog

Columns: `service`, `layer_id`, `name`, `path`, `type`, `geometry_type`, `parent_layer_id`,
`sub_layer_ids`, `default_visibility`, `requires_token`, `query_url`. 611 rows are group layers and
1,465 are feature layers: check `type`, `geometry_type` and `sub_layer_ids` before querying one. Only
`WEBServices/ProyectosSEIA` is open; the `Produccion/*` services need a temporary token. A token is
used in memory only and is never stored, logged or committed.

## Rules for using it

1. **Representative points are not footprints.** Each project has one point. For the real shape
   use the geometry layers, available here for one project only.
2. **Some points look like placeholders.** 483 rows have `LON` and `LAT` at whole-degree values
   (for example `-70.99999999999994, -32.99999999999994`), which is unlikely to be a
   surveyed location. Treat them as unlocated and do not use them for distance or "near me" queries.
3. **Layer 71 is not physical intervention.** An area of influence is an analytical zone.
4. **IDs are strings.** `ID_EXPEDIENTE`, `ID_PROY` and `id` are joined as strings. Do not cast to a
   number or a float in a spreadsheet; short ids exist (`13`, `15`) next to ten-digit ones.
5. **`1900-01-01` means unknown.** `FECHA_CALIFICACION_ISO` has it in 806 rows (raw
   `-2208988800000`); load it as NULL. The other two date columns never carry it.
   `FECHA_MODIFICACION_ISO` is empty in 437 rows.
6. **Prefer the `_ISO` dates** over the raw millisecond columns.
7. **Use the CSV to load a database** and the GeoJSON when a geometry is needed. Do not paste a
   whole file into a prompt; read schemas and a few rows with a script.
8. **Do not edit the files.** Derived outputs go elsewhere. A refresh replaces the whole snapshot,
   the manifest and the counts in `tests/seed/test_seia_seed.py` in one PR.

## What is in the files about people

The rows describe public SEIA records. `TITULAR` holds the owner's name as registered, a
company or a person as registered with the SEA. `USUARIO` holds SEA staff usernames. `expedientes/` lists
document titles and the sender and recipient named in the public expedition index, and the URLs of
the files; it contains no document text. The team decided to keep these fields (HIF-26). Do not copy
the downloaded documents themselves into this repository: ADR-0014 keeps those in the private
submodule.

## Checks

`tests/seed/test_seia_seed.py` runs in `make check` without a database. It asserts the counts above,
unique ids, id parity across the CSV and both GeoJSONs, string ids, the map schema, the 806
sentinel dates in both encodings, the geometry-to-inventory join, the catalog counts, the
expedition example, the manifest checksums, and that no token or local path is in the seed.
