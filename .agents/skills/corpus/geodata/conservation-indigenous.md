# Official layers: protected areas and indigenous communities
- Sources: https://ide.mma.gob.cl/geoserver/Medio_ambiente/wfs, https://sna.mma.gob.cl/centro-de-descargas, https://idembn.bienes.cl/idembn/catalog/8/SNAP%20%28antiguo%20SNASPE%29, https://ide.minagri.gob.cl/descarga-de-capas-shp/medio-ambiente/, https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/Patrimonio_cultural/MapServer, https://siic.conadi.cl/, https://www.bcn.cl/leychile/navegar?idNorma=1195666, https://sbap.gob.cl/sobre-el-sbap/quienes-somos, https://observatorioterritorial.org/parques, https://arcgisv11.sea.gob.cl/server/rest/services (catalog in data/seed/seia/arcgis_layers_catalog.csv)
- Last verified: 2026-12-06
- Confidence: second-hand

Spike HIF-35, researched on 2026-12-06. Every endpoint marked *tested* answered a script that
day. Complements [environment-seia.md](environment-seia.md), which maps these layers to the
Ley 19.300 art. 11 letters; this file decides **which official source to use per topic**.

## Traps first

- **SNASPE no longer exists as a system: it is now SNAP.** Ley 21.600 (published 2023-09-06,
  BCn LeyChile; official) created the Servicio de Biodiversidad y Áreas Protegidas (SBAP) and
  the Sistema Nacional de Áreas Protegidas (SNAP), adding santuarios de la naturaleza,
  reservas marinas and áreas de conservación de múltiples usos to the old SNASPE categories,
  plus the new category "Área de Conservación de Pueblos Indígenas". SBAP started operating on
  2026-02-01 (second-hand, observatorioterritorial.org; the transfer deadline was postponed to
  March 2027). **The MMA layers are still named `snaspe`, `parques_nacionales` etc.** — search
  both names.
- **The SEA seed catalog has no usable conservation or indigenous layers.**
  `data/seed/seia/arcgis_layers_catalog.csv` (HIF-26) lists only the SEA's per-project
  *área de influencia* template layers ("Área de influencia de áreas protegidas", "… de
  sitios prioritarios", "… del patrimonio cultural"): empty polygon shells filled per project,
  and every feature layer requires a token (`requires_token=True`). They are not national
  reference layers; do not use them as one.
- **CONADI publishes no machine-readable spatial service of its own** (rechecked 2026-12-06):
  `siti.conadi.cl` refuses connections on 80/443; `siic.conadi.cl` is up but is a landing page
  for internal subsystems, no download or API. datos.gob.cl has no CONADI dataset (already
  noted in environment-seia.md). The AGAI (siic.conadi.cl) shows títulos de merced per region
  as document scans with a map — a viewer, not a service.
- **No licence is stated anywhere in this topic.** All sources describe the data as
  "referencial" (MMA explicitly disclaims responsibility and states the layers were
  transformed to datum SIRGAS-Chile). Credit the publisher and keep the disclaimer in the UI.
- **The `ha` field in MMA `parques_nacionales` does not hold hectares.** For the three sampled
  parks its value equals the geodesic area in km² (e.g. Isla Magdalena: `ha` 2563.06, measured
  2563.0 km²). Treat the unit as unverified; recompute areas from the geometry.

## Protected / conservation areas: the sources

| Source | Contents | Format | CRS | Vintage | Tested 2026-12-06 |
|---|---|---|---|---|---|
| **MMA GeoServer WFS, workspace `Medio_ambiente`** (recommended) | `snaspe` (105), `parques_nacionales` (46), `reservas_nacionales` (24), `monumentos_naturales` (18), `santuarios_de_la_naturaleza` (98), `sitios_ramsar`, `reserva_de_la_biosfera`, `paisaje_de_conservacin`, marine parks/reserves, `reas_de_preservacin_ecolgica`, `reas_prohibidas_de_caza` | WFS 1.0.0; GeoJSON via `outputFormat=application/json` | EPSG:4326 as served | live; SBAP-era | yes: GetCapabilities and a 3-feature GetFeature |
| IDE MBN metadata "SNAP (antiguo SNASPE)" | Fiscal-land SNAP units (parques, reservas, monumentos), adjusted to official decrees; revision of May 2026 | SHP download (`idembn.bienes.cl/catastro/catalog/download/ca3c267b-…`) | not in metadata page | 2026-05-29 | **no**: the download URL did not answer curl (connection failure); browser-only until confirmed |
| MMA Centro de Descargas (sna.mma.gob.cl) | SNASPE (86.74 MB), Parques Nacionales (27.67 MB), Áreas de Preservación Ecológica, Áreas Prohibidas de Caza | Shapefile + metadata | SIRGAS-Chile (per the portal's own note) | in constant update, no per-file date | page yes; files not downloaded (SNASPE zip is heavy) |
| IDE Minagri "Medio ambiente" | `limite_snaspe_2016` (CONAF, 1:50.000), `humedales_ramsar` 2013 | Shapefile per download link | EPSG:32719 | 2016 / 2013 — **stale**, pre-SNAP | page yes |

**Recommendation: the MMA GeoServer WFS.** It is the only tested, machine-readable, current
source, covers every SNAP-era category as separate layers, supports server-side `DWITHIN`
filters (environment-seia.md), and needs no login. Cache responses; government servers are
unreliable. Use the IDE MBN SHP only if the exact fiscal-land adjustment of May 2026 matters
and a person can download it in a browser. Avoid the IDE Minagri 2016 shapes except as
history.

## Indigenous communities: the sources

| Source | Contents | Format | CRS | Vintage | Tested 2026-12-06 |
|---|---|---|---|---|---|
| **SMA IDE `Patrimonio_cultural`** (recommended; SMA republishing CONADI) | Layer 0: comunidades indígenas, RNAI March 2024 (4,311 points; **excludes La Araucanía and Los Lagos**; copyright "CONADI (2024)"). Layer 1: ADI 2024, all 11 ADIs. Layer 2: títulos de merced 2022 (2,916 polygons, Biobío to Los Ríos) | ArcGIS 10.3 MapServer, `f=json` (no GeoJSON), 1,000 records/page, `outSR=4326` | EPSG:4326 | 2024 / 2022 | yes: service metadata and layer 0 description |
| CONADI direct (SITI/SIIC) | SITI territorial viewer; AGAI títulos de merced scans | none machine-readable reachable | — | — | no: `siti.conadi.cl` refuses connections |

**Recommendation: SMA `Patrimonio_cultural` layers 0–2**, saying in the UI that the community
points exclude Araucanía and Los Lagos and that "no indigenous area nearby" is not proof. There
is no better official source today: CONADI serves nothing a script can read. If exact coverage
of those two regions is required, the fallback is asking CONADI directly (transparency request)
— no self-serve layer exists.

## Sample verification (the PostGIS question)

On 2026-12-06, `parques_nacionales` was queried with
`…/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=Medio_ambiente:parques_nacionales&outputFormat=application/json&propertyName=objectid,cod_rnap,nombre_ap,designacio,ha,url_fuente,geom&maxFeatures=3`
(835 KB; `geom_3857` excluded — always pass `propertyName`, see environment-seia.md).

- geopandas reads it directly: CRS EPSG:4326 (WFS 1.0.0 returns lon/lat), three valid
  MultiPolygons. Fields: `objectid`, `cod_rnap` (WDPA code), `nombre_ap`, `designacio`, `ha`,
  `url_fuente` (simbio.mma.gob.cl detail page).
- Loaded into PostGIS 17/PostGIS with
  `ST_SetSRID(ST_GeomFromGeoJSON(feature->'geometry'), 4326)`: all geometries valid; geodesic
  areas reproduce exactly. **Yes: loadable into PostGIS today, with no reprojection.**
- The shapefile alternatives (SIRGAS-Chile, EPSG:32719) load with `shp2pgsql`/`ogr2ogr` plus
  `-s_srs … -t_srs 4326`.

Nothing was committed: the sample lived in `/tmp` and the scratch table was dropped.
