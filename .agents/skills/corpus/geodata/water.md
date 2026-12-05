# Watersheds and water
- Sources: https://dga.mop.gob.cl/mapoteca-digital/, https://dga.mop.gob.cl/derechos-de-agua/derechos-registrados/, https://rest-sit.mop.gob.cl/arcgis/rest/services/DGA, https://ideserver.sma.gob.cl/arcgis/rest/services/IDE, https://lineasdebasepublicas.mma.gob.cl/datos_abiertos/, https://doi.pangaea.de/10.1594/PANGAEA.894885, https://zenodo.org/records/7529682, https://snia.mop.gob.cl/BNAConsultas/reportes, https://mghydro.com/app/getwshed (Global Watersheds), https://data.hydrosheds.org/file/ (HydroBASINS, HydroRIVERS), https://services5.arcgis.com/ZicBg54zi1LBnun7/arcgis/rest/services (WWF Microcuencas 2023)
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. Downloads and queries marked *tested*
worked from a script that day.

## Traps first

- **The coordinate systems differ.**
  - BNA basins: geographic SIRGAS-Chile.
  - Mapoteca layers from 2026: WGS84 UTM 19S, even for areas in zone 18.
  - MOP REST: EPSG:5360 or 4674.
  - SMA mirror: EPSG:4326.
- **The REST scarcity layer stops in 2023.** It is titled "Decretos de Escasez Vigentes", but
  its newest update is 2023-04-21. Use the September 2026 Mapoteca zip instead, and filter on
  `VIGENTE` and the expiry date.
- **Water-rights coordinates mix datums.** In the Región Metropolitana file:

  | Datum | Rows |
  |---|---|
  | PSAD56 | 4,309 |
  | SAD69 | 473 |
  | WGS84 | 2,857 |
  | No coordinates | about 4,000 |

  Plotting every row as WGS84 shifts the PSAD56 points by about 200 to 300 m.
- **The basins are coarse.** The BNA delineation dates from 1978 and was digitised around
  2000, so it is too rough at urban scale.
- **The DGA site is awkward to script.**
  - A HEAD request on a zip returns a 2.5 KB stub, so check files with GET.
  - Downloads run at about 150 KB/s. Set the timeout above 300 s, or the 42 MB and glacier
    files are cut off without an error.
  - `snia.mop.gob.cl` returns 403 to curl's default User-Agent; an honest, descriptive
    one works (see the README).
- **The MOP REST server is slow and unreliable.**
  - 627 features took 25 s.
  - It occasionally returns HTTP 500; retry the request.
  - It has no `f=geojson`, and returns at most 1,000 records per request.
- **One MMA endpoint is down and one misleads.** The MMA ArcGIS server (`arcgis.mma.gob.cl`)
  returned 503. The root `ide.mma.gob.cl/geoserver/wfs` serves only demo layers; the per-workspace URLs work
  ([environment-seia.md](environment-seia.md)).

## DGA Mapoteca digital: bulk shapefiles (best single source)

Landing page: https://dga.mop.gob.cl/mapoteca-digital/. Files follow the pattern
`https://dga.mop.gob.cl/uploads/sites/13/2024/07/<NAME>.zip`: on 2026-12-05 every Mapoteca link,
including the zips with 2026 data, sat under `2024/07/` (the folder is the upload slot, not the
data date). Take the links from the page rather than building them. The metadata inside each zip
states the use limitation "Sin Limitaciones, Información de uso libre al Interior y Exterior
del MOP" (free use, no restrictions); this was read in the Cuencas_BNA and Acuiferos_SHAC zips.

| Asset | File | CRS | Size | Date | Tested |
|---|---|---|---|---|---|
| Cuencas BNA | `Cuencas_BNA-1.zip` | SIRGAS-Chile, geographic | 2.9 MB | 2024-11-21 | yes |
| Subcuencas BNA | `SubCuencas_BNA-1.zip` | SIRGAS-Chile | 3.8 MB | 2024-11-21 | yes |
| **Subsubcuencas BNA** (fields `COD_CUEN`, `COD_SUBC`, `COD_SSUBC`, `NOM_SSUBC`) | `SubSubCuencas_BNA-1.zip` | SIRGAS-Chile | 5.2 MB | 2024-11-21 | yes |
| Acuíferos (SHAC) | `Acuiferos_SHAC-2.zip` | UTM 19S | 10.4 MB | 2026-09-11 | yes |
| Áreas de restricción and zonas de prohibición | `Areas_de_Restriccion_Zonas_de_Prohibicion-2.zip` | UTM 19S | 3.0 MB | 2026-09-11 | yes |
| Decretos de escasez hídrica | `Decretos_de_Escasez_Hidrica-2.zip` | — | 42.8 MB | 2026-09-11 | yes (about 5 min) |
| National hydrometric network (stations) | `Red_Hidrometrica_Nacional-1.zip` | — | 0.9 MB | 2026-05-15 | yes |
| Hydrogeological map | `Mapa_Hidrogeologico.zip` | — | ? | 2024-12-02 | yes |
| Public glacier inventory 2022 | `Inventario-Publico-de-Glaciares-2022-v2.zip` | — | more than 20 MB | ? | not opened |

The page also lists these, not tested: declaraciones de agotamiento, reserva de caudales,
protected aquifers and vegas, lakes, reservoirs, juntas de vigilancia, water balance
1987/2020, water-quality index, snow cover 2024/2025, and maximum daily precipitation.

## Water rights (Catastro Público de Aguas)

- Excel files per region, plus a national consolidated file, updated monthly:
  `https://dga.mop.gob.cl/uploads/sites/13/2026/11/Derechos_Concedidos_<I…XVI>_Region.xls`
  and `.../2026/11/DerechosConcedidos.xlsx`.
- The Región Metropolitana file (`XIII`) was *tested*: 12.9 MB, 11,875 rows, 68 columns.
- Columns include Uso, Naturaleza (surface or groundwater), Caudal, Cuenca, and UTM
  Norte/Este with their Huso and Datum. **The files have no geometry**, only coordinates.
- Only Tarapacá has a live map layer: `.../rest/services/DGA/DERECHOS_DGA_RTARAPACA/MapServer`.

## Live REST layers

**MOP DGA services.** Query `https://rest-sit.mop.gob.cl/arcgis/rest/services/DGA/<name>/MapServer/0/query`.

| Service | Features | Notes |
|---|---|---|
| Decretos_Escasez_Hidrica | 627 | Stale (2023) |
| Areas_de_Restriccion_y_Zonas_de_Prohibicion | 740 | Fields `COD_SHAC`, `TIPO_LIMIT`, `RES_DGA` |
| Red_Hidrometrica | 5,084 | Field `COD_BNA`. Includes 786 fluviometric, 1,042 meteorological and 2,053 water-quality stations |
| Acuiferos_Protegidos | 216 | |
| Declaracion_de_Agotamiento | 15 | |

**SMA IDE mirror.** `https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/`. Faster than
MOP, EPSG:4326, JSON only, 1,000 records per page.

| Service | Layer | Contents | Features |
|---|---|---|---|
| `Recursos_hidricos_glaciares/MapServer` | 2 | DGA drainage network | 150,603 |
| | 4 | Glaciers (IPG2022) | 26,169 |
| | 5 | Lakes | not counted |
| | 6 | Aquifers | not counted |
| | 8 | Subsubcuencas | 1,672 |
| | 9 | Subcuencas | not counted |
| | 10 | Cuencas | 136 |
| `Areas_proteccion_oficial2/MapServer` | 30 | Urban wetlands (`PROCESO` = M for a municipal declaration) | 109 |

**Urban wetlands, three sources, three counts (2026-12-05):** MMA GeoServer
`Aguas_continentales:humedales_urbanos_declarados` has **137** (WFS `resultType=hits`, re-checked);
SMA layer 30 has 109; the MMA open-data GeoJSON has 107. Use the MMA WFS layer: it is the
largest and comes from the ministry that declares them.
| `Biodiversidad2/MapServer` | 2 | MMA wetland inventory | 114,669 |

## Other water sources

| Asset | Format / licence | URL | Notes |
|---|---|---|---|
| Urban wetlands (Ley 21.202), MMA | GeoJSON (CRS84) or SHP; CC0 | `https://lineasdebasepublicas.mma.gob.cl/datos_abiertos/dataset/6f95dcf8-51fd-474c-b34e-79521e50a4cf/resource/cd03641d-ef56-4ab2-876e-4c19b1ebbcf1/download/humedales-urbanos_geojson.zip` | 107 features, file from 2024-07. *Tested* |
| CAMELS-CL (516 basins) | Text tables and a boundary shapefile; CC-BY-4.0 | PANGAEA DOI in Sources | Basin attributes: 178 KB. Published 2018 |
| CR2MET v2.5 (daily, 0.05°, 1960-2021) | NetCDF; CC-BY-4.0 | Zenodo record in Sources | 2.5 GB and 6.8 GB: skip for a hackathon |
| DGA real-time hydrometeorology and water quality | HTML forms; no API | SNIA URL in Sources | Link to it; do not scrape |

## Finer basins than BNA

The DGA has nothing newer than BNA: the Mapoteca adds only `Cuencas_DARH*.zip`, and no
official microcuencas were found (rechecked 2026-12-05).

| Option | Endpoint | Notes |
|---|---|---|
| **Watershed of any point** (Global Watersheds, mghydro) | `https://mghydro.com/app/getwshed?task=watershed&lat=<lat>&lng=<lon>&precision=high&simplify=true&polygon=true` | Returns gzip JSON with `watershed` (a GeoJSON polygon), `rivers` and `outlet`. Built on MERIT-Hydro. *Tested*: a point near Viña del Mar snapped to the Marga Marga outlet, about 400 km². This is the endpoint the web app calls, with no published API page or rate limit. Cite "Heberger 2022, Global Watersheds", call it sparingly, or self-host `github.com/mheberger/delineator`. Second-hand |
| HydroBASINS levels 1-12 (South America) | `https://data.hydrosheds.org/file/hydrobasins/standard/hybas_sa_lev12_v1c.zip`; rivers in `https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_sa_shp.zip` | SHP, WGS84, built from 15-arc-second data. Free for scientific, educational and commercial use, with attribution. Level 12 is still coarse at street scale |
| CAMELS-CL catchments | PANGAEA (see below) | 516 gauged catchments |
| WWF Microcuencas 2023 | `services5.arcgis.com/ZicBg54zi1LBnun7/…/Microcuencas_WWF_2023/FeatureServer/0` | 3,203 polygons, Los Ríos area only. Unverified |

## Recommended for a 24-hour build

1. **Name the basin.** Load SubSubCuencas BNA once, and use it to find the basin for any point.
2. **Water scarcity and aquifer restrictions.** Use the September 2026 Mapoteca zips,
   reprojected and cached. Do not query MOP REST at request time.
3. **Wetlands.** Use the MMA WFS layer (137); SMA layer 30 (109) only as a fallback.
4. **Stations.** Use `Red_Hidrometrica`, and link each station to SNIA.
5. **Water rights, only if time remains.** The header is on the file's
   7th row, and the `Datum` column holds years: `1984` (WGS84), `1956` (PSAD56), `1969`
   (SAD69), or blank. Plot only `1984` rows, or convert the others first.
