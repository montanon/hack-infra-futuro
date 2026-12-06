# Boundaries, census geography and basemaps
- Sources: https://storage.googleapis.com/storage/v1/b/bktdescargascenso2024/o (INE Censo 2024 bucket listing), https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services (INE ArcGIS org), https://www.bcn.cl/siit/mapas_vectoriales/index_html, https://rest-sit.mop.gob.cl/arcgis/rest/services/INTEROP/SERVICIO_DPA/MapServer, https://geoide.minvu.cl/server/rest/services/IPT/Limites_Urbanos/MapServer, https://data.humdata.org/dataset/cod-ab-chl, https://www.geoboundaries.org/api/current/gbOpen/CHL/ADM3/, https://download.geofabrik.de/south-america/chile.html, https://github.com/pachadotdev/chilemapas, https://ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos, https://www.subdere.gov.cl/node/76974 (CUT history), https://sinim.gov.cl/download/DTO-1115-SEPT_2018.pdf (D.S. 1.115/2018), https://openfreemap.org/quick_start/, https://operations.osmfoundation.org/policies/tiles/
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05 by querying the publishers' own servers.
Rows marked *tested* were downloaded or queried that day. The INE FeatureServer count and the
INE bucket were checked a second time.

## Pick: INE Censo 2024 cartography

This one source gives both boundaries and census counts. INE publishes it in a public
Google Cloud bucket that can be listed, and also as a live FeatureServer. The licence is
**CC BY-SA 4.0** (INE open-data terms).

| | |
|---|---|
| Files | `https://storage.googleapis.com/bktdescargascenso2024/Cartografia/GPKG/Cartografia_censo2024_R13.zip` (R01 to R16, or `_Pais.zip`). The same names are under `/GEOPARQUET/` and `/GDB/` |
| Sizes | Whole country: GPKG 765 MB, GeoParquet 795 MB, GDB 378 MB. Región Metropolitana (R13) GPKG: 64.5 MB. Magallanes (R12): 260 MB |
| Layers per GPKG | Regional, Provincial, Comunal, Distrital, Zonal, Localidades, Entidades, **Manzanas**, **Limite_Urbano**, Aldeas |
| Attributes | The Manzana, Zona, Entidad and Localidad layers carry about 200 census counts: people, households, dwellings, overcrowding, housing deficit, building materials, services. A variables dictionary (xlsx) is in the zip |
| CRS | EPSG:4674 (SIRGAS 2000). UTF-8 encoding |
| Date | Files dated 2025-12-13 to 2025-12-16 |
| Tables | Also in the bucket: `Base_manzana_entidad_CPV24.zip` (CSV, 25 MB), microdata CSVs for viviendas, hogares and personas, a Redatam database, and `Datos_agregados/Manual_uso_cartografia_CPV2024.pdf` |
| Tested | Yes. R15 downloaded (3,377 manzanas); a range request on R13 returned 206 |

**FeatureServer** (the same data, live):
`https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/Censo2024_v2/FeatureServer`.

| Layer | Contents | Features |
|---|---|---|
| 11 | Comunal | 345 |
| 6 | Manzanas | 216,341 |
| 2 | Zonal | 4,911 |
| 10 | Distrital | not counted |
| 9 | Entidades | not counted |
| 7 | Localidades | not counted |
| 8 | Limite_Urbano | 592 |

- `f=geojson&outSR=4326` works. Each request returns at most 2,000 records.
- `Límites_DPA___Censo_2024/FeatureServer` serves the same boundaries: layer 2 Regional,
  3 Provincial, 4 Comunal.
- The Census 2017 layers are in the same ArcGIS org.
- *Tested*: the commune count returned 345, and the Providencia polygon came back as GeoJSON.

## Other boundary sources

| Source | What | Format / CRS | URL | Notes |
|---|---|---|---|---|
| BCN Mapas vectoriales | Regions, provinces, communes (346 records), urban areas, SNASPE, roads, rivers, railways, place names | SHP zip, **EPSG:3857**, UTF-8 | Landing page in Sources. Communes: `https://www.bcn.cl/obtienearchivo?id=repositorio/10221/10396/5/comunas_final.zip` | Data from 2014 to 2018. Free to use if you cite "Biblioteca del Congreso Nacional de Chile"; not geodetically precise. Returns 401 to curl's default User-Agent; an honest descriptive one works. *Tested* |
| MINVU legal urban limits | Urban limits from PRC (601), PRI, PRMS, PREMVAL, PRMC | ArcGIS REST | `https://geoide.minvu.cl/server/rest/services/IPT/Limites_Urbanos/MapServer` (layers 0-4) | These are the legal limits; INE's `Limite_Urbano` is the statistical one. *Tested* |
| MOP DPA service | Rural entities, communes, provinces and regions, with CUT fields | MapServer 10.21, wkid 5360, 1,000 records per page, **no `f=geojson`** | `https://rest-sit.mop.gob.cl/arcgis/rest/services/INTEROP/SERVICIO_DPA/MapServer` | Point queries work. *Tested* |
| chilemapas (R package) | Communes, census-2017 zones, territorial codes, health and electoral divisions | One GeoJSON per region in `data_geojson/comunas/` (usable without R) | https://github.com/pachadotdev/chilemapas | Apache-2.0, simplified geometry, Census 2017 only |
| HDX COD-AB | Admin levels 0-3 (source: BCN) | GDB, SHP, GeoJSON | https://data.humdata.org/dataset/cod-ab-chl | CC BY-IGO, modified 2026-01-26 |
| geoBoundaries ADM1-3 | 345 communes; a simplified GeoJSON is available | GeoJSON, EPSG:4326 | API in Sources | CC BY 3.0 IGO, source year 2020 |
| GADM 4.1 | Admin levels 0-3 | GPKG, 213 MB | `https://geodata.ucdavis.edu/gadm/gadm4.1/gpkg/gadm41_CHL.gpkg` | Non-commercial licence (unverified): avoid |
| Geofabrik | Full OpenStreetMap extract | PBF 337 MB, GPKG 742 MB | `https://download.geofabrik.de/south-america/chile-latest.osm.pbf` | ODbL, updated daily |
| Overture Maps | Divisions, buildings, places, transportation | GeoParquet on S3, release `2026-11-18.0` | `overturemaps download --bbox=... -f geojson --type=division` | Divisions are ODbL; the other themes' licences were not checked |
| Google + Microsoft buildings | Building footprints | GeoParquet, FlatGeobuf | https://source.coop/vida/google-microsoft-open-buildings (path `by_country/country_iso=CHL`) | ODbL |

**Avoid these:**

- IGM `gis.inv.igm.cl` `DPA/MapServer`: it reports 0 layers.
- The IDE Chile geoportal search: it is a Livewire app that a script cannot drive, and it only
  aggregates other agencies' WMS services.
- Unlicensed comuna GeoJSON files on GitHub from 2015-2020: some predate Ñuble.

## CRS reference (from epsg.io)

| Datum | EPSG |
|---|---|
| SIRGAS 2000 (INE) | 4674 |
| SIRGAS-Chile 2002 | 5360 geographic, 5361 UTM 19S, 5362 UTM 18S |
| SIRGAS-Chile 2016 | 9153 geographic, 9154 UTM 18S, 9155 UTM 19S |
| SIRGAS-Chile (other codes seen in layers) | 9184, 9148 |
| Older systems | WGS84 UTM 32719 and 32718, PSAD56 24879, SAD69 29179 |

## Traps

- **CUT codes have changed several times.** Older datasets keep the old codes.
  - **The decree in force** is D.S. 1.115/2018 of the Ministerio del Interior (Diario Oficial
    2018-09-21, BCN idNorma 1123248). Its art. 3 obliges State bodies to use these codes.
  - It lists 346 commune codes: region XV = 15101-15202, XIV = 14101-14204, XVI = 16101-16305.
  - **History**, from subdere.gov.cl/node/76974:

    | Decree | Change |
    |---|---|
    | D.1439/2000 | Base list |
    | D.1352/2004 | Alto Hospicio, Hualpén, Alto Biobío, Cholchol |
    | D.910/2007 | Arica y Parinacota, Los Ríos |
    | D.817/2010 | Marga Marga |
    | D.204/2018 | Ñuble, in force from 2018-09-06 |

  - **Ñuble mapping.** The old codes 08401 (Chillán) to 08421 (Yungay) became 161xx Diguillín,
    162xx Itata and 163xx Punilla. The transitional article of D.S. 1.115 (p. 9) lists the
    correspondence; map by commune name, for example 08401 → 16101.
  - **Not verified:** the codes Arica and Valdivia had before 2007. No live download of
    SUBDERE's code spreadsheet was found.
  - Decree PDFs: `sinim.gov.cl/download/DTO-1115-SEPT_2018.pdf` and
    `subdere.gov.cl/sites/default/files/noticias/archivos/do_dto-204_exento_11-ene-2018.pdf`.
- **Some territories distort the map.** Isla de Pascua and Juan Fernández stretch bounding
  boxes, and Antártica is usually missing.
- **Manzanas are heavy.** With 216,000 features they are too much to send raw to a browser:
  clip them to the demo region or turn them into vector tiles.
- **CC BY-SA 4.0 is share-alike.** Any derived file we publish must carry the same licence.

## Basemaps

| Option | Terms | URL |
|---|---|---|
| **OpenFreeMap** (recommended) | No key and no limit on map views; attribution required | `https://tiles.openfreemap.org/styles/liberty` (also `positron` and `bright`) |
| CARTO GL | Now needs a free key (5 million requests a month for non-commercial use) | github.com/CartoDB/basemap-styles |
| Protomaps | Self-host a Chile extract cut from the daily build with `pmtiles extract` | https://maps.protomaps.com/builds |
| OSM standard tiles | Demo use only: visible attribution, no prefetching, and they may block you | operations.osmfoundation.org/policies/tiles/ |
