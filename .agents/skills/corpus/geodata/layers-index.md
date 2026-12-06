# Layers index: which downloaded file answers which need
- Sources: scripts/geodata/manifest.json (every source's URL), the private data repo's geodata/SOURCES.md (publisher, licence, credit line) and geodata/download.log (feature counts)
- Last verified: 2026-12-05
- Confidence: second-hand

Every path below is under `data/seia/geodata/` (the private submodule; how to fetch it:
[README.md](README.md)). Files in `layers/` are GeoJSON in EPSG:4326, one FeatureCollection
each. Files in `raw/` are as the publisher served them. Counts are features as downloaded on
2026-12-05.

Each file name is the manifest id (`ine-comunas-2024.geojson`), or `NN_<layer name>` for layers
dumped from a whole ArcGIS service. In these names every non-ASCII letter becomes `_`
(`Volc_nica`, `Pe_alol_n`). Rebuild or refresh with
`uv run python -m scripts.geodata_download <manifest id prefix>`.

## Boundaries and census

**`CUT` in the INE layers is an integer** (`1101`, not `"01101"`). Pad it before joining:
`f"{cut:05d}"` ([boundaries-and-census.md](boundaries-and-census.md) explains the codes).


| Need | File | Count |
|---|---|---|
| Communes, with about 200 census 2024 variables (`n_per`, `n_hombres`, age bands…) | `layers/ine/ine-comunas-2024.geojson` | 345 |
| Census zones, with the same variables | `layers/ine/ine-zonas-2024.geojson` | 4,911 |
| Statistical urban limits | `layers/ine/ine-limite-urbano-2024.geojson` | 592 |
| Census manzanas, Región Metropolitana only | `raw/ine/Cartografia_censo2024_R13_gpkg.zip` (GPKG, EPSG:4674; its layers are listed in [boundaries-and-census.md](boundaries-and-census.md)) | |
| Regions and communes, BCN (2014-2018 data) | `raw/bcn/Regiones.zip`, `raw/bcn/comunas_final.zip` (SHP, EPSG:3857) | |
| Building permits, georeferenced | `layers/ine/permisos/01_PE_NACIONAL.geojson`; final-reception points in `02_CRF_NACIONAL` and `00_CRF_INDIVIDUALES_2017_2018` | 168,507; 18,800; 9,013 |
| Urban-development indicators per commune (SIEDU) | `raw/ine/matriz_siedu_publicacion.xlsm` | |

## Planning instruments and zoning

| Need | File | Count |
|---|---|---|
| Every planning instrument in force, with document URLs (Portal IPT) | `raw/minvu/portal_ipt_instrumentos_vigentes.json` | 1,905 |
| Legal urban limits | `layers/minvu/limites_urbanos/` (`00` PRC 601, `01` PRI 14, `02` PRMS 69, `03` PREMVAL 158, `04` PRMC 1) | |
| PRMS (Santiago metropolitan plan): land use, rural areas, risk, ravines, buffers | `layers/minvu/prms/` (`05_PRMS_USO_Suelo` 1,750; `03_PRMS_Riesgo` 278; `02_PRMS_Riesgo_Quebradas` 590) | 7 files |
| PRC zoning, Región Metropolitana communes | `layers/minvu/prc_rm/` (two MINVU services share the folder; numbers repeat) | 62 files |
| PRC zones **with building norms** (fields such as `DEN`, `COS`, `AMAXED`, `SDPM`, `CC`) | `layers/minvu/prc_con_normas/` (Los Lagos 475, El Quisco 1,181, Nueva Imperial 183); Lo Barnechea in `layers/municipios/lobarnechea-normas.geojson` (2,130) and `layers/minvu/prc_rm/13_PRC_Lo_Barnechea.geojson` (2,341) | Coverage is partial: Nueva Imperial fills the norms on 121 of 183 zones, El Quisco fills `COS` on 469 of 1,181. Check for nulls |
| Risk areas declared in plans | `layers/minvu/area_riesgo/` (PRC 6,010; PRI 21,750); `layers/minvu/riesgos_ipt/` (PRI 21,394; PRC 4,624) | |
| Campamentos (informal settlements) 2026 | `layers/minvu/campamentos/01_Catastro_2026.geojson` | 1,345 |
| Planning law texts (LGUC, OGUC) and Ley 19.300 | `raw/leychile/LGUC_DFL458.xml`, `OGUC_DS47.xml`, `Ley19300.xml` | |

## Environment and SEIA

| Need | File | Count |
|---|---|---|
| **Every SEIA project as a point** (id, name, DIA/EIA and status style) | `layers/sea/seia_proyectos.geojson`; the export as published in `raw/sea/seia_proyectos.kmz` | 29,368. If every `nombre` is empty, your `data/seia` is older than `35c5570`: `cd data/seia && git pull && git lfs pull --include "geodata/**"` |
| SNASPE and its parts (parks, reserves, natural monuments) | `layers/mma/Medio_ambiente/snaspe.geojson` (105), `parques_nacionales` (46), `reservas_nacionales` (24), `monumentos_naturales` (18) | |
| Santuarios de la naturaleza, Ramsar sites, biosphere reserves, conservation landscapes | `layers/mma/Medio_ambiente/` (98, 16, 10, 2) | |
| Priority sites (Ley 19.300) | `layers/mma/Medio_ambiente/sitios_prioritarios_ley_n19300.geojson` | 63 |
| Urban wetlands (declared) | `layers/mma/Aguas_continentales/humedales_urbanos_declarados.geojson` (137); SMA copy `layers/sma/sma-humedales-urbanos.geojson` (109); MMA zip `raw/mma/humedales-urbanos_geojson.zip` | |
| Atmospheric decontamination plans (zones) | `layers/mma/Clima_atmosfera/prevencin_yo_descontaminacin_atm.geojson` | 21 |
| Tailings deposits | `layers/mma/Medio_ambiente/depsitos_de_relaves.geojson` (741); `layers/sernageomin/sernageomin-relaves-puntos.geojson` (839) | |
| Indigenous communities, ADIs, mercedes de tierra (CONADI via SMA) | `layers/sma/patrimonio_cultural/` (`00` communities 4,311, `01` ADI 11, `02` mercedes 2,916) | |
| National monuments | `layers/cmn/cmn-poligonos.geojson` (734), `cmn-puntos.geojson` (1,438) | |
| Threatened species list (RCE, 20 Oct 2026) | `raw/mma/NominaEspecies_RCE_20oct2026.xlsx` | |
| Regulated facilities and their instruments (SNIFA) | `raw/sma/UF_Instrumentos.csv` | |
| Energy: plants by technology, substations, transmission lines, gas and oil pipelines | `layers/energia/` (solar 746, substations 1,217, lines 1,128, among 11 files) | |

**Personal data:** `layers/sma/patrimonio_cultural/00_*` carries addresses, and the SNIFA CSV
names facilities, some of them natural persons. Never show either in the app, logs or fixtures.

## Water

| Need | File |
|---|---|
| Basins, sub-basins, sub-sub-basins (BNA) | `raw/dga/Cuencas_BNA-1.zip`, `SubCuencas_BNA-1.zip`, `SubSubCuencas_BNA-1.zip` |
| Aquifers (SHAC), protected aquifers and vegas, restriction and prohibition zones, depletion declarations, flow reserves, water-scarcity decrees | `raw/dga/` (one zip each) |
| Water rights granted, Región Metropolitana | `raw/dga/Derechos_Concedidos_XIII_Region.xls` (header on row 7) |
| Glaciers 2022, lakes, hydrogeological map, hydrometric network | `raw/dga/` |
| Catchment attributes and boundaries (CAMELS-CL) | `raw/cr2/` |
| Fine basins, level 12 (HydroBASINS) | `raw/hydrosheds/hybas_sa_lev12_v1c.zip` |

## Hazards

| Need | File | Count |
|---|---|---|
| Tsunami inundation (SHOA CITSU, as MINVU vectors) | `layers/minvu/minvu-amenaza-tsunami-citsu.geojson` | 3,374 |
| Tsunami evacuation: area, routes, meeting points, safe line, 30 m contour | `layers/senapred/tsunami/` | 5 files |
| Volcanic hazard | `layers/minvu/amenaza_volcanica/` (4 files); `layers/senapred/volcanica/` (hazard areas 3,499; active volcanoes 104; evacuation) | |
| Landslides | `layers/sernageomin/remociones/00_REMOCIONES_MASA_SNGM_2005_IR_29_11543.geojson` | 59,891 |
| Wildfire density 2020-2024 | `layers/senapred/incendio/00_Densidad_de_Incendios_Forestales_2020_-2024_Inc_Km2.geojson` | 9,400 |
| Burnt area, Valparaíso, Feb 2024 | `layers/sernageomin/sernageomin-area-quemada-2024.geojson` (38); Copernicus EMSR715 `raw/copernicus/` | |
| River-flood depth, 100-year return (central Chile) | `raw/jrc/ID62_S30_W80_RP100_depth.tif` | |
| A CITSU original | `raw/shoa/citsu_valparaiso_vinna.kmz` | |

## Services and transport

| Need | File |
|---|---|
| Health facilities | `raw/minsal/establecimientos_20261201.csv` |
| Schools (MINEDUC directory 2026) | `raw/mineduc/Directorio-EE-oficial-2026.rar`, unpacked in `raw/mineduc/extracted/` |
| Santiago public transport (GTFS, 14 Nov 2026) | `raw/dtpm/GTFS_20261114_v2.zip` |

## Missing

- SMA ECMPO (`sma-ecmpo`): the server answered HTTP 500 on 2026-12-05. Retry later.
- No manzana-level census outside the Región Metropolitana. Download another region's GPKG from the INE bucket ([boundaries-and-census.md](boundaries-and-census.md)).
