# Loading and serving geodata
- Sources: https://maplibre.org/maplibre-gl-js/docs/, https://visgl.github.io/react-map-gl/docs/get-started, https://docs.protomaps.com/pmtiles/maplibre, https://developers.arcgis.com/rest/services-reference/enterprise/query-feature-service-layer/, https://gdal.org/en/stable/drivers/vector/esrijson.html, https://geoalchemy-2.readthedocs.io/en/latest/alembic.html, https://openfreemap.org/quick_start/, https://github.com/CartoDB/basemap-styles, https://operations.osmfoundation.org/policies/tiles/, https://ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos, https://ide.mma.gob.cl/condiciones-de-uso, https://datos.gob.cl/api/3/action/package_search (license facets), datos.gob.cl terms (SGD Res. Ex. 469/2024), ArcGIS Online item licenseInfo for the CMN and SENAPRED orgs, registry.npmjs.org and pypi.org (versions read 2026-12-05)
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. Versions were read from the npm and PyPI
registries that day. The command lines were written from knowledge: check each flag with
`--help` before relying on it. A version change still goes through `stack/versions.md`.

## Traps first

- **This repo uses PostgreSQL 18 + PostGIS (ADR-0022) and bans raw SQL** (`sqlalchemy.text`) in
  app code. Use DuckDB only in offline scripts.
- **maplibre-gl v6 is ES-module only.** It has no default import, and the worker URL must be
  set for Vite:
  ```ts
  import * as maplibregl from 'maplibre-gl';
  import 'maplibre-gl/dist/maplibre-gl.css';
  import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
  maplibregl.setWorkerUrl(workerUrl);
  ```
  Snippets written for v5 break on v6.
- **CARTO basemaps now need an API key; OpenFreeMap does not.** The OSM tile server allows
  only light use: no prefetching, attribution must be visible, and it can block clients.
- **ArcGIS `f=geojson` is not universal.** Some servers reject it (MOP, SMA); use `f=json` and
  convert with GDAL. Page with `resultOffset` and `orderByFields=OBJECTID`, and stop once
  `exceededTransferLimit` is absent.
- **WMS inside MapLibre** works only if the server accepts EPSG:3857 and sends CORS headers.
- **Shapefiles often have no `.cpg`.** The text is then latin-1, which garbles "Ñuble" and
  "Peñalolén". Set the encoding explicitly.

## Recommended for a 24-hour build

1. **An offline script in `scripts/`.** The download step exists:
   `uv run python -m scripts.geodata_download` (HIF-10) fetches every source in
   `scripts/geodata/manifest.json` into `data/seia/geodata/`, already in EPSG:4326 for the
   layers. To add a source, add a manifest entry. It identifies itself honestly, skips files
   that exist, and exits non-zero when a source fails. Next, read what the demo needs with
   pyogrio/geopandas, simplify, then write:
   - GeoParquet or FlatGeobuf, for the backend.
   - `tippecanoe → .pmtiles`, for the frontend.

   Store the data outside the code tree and add a NOTICE of sources. INE's CC BY-SA must not
   leak into the MIT code.
2. **Backend.** At startup, load each layer into a GeoDataFrame and query it through its STRtree:
   - Point or polygon queries: `gdf.sindex.query(geom, predicate="intersects")`.
   - Proximity: reproject to EPSG:32719 (UTM 19S, accurate for central Chile), buffer in
     metres, then intersect.
   - This needs no spatial database and no migrations.
3. **Frontend.**
   - Map library: react-map-gl 8 (`react-map-gl/maplibre`) with maplibre-gl 6.
   - Basemap: OpenFreeMap positron.
   - Overlays: PMTiles from the web app's `apps/platform/web/public/` (the citizen app is parked,
     ADR-0022; no PMTiles are committed as of 2026-12-06).
   - Live WMS only for layers that cannot be downloaded.

**Rejected options.**

- **SpatiaLite.** It needs `mod_spatialite`, and Python's `enable_load_extension` is missing
  in some builds, including uv-managed ones. Risky.
- **PostGIS with GeoAlchemy2 0.21.** It needs Docker, a change of database and Alembic hooks
  in `env.py`: `include_object`, `render_item` and `writer`. Autogenerate also drops
  `import geoalchemy2` and duplicates the spatial index. That is too much for 24 hours, and
  would need an ADR.

## Versions (registries, 2026-12-05)

| Package | Version | Note |
|---|---|---|
| geopandas | 1.2.1 | |
| pyogrio | 0.13.0 | |
| shapely | 2.2.0 | |
| OWSLib | 0.36.0 | |
| pmtiles (Python) | 3.8.1 | |
| duckdb | 2.0.1 | Offline scripts only |
| GeoAlchemy2 | 0.21.0 | |
| esridump | 1.13.0 | Last release 2023 |
| maplibre-gl | 6.21.0 | `latest-5` is 5.24.1 |
| react-map-gl, @vis.gl/react-maplibre | 8.1.3 | |
| pmtiles (npm) | 4.5.0 | |
| deck.gl | 9.4.2 | |
| react-leaflet | 5.0.0 | With Leaflet 1.9.4 |
| tippecanoe | 2.79.0 | Command-line tool |
| go-pmtiles | 1.31.2 | Command-line tool |
| mapshaper | 0.8.19 | Command-line tool |

## Commands

```bash
# Shapefile (latin-1) → GeoJSON in WGS84
ogr2ogr -f GeoJSON -t_srs EPSG:4326 -lco RFC7946=YES --config SHAPE_ENCODING LATIN1 out.geojson in.shp
# GeoPackage/GDB: list layers, then extract one
ogrinfo -so in.gpkg ; ogr2ogr -f FlatGeobuf -t_srs EPSG:4326 comunas.fgb in.gpkg Comunal
# ArcGIS FeatureServer → GeoJSON (GDAL pages through it by itself; leave resultOffset out of the URL)
ogr2ogr -f GeoJSON out.geojson "<layer>/query?where=1=1&outFields=*&outSR=4326&f=json&orderByFields=OBJECTID"
# Simplify for the web, keeping shapes
mapshaper in.shp encoding=latin1 -proj wgs84 -simplify 5% keep-shapes -o format=geojson out.geojson
# Vector tiles → one static file
tippecanoe -o capas.pmtiles -zg --drop-densest-as-needed -L comunas:comunas.geojson -L snaspe:snaspe.geojson
```

Python: `gpd.read_file(p, engine="pyogrio", encoding="latin1", use_arrow=True).to_crs(4326)`.
`pyogrio.list_layers(path)` lists the layers in a GPKG or GDB.

## Querying services

- **ArcGIS by point.**
  `…/query?geometry=lon,lat&geometryType=esriGeometryPoint&inSR=4326&spatialRel=esriSpatialRelIntersects&outFields=*&returnGeometry=false&f=json`.
  For proximity, add `distance=500&units=esriSRUnit_Meter`.
- **WFS by point.** `…/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=<ws:layer>&outputFormat=application/json&CQL_FILTER=DWITHIN(geom,POINT(lon lat),500,meters)&propertyName=<fields>`.
  From Python, OWSLib's `WebFeatureService(url, version="2.0.0")` also works; note that 2.0.0
  takes coordinates in lat/lon order.
- **WMS as a MapLibre raster source.**
  `tiles: ["…?service=WMS&request=GetMap&version=1.1.1&layers=X&format=image/png&transparent=true&srs=EPSG:3857&bbox={bbox-epsg-3857}&width=256&height=256"]`
  with `tileSize: 256`.
- **PMTiles in MapLibre.** Register `addProtocol("pmtiles", new Protocol().tile)` once, and
  remove it on cleanup. The source is `{type: "vector", url: "pmtiles://…/capas.pmtiles"}`.
  The server must support Range requests.

## Licences and attribution

**The rule and the reality disagree.**

- **The rule.** SGD Resolución Exenta 469/2024 (datos.gob.cl terms, 2024-10-04) makes CC0 the
  default licence; PDDL, CC-BY-4.0 and ODC-By are also allowed.
- **The reality.** The labels on the portal itself (CKAN `license_id` facet, 2026-12-05):

  | Label | Datasets |
  |---|---|
  | cc-nc | 1,290 |
  | cc-by | 879 |
  | cc-zero | 513 |
  | pddl | 349 |

  The INE, SUBDERE, MINVU, SMA, SERNAGEOMIN, Energía and CMN datasets are labelled cc-nc (DGA
  and CNE are cc-by).
- Most publishers' own services state no licence at all.

| Source | Terms found (2026-12-05) |
|---|---|
| INE | CC BY-SA 4.0, commercial use allowed. Derived data must carry the same licence. Credit: "Fuente: INE, <producto>, <año>". The datos.gob.cl cc-nc label is wrong; the INE terms page governs |
| BCN mapas vectoriales | No named licence. Free use, citing "Biblioteca del Congreso Nacional de Chile" |
| DGA Mapoteca | "Sin Limitaciones, información de uso libre" (zip metadata); cc-by on datos.gob.cl |
| MMA IDE | A disclaimer only ("de carácter referencial"); the WFS capabilities say AccessConstraints NONE. The CSW returned 502 |
| CMN | Of 560 ArcGIS Online items, 431 have an empty `licenseInfo`; the rest are disclaimers ("referencial", "bajo estricta responsabilidad") |
| SENAPRED | About 95% empty. Some items say "Cítese la fuente original y a SENAPRED"; two say CC0 |
| SMA, MINVU GeoIDE | Attribution only (`copyrightText`); cc-nc on datos.gob.cl |
| SERNAGEOMIN, Energía | No terms page; cc-nc on datos.gob.cl |
| OSM, OpenFreeMap, Protomaps | ODbL: keep "© OpenStreetMap contributors" visible, plus "© OpenMapTiles" with OpenFreeMap |

**For this public MIT repository:**

- Do not commit raw or derived government layers unless they are CC0, CC BY or "uso libre".
  Fetch them at build or run time, or keep them outside the repo with a NOTICE.
- Anything derived from INE stays CC BY-SA 4.0.
- Layers labelled cc-nc are fine for a non-commercial demo, but keep them out of the MIT tree.
- Credit every publisher in the UI and show the "referencial" disclaimer.

## Prior art

- **chilemapas** (R): see [boundaries-and-census.md](boundaries-and-census.md).
- **OCUC** (Observatorio de Ciudades UC): an ArcGIS hub and the ISMT index (R package
  `ismtchile`). MINVU's "Ciudades 2050" was built with OCUC.
- **INE**: SIEDU, and the new SIET (siet-chile.cl, announced 2025-12).
- **Small Python packages**: `clcomuna`, `clchoropleth`, `django-geo-chile`.
- **SEA**: a "Manual de Geoinformación" (2025, on sea.gob.cl) describes its viewers. It was
  not read.
