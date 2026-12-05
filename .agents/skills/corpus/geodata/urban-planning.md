# Urban planning, services and mobility
- Sources: https://portalipt.minvu.cl (and its API https://portalipt-api.minvu.cl/instrumentos), https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1115067 (Ley 21.078), https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/CRF_PE_v2/FeatureServer, https://files.mobilitydatabase.org/feeds_v2.csv, https://instrumentosdeplanificacion.minvu.cl/files/maps/ (ordinance PDFs), https://services6.arcgis.com/QoM3UgCxXDQaDkj4/arcgis/rest/services (Lo Barnechea SIT), https://services1.arcgis.com/KQ7HRW2CHzmCJw0g/arcgis/rest/services (Constitución), Circular DDU 539 (MINVU, March 2026; no stable URL recorded), https://geoide.minvu.cl/server/rest/services/IPT, https://geoide.minvu.cl/server/rest/services/Catastros, https://services3.arcgis.com/cTnMkBRk4HWkUCRo/ArcGIS/rest/services, https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=13560, https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=8201, https://www.ine.gob.cl/estadisticas-por-tema/industria-energia-y-construccion/permisos-de-edificacion, https://datos.gob.cl/, https://datosabiertos.mineduc.cl/, https://www.dtpm.cl/index.php/gtfs-vigente, https://rest-sit.mop.gob.cl/arcgis/rest/services/VIALIDAD
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. A PRMS point query was run again
afterwards to confirm it.

## Traps first

- **There is no national dataset of building norms**: coeficiente de constructibilidad,
  ocupación de suelo, altura máxima, densidad, subdivisión predial mínima, rasantes,
  antejardín.
  - The law does not require one. Ley 21.078, art. 28 septies, requires only that the ordinance
    be published as a document, with no format or schema.
  - MINVU's digital standard, the "Patrón Nacional de IPT", is not published yet. Circular DDU
    539 (March 2026), §5.7, says layers must follow it "una vez que este se encuentre publicado".
  - Most PRC layers hold only uses and zone names. See "Building norms" below for the few
    communes that have structured norms, and for the PDF route everywhere else.
- **PRC layers are an interpretation of the official plan, and can be old.** For example, the
  Las Condes plan was published (`P_DO`) in 1994. Show `P_DO` and a disclaimer.
  Coverage of all 52 communes of the Región Metropolitana was not confirmed.
- **`PRC_RM_*` and the campamentos FeatureServers accept anonymous Create, Update and
  Delete.** Send only GET queries.
- **Mixed CRS.** PRMS and PRC are EPSG:32719; the other layers are 3857. Always pass
  `inSR=4326&outSR=4326`. Each request returns at most 2,000 records.
- **SII cartography (lots, roles, avalúos) is not open data.** Access is granted by resolution
  to public bodies only. There is no public API: do not scrape it.
- **Prefer GeoIDE as the source of truth.** MINVU's ArcGIS Online org (1,344 services) holds
  many ad-hoc working copies; use the GeoIDE `IPT` and `Catastros` services instead.

## Zoning: "what can be built here"

MINVU GeoIDE `IPT`: `https://geoide.minvu.cl/server/rest/services/IPT?f=json`

| Service | What |
|---|---|
| `PRMS` | Layers: 0 `PRMS_Resguardo_Linea`, 1 `PRMS_Resguardo_Poligono`, 2 `PRMS_Riesgo_Quebradas`, 3 `PRMS_Riesgo`, 4 `PRMS_Rural`, 5 `PRMS_USO_Suelo`, 6 `PRMS_LU` (re-read 2026-12-05). Fields include `NORMA` (article text) and `URL` (link to the decree) |
| `PRC_RM_Norte` (34 layers), `PRC_RM_Sur` (28), plus one service for each other region | One layer per commune. Fields: `ZONA`, `UPERM` (permitted uses), `UPROH` (prohibited uses), `NOM`, `P_DO` (publication date), `N_DOC`, `T_DO`, `OBS` |
| `PRI_*`, `PRDU_*`, `PREMVAL`, `PRMC` | Intercommunal plans |
| `Limites_Urbanos` | Legal urban limits |
| `IPT_AREA_RIESGO` | Risk areas declared in PRC and PRI |
| `Patrimonio`, `Áreas_verdes_IPT` | Heritage and green areas in the plans |

*Tested* point query. The PRMS zone answered and the Las Condes PRC returned zone
`UC2/EAa+cm` with its permitted and prohibited uses. The PRMS WMS GetCapabilities returns 200.

```
https://geoide.minvu.cl/server/rest/services/IPT/PRMS/FeatureServer/5/query
  ?geometry=-70.575,-33.41&geometryType=esriGeometryPoint&inSR=4326
  &spatialRel=esriSpatialRelIntersects&outFields=*&returnGeometry=false&f=json
```

## Building norms: where a script can get them

**Structured norms exist for five communes**, plus density in two intercommunal plans (ArcGIS point query, tested 2026-12-05).

| Commune or plan | Endpoint | Fields |
|---|---|---|
| Lo Barnechea (municipal SIT): the richest schema | `https://services6.arcgis.com/QoM3UgCxXDQaDkj4/arcgis/rest/services/ZONIFICACIÓN_Y_NORMAS_URBANÍSTICAS/FeatureServer/0` (2,130 polygons) | `COEF_CONS`, `COEF_OCU`, `SUP_P_MIN`, `ALT_MAX_M`, `DENS_MAX`, `ANTJ`, `RAS`, `DIST`, `ADOS`, `ESTAC`. Values are strings with a decimal comma ("0,5"). `N_IPT` reads "Actualización PRC": check that this is the plan in force |
| Lo Barnechea, Puerto Varas, El Quisco, Nueva Imperial (GeoIDE) | `IPT/PRC_RM_Norte/FeatureServer/13`, `IPT/PRC_Los_Lagos/…/13`, `IPT/PRC_Valparaíso/…/56`, `IPT/PRC_Araucania/…/16` | `SDPM`, `COS`, `CC`, `AMAXED`, `DEN`, `RAS`, `ANTJ`, `DIST`, `AGRU`, plus `OBS_*` notes. Example, Puerto Varas zone ZE2: SDPM 2500, COS 0.75, CC 3.75, AMAXED 17.5 |
| Rural and intercommunal plans | `IPT/PRI_Valparaiso/…/7` (`DENMAX_1`), `IPT/PRI_Araucanía` 0-2 (`DENSPROM`, `DENSMAX`) | Density only |
| Constitución (municipal) | `services1.arcgis.com/KQ7HRW2CHzmCJw0g/…/Plan_Regulador_Comunal_Vigente/FeatureServer/0` | Free text per use (second-hand) |

The other ~410 PRC layers on GeoIDE (563 layers in 38 services) carry only `ZONA`, `UPERM`
and `UPROH`. The Observatorio de Ciudades UC PRC services (Providencia, Las Condes, Santiago,
Vitacura and others) also hold zoning and uses only.

**Every other commune: get the ordinance PDF from Portal IPT.**

1. Point-query GeoIDE PRC to get the commune (`COM`) and the zone (`ZONA`).
2. Find the commune's PRC in force through the **Portal IPT API**. It is undocumented, and was
   read from the site's own configuration:
   `https://portalipt-api.minvu.cl/instrumentos?paginated=true&page=1&perPage=100&tipo=PRC&estado=Vigente`.
   - It returns `{meta, data}` with 1,471 PRC records in force. Each record has `denominacion`,
     `comunas` (an array of CUT codes), `fechaInicioVigencia` and
     `documentos[] {url, tipo: Ordenanza | Decreto | Plano | …}`.
   - An unfiltered call returns 504, and the `comuna=` filter returns nothing. Page by `tipo`
     and filter `comunas` yourself.
   - `/regiones` and `/comunas` also work.
3. Download the `Ordenanza` PDF from `https://instrumentosdeplanificacion.minvu.cl/files/maps/<id>/…pdf`
   and extract the zone's norm table with an LLM or a table parser. Cache the result per
   (commune, zone).

Expect scanned PDFs, amendments spread across several decrees, and norms that differ by use
within a zone. For a demo, pre-extract the target communes by hand.

**Dead ends:**

- The PRMS `URL` field points to `observatoriourbano.cl/Ipt/…`, which returns 403.
  `observatoriourbano.minvu.cl` now redirects to `centrodeestudios.minvu.gob.cl`.
- The Certificado de Informaciones Previas (CIP) on DOM en Línea requires ClaveÚnica and is a
  request procedure: there is no API and no public lookup.
- No open-source project was found that extracts norms from ordinances.

Legal text for citations, as LeyChile XML (fetchable). Ley 21.078 is `idNorma=1115067`.

- LGUC (DFL 458): `idNorma=13560`, 496 KB.
- OGUC (DS 47): `idNorma=8201`, 5.1 MB.

## Neighbourhood: housing, services and indicators

| Asset | Publisher | URL | Notes |
|---|---|---|---|
| Catastro de campamentos (2011, 2019, 2022, 2024, **2026**: 1,345 polygons) | MINVU | `https://geoide.minvu.cl/server/rest/services/Catastros/Catastros_campamentos/FeatureServer` | Fields include folio, name, region, commune, households. *Tested* |
| Parks, green areas, social housing, Unidades Vecinales | MINVU | `https://geoide.minvu.cl/server/rest/services/Catastros?f=json`; `Informacion_Externa/Unidades_Vecinales_con_RSH` | *Tested* |
| RM equipment, bike lanes, Ramón fault | MINVU ArcGIS Online | `Equipamiento_Región_Mtropolitana_10_01`, `CICLOVIAS_RM_SECTRA_MTT` (512), `falla_de_ramon` in the services3 org (Sources) | Working copies, not authoritative |
| **Health facilities** | MINSAL via datos.gob.cl | `https://datos.gob.cl/dataset/3bf4cf7c-f638-4735-9a01-f65faae4beca/resource/2c44d782-3365-44e3-aefb-2c8b8363a1bc/download/establecimientos_20261201.csv` | Lat/lon, `;` separator, CC0, dated 2026-12-01. *Tested* |
| **Schools** (directory 2026) | MINEDUC | `https://datosabiertos.mineduc.cl/wp-content/uploads/2026/12/Directorio-EE-oficial-2026.rar` | RAR v5; macOS `/usr/bin/bsdtar -xf` extracts it. Inside: a CSV (UTF-8 with BOM, `;` separator, **decimal comma**) with 16,831 rows and 59 columns (`RBD`, `NOM_RBD`, `COD_COM_RBD`, `ESTADO_ESTAB`, `MAT_TOTAL`, `RURAL_RBD`), plus a PDF codebook. `LATITUD` and `LONGITUD` are space-padded and filled in 13,692 rows. A few rows have lat/lon swapped: validate against Chile's bounding box. *Tested* |
| SIEDU (over 90 urban indicators, about 117 communes) | INE / CNDU | Matrix `https://geodatos.ine.cl/Geografia_APPS/Publico/matriz_siedu_publicacion.xlsm` (516 KB). The 5th-round cartography zip (42 MB) is on ine.gob.cl | XLSM modified 2026-09-21 |
| **Building permits and final reception certificates, georeferenced** | INE | `https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/CRF_PE_v2/FeatureServer` | Layer 1 `PE_NACIONAL`: 168,507 permit points from 2010 to the first half of 2026 (`COD_COMUNA`, `AÑO`, `NUM_PISOS`, `USO_DESTINO`, `SUPERFICIE`, `CANTIDAD_UNIDAD`, `PRECISION_`). Layer 2 `CRF_NACIONAL`: 18,800 polygons. These show what was built, not what the norms allow. *Tested* (117 permits of 5 or more storeys in Providencia) |
| ICVU 2025 (99 communes) | CChC / PUC | PDF only (estudiosurbanos.uc.cl) | Use it for quoted figures |
| CChC's own data, Revi | CChC | No public dataset found | — |
| datos.gob.cl | Gobierno | CKAN API: `https://datos.gob.cl/api/3/action/package_search?q=...` | "plan regulador" returns 67 datasets, mostly stale. CC0 is the default in the rule, but per-dataset labels vary and are mostly cc-nc: see [tooling.md](tooling.md) |

## Mobility

| Asset | URL | Notes |
|---|---|---|
| **DTPM GTFS, Santiago** | `https://www.dtpm.cl/descargas/gtfs/GTFS_20261114_v2.zip` (12.8 MB) | Red buses, valid from 2026-11-14. Whether Metro is included was not checked. *Tested* |
| MOP Vialidad | `https://rest-sit.mop.gob.cl/arcgis/rest/services/VIALIDAD?f=json` | `Red_Vial_Chile`, `Catastro_Vial`, `Plan_Nacional_de_Censos` (traffic counts), `Puentes`. *Tested* |
| Other cities' GTFS | Mobility Database (`files.mobilitydatabase.org/feeds_v2.csv`) | Only 2016 feeds (Temuco, Talca, Rancagua, Coquimbo), and their datos.gob.cl URLs return 404. Transit.land needs a key. **There is no usable official GTFS outside Santiago**; use OSM (ODbL) if needed |
| EOD Santiago 2012 (SECTRA) | — | The old URL returns 404 |
