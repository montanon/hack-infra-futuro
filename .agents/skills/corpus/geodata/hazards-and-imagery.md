# Hazards, elevation and imagery
- Sources: https://services5.arcgis.com/i7S5PSnIJAUcWvSE/arcgis/rest/services, https://www.visorchilepreparado.cl/, https://services3.arcgis.com/cTnMkBRk4HWkUCRo/ArcGIS/rest/services, https://geoide.minvu.cl/server/rest/services/IPT, https://www.geoportal.cl/geoportal/catalog/35954, https://planetarycomputer.microsoft.com/api/stac/v1, https://earth-search.aws.element84.com/v1
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05.

## Traps first

- **The SENAPRED services' owner is inferred.** The ArcGIS org (`i7S5PSnIJAUcWvSE`, 338
  services) was reached through the Visor Chile Preparado web map, not through a SENAPRED page.
  Cite it as "SENAPRED (Visor Chile Preparado)", with confidence second-hand.
- **Some SENAPRED layers are not official.** The Magallanes layer `amenaza_desborde_caudal_dga`
  labels itself "REFERENCIAL — no oficial DGA". Do not present it as official.
- **SHOA refuses scripts.** shoa.cl returns 403. The CITSU tsunami-inundation KMZs are on an
  S3 bucket that cannot be listed, so you need each file name (catalogue on geoportal.cl). For
  example: `https://shoabucket.s3.amazonaws.com/shoa.cl/shoa-cl/descargas/citsu/kmz/Coronel.kmz`.
- **The SERNAGEOMIN landslide service timed out from here.** It is
  `https://sdngsig.sernageomin.cl/gissdng/rest/services/Remociones_en_masa_Chile/Remociones_en_Masa_Chile/MapServer`.
  MINVU copies exist (`Remoción_en_masa`, `falla_de_ramon`).
- **Not found:** a CONAF wildfire-urban interface layer, burnt-area polygons (only ignition
  points; see [environment-seia.md](environment-seia.md)), and DGA flood zones. The PRC risk
  areas are the best substitute for flood zones.

## Hazard layers

| Hazard | Endpoint | Tested |
|---|---|---|
| Tsunami 2024 (area to evacuate, evacuation routes, meeting points, 30 m contour) | `https://services5.arcgis.com/i7S5PSnIJAUcWvSE/arcgis/rest/services/Amenaza_por_Tsunami_2024/FeatureServer/3` (354 polygons; GeoJSON; up to 24,000 records per request) | yes |
| Volcanic hazard 2024 | `…/AMENAZA_VOLCÁNICA_2024/FeatureServer/2` | metadata only |
| Wildfire threat 2024 | `…/Amenaza_por_Incendio_Forestal_2024/FeatureServer/0` | metadata only |
| Risk areas in IPT (flood, landslide, and others as declared in PRC/PRI) | GeoIDE `IPT/IPT_AREA_RIESGO`, PRMS layers 2 (`PRMS_Riesgo_Quebradas`) and 3 (`PRMS_Riesgo`) | yes |
| Tsunami copies, Ramón fault | MINVU ArcGIS Online `Amenaza_Tsunami`, `Riesgo_Inundacion_Tsunami`, `falla_de_ramon` | yes |
| Climate risk by commune | ARClim API ([environment-seia.md](environment-seia.md)) | yes |

## Elevation and imagery

| Asset | How | Notes |
|---|---|---|
| **Copernicus DEM 30 m** (easiest) | Public COGs on AWS, e.g. `s3://copernicus-dem-30m/Copernicus_DSM_COG_10_S34_00_W071_00_DEM/...tif`; search via Element84 Earth Search STAC | No signing needed. *Tested* |
| Sentinel-2 L2A | Microsoft Planetary Computer STAC; search needs no key, but assets need `planetary_computer.sign` | Latest scene over Santiago: 2026-12-03, 31% cloud. *Tested* |
| Google Earth Engine | Needs account registration | Skip for the hackathon |
| Planet NICFI | Covers the tropics only; most of Chile is outside (unverified) | Skip |
