# Urban planning, services and mobility
- Sources: https://geoide.minvu.cl/server/rest/services/IPT, https://geoide.minvu.cl/server/rest/services/Catastros, https://services3.arcgis.com/cTnMkBRk4HWkUCRo/ArcGIS/rest/services, https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=13560, https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=8201, https://www.ine.gob.cl/estadisticas-por-tema/industria-energia-y-construccion/permisos-de-edificacion, https://datos.gob.cl/, https://datosabiertos.mineduc.cl/, https://www.dtpm.cl/index.php/gtfs-vigente, https://rest-sit.mop.gob.cl/arcgis/rest/services/VIALIDAD
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. A PRMS point query was run again
afterwards to confirm it.

## Traps first

- **PRC layers hold uses and zone names only.** They do not carry constructibility, height,
  density or land-occupancy figures. Those are in each plan's ordinance PDF, and the UI should
  say so.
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

Legal text for citations, as LeyChile XML (fetchable):

- LGUC (DFL 458): `idNorma=13560`, 496 KB.
- OGUC (DS 47): `idNorma=8201`, 5.1 MB.

## Neighbourhood: housing, services and indicators

| Asset | Publisher | URL | Notes |
|---|---|---|---|
| Catastro de campamentos (2011, 2019, 2022, 2024, **2026**: 1,345 polygons) | MINVU | `https://geoide.minvu.cl/server/rest/services/Catastros/Catastros_campamentos/FeatureServer` | Fields include folio, name, region, commune, households. *Tested* |
| Parks, green areas, social housing, Unidades Vecinales | MINVU | `https://geoide.minvu.cl/server/rest/services/Catastros?f=json`; `Informacion_Externa/Unidades_Vecinales_con_RSH` | *Tested* |
| RM equipment, bike lanes, Ramón fault | MINVU ArcGIS Online | `Equipamiento_Región_Mtropolitana_10_01`, `CICLOVIAS_RM_SECTRA_MTT` (512), `falla_de_ramon` in the services3 org (Sources) | Working copies, not authoritative |
| **Health facilities** | MINSAL via datos.gob.cl | `https://datos.gob.cl/dataset/3bf4cf7c-f638-4735-9a01-f65faae4beca/resource/2c44d782-3365-44e3-aefb-2c8b8363a1bc/download/establecimientos_20261201.csv` | Lat/lon, `;` separator, CC0, dated 2026-12-01. *Tested* |
| **Schools** (directory 2026) | MINEDUC | `https://datosabiertos.mineduc.cl/wp-content/uploads/2026/12/Directorio-EE-oficial-2026.rar` | **RAR** (needs `unar` or `7z`). The lat/lon columns were not opened to check |
| SIEDU (over 90 urban indicators, about 117 communes) | INE / CNDU | Matrix `https://geodatos.ine.cl/Geografia_APPS/Publico/matriz_siedu_publicacion.xlsm` (516 KB). The 5th-round cartography zip (42 MB) is on ine.gob.cl | XLSM modified 2026-09-21 |
| Building permits | INE | Monthly statistics by commune (Excel). A georeferenced viewer exists, but its FeatureServer was not found | Statistics through Aug 2026 |
| ICVU 2025 (99 communes) | CChC / PUC | PDF only (estudiosurbanos.uc.cl) | Use it for quoted figures |
| CChC's own data, Revi | CChC | No public dataset found | — |
| datos.gob.cl | Gobierno | CKAN API: `https://datos.gob.cl/api/3/action/package_search?q=...` | "plan regulador" returns 67 datasets, mostly stale. Default licence CC0 |

## Mobility

| Asset | URL | Notes |
|---|---|---|
| **DTPM GTFS, Santiago** | `https://www.dtpm.cl/descargas/gtfs/GTFS_20261114_v2.zip` (12.8 MB) | Red buses, valid from 2026-11-14. Whether Metro is included was not checked. *Tested* |
| MOP Vialidad | `https://rest-sit.mop.gob.cl/arcgis/rest/services/VIALIDAD?f=json` | `Red_Vial_Chile`, `Catastro_Vial`, `Plan_Nacional_de_Censos` (traffic counts), `Puentes`. *Tested* |
| Other cities' GTFS | — | No public feed found |
| EOD Santiago 2012 (SECTRA) | — | The old URL returns 404 |
