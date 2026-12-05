# Hazards, elevation and imagery
- Sources: https://services5.arcgis.com/i7S5PSnIJAUcWvSE/arcgis/rest/services, https://www.visorchilepreparado.cl/, https://services3.arcgis.com/cTnMkBRk4HWkUCRo/ArcGIS/rest/services, https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services (SERNAGEOMIN ArcGIS Online), https://geoide.minvu.cl/server/rest/services/IPT, https://www.shoa.cl/php/citsu, https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations/?code=EMSR715, https://mapping.emergency.copernicus.eu/activations/api/activations/, https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-GLOFAS/flood_hazard/, https://doi.pangaea.de/10.1594/PANGAEA.941127, https://firms.modaps.eosdis.nasa.gov/, https://planetarycomputer.microsoft.com/api/stac/v1, https://earth-search.aws.element84.com/v1
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05, in two passes. The second pass targeted the
gaps left by the first.

## Traps first

- **SERNAGEOMIN's own servers do not answer.** `sdngsig.sernageomin.cl` times out, and the
  portalgeo hosts refuse connections. That includes the volcanic-hazard MapServers. Use
  **SERNAGEOMIN's ArcGIS Online org** instead (216 services), listed below.
- **The SENAPRED services' owner is inferred.** The ArcGIS org (`i7S5PSnIJAUcWvSE`) was found
  through the Visor Chile Preparado web map, not through a SENAPRED page. Cite it as
  "SENAPRED (Visor Chile Preparado)".
- **Some SENAPRED layers are not official.** `amenaza_desborde_caudal_dga` (Magallanes) labels
  itself "REFERENCIAL — no oficial DGA". Do not present it as official.
- **SHOA tsunami charts (CITSU): take the file names from the page.**
  - `https://www.shoa.cl/php/citsu` lists 78 KMZ links and 87 PDFs. It refuses scripts, even
    honest ones (403), so a person reads it in a browser; the KMZ files themselves download fine.
  - Names follow patterns like `CITSU_Arica_4a_Ed_2021.kmz` and `citsu_valparaiso_vinna.kmz`,
    and some files sit under a different folder. Guessed names return 403.
  - MINVU already serves them as vectors, so prefer its layer (below).
- **No national flood-zone layer exists**, and no open street-scale model of rain flooding
  exists for Chilean cities.
  - Use the IPT risk areas.
  - The JRC river-flood rasters cover rivers only, at about 90 m.
- **No CONAF burnt-area polygons are published**, only ignition points. Use the Copernicus EMS
  or SERNAGEOMIN polygons below.

## Hazard layers

| Hazard | Endpoint | Tested |
|---|---|---|
| **Tsunami inundation, from SHOA CITSU** | MINVU `https://services3.arcgis.com/cTnMkBRk4HWkUCRo/arcgis/rest/services/Amenaza_Tsunami/FeatureServer/3`. 3,374 polygons in 47 places, with an `inundacion` depth-class field. GeoJSON works | yes |
| Tsunami 2024 (area to evacuate, routes, meeting points, 30 m contour) | SENAPRED `…/Amenaza_por_Tsunami_2024/FeatureServer/3` (354 polygons; up to 24,000 records per request) | yes |
| CITSU originals | KMZ files from the SHOA page, e.g. `https://shoabucket.s3.amazonaws.com/shoa.cl/shoa-cl/descargas/citsu/kmz/CITSU_Arica_4a_Ed_2021.kmz` | yes (3 files) |
| **Volcanic hazard** | MINVU `…/cTnMkBRk4HWkUCRo/…/AMENAZA_VOLCANICA` (46 volcanoes); SENAPRED `…/AMENAZA_VOLCÁNICA_2024/FeatureServer/2`; SERNAGEOMIN AGOL `Ranking_Volcanes_2023_v2` | MINVU yes |
| Wildfire threat 2024 | SENAPRED `…/Amenaza_por_Incendio_Forestal_2024/FeatureServer/0` | metadata only |
| **Landslides** | SERNAGEOMIN AGOL `REMOCIONES_EN_MASA_SNGM_2005_IR_05_29` (59,891 polygons with a `Peligro` field, EPSG:32719); also `Peligro_Geológico_Shape` and the Coquimbo hazard map | yes |
| **Risk areas in planning instruments** (flood, landslide and others as declared) | GeoIDE `IPT/IPT_AREA_RIESGO`; PRMS layers 2 (`PRMS_Riesgo_Quebradas`) and 3 (`PRMS_Riesgo`); MINVU AGOL `Riesgos_IPT` (PRC layer: 4,624 polygons), `Amaenazas_Comunas_AUC` (hazard flags per commune) | yes |
| River flood depth (JRC/GloFAS v2.1.2) | `https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/CEMS-GLOFAS/flood_hazard/RP100/ID62_S30_W80_RP100_depth.tif` (central Chile; other return periods RP10 to RP500). GeoTIFF of depth in metres, CC-BY-4.0 | yes |
| **Burnt area, Valparaíso, Feb 2024** | Copernicus EMS EMSR715: `https://rapidmapping.emergency.copernicus.eu/backend/EMSR715/AOI01/DEL_PRODUCT/EMSR715_AOI01_DEL_PRODUCT_v2.zip` (12.9 MB, `observedEventA` as SHP or JSON); SERNAGEOMIN AGOL `Área_quemada___Landsat_9___05Feb2024/FeatureServer/0` (38 polygons) | yes |
| Other EMS activations in Chile | EMSR859 (Biobío/Ñuble, Jan 2026), EMSR647 (2023 fires), EMSR195 (2017 fires), EMSN188, EMSN053 (flood risk in southern Chile, 2018), EMSN037 (multi-hazard, 3 cities); listed by the activations API in Sources | metadata only |
| Historical fire scars 1985-2018 (CR2 FireScar) | PANGAEA, CC-BY-4.0. The regional zips are 7 to 12 GB | metadata only |
| Active fires (NASA FIRMS) | `https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_South_America_24h.csv`. No key needed for these files; the area API needs a key | yes |
| Ramón fault | MINVU AGOL `falla_de_ramon` | yes |
| Geology 1:1,000,000 | Third-party copy, `services2.arcgis.com/cRH3tEMPESJz6DMX/…/Geología_SERNAGEOMIN/FeatureServer/0` (18,935 polygons; 2017) | yes |
| Climate risk by commune | ARClim API ([environment-seia.md](environment-seia.md)) | yes |

## Elevation and imagery

| Asset | How | Notes |
|---|---|---|
| **Copernicus DEM 30 m** (easiest) | Public COGs on AWS, e.g. `s3://copernicus-dem-30m/Copernicus_DSM_COG_10_S34_00_W071_00_DEM/...tif`; search through the Element84 Earth Search STAC | No signing needed. *Tested* |
| Sentinel-2 L2A | Microsoft Planetary Computer STAC. Searching needs no key; downloading assets needs `planetary_computer.sign` | Latest scene over Santiago: 2026-12-03, 31% cloud. *Tested* |
| MODIS burned area (MCD64A1), Google Earth Engine | Need an account | Skip for the hackathon |
| Planet NICFI | Covers the tropics only; most of Chile is outside (unverified) | Skip |
