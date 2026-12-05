# Environmental and SEIA-relevant layers
- Sources: https://ide.mma.gob.cl/servicios-de-interoperabilidad, https://snifa.sma.gob.cl/DatosAbiertos, https://sig.sea.gob.cl/, https://ideserver.sma.gob.cl/arcgis/rest/services/IDE, https://services2.arcgis.com/mQ0T5ijzGExuCc9o/arcgis/rest/services, https://ide-energia.minenergia.cl/server/rest/services/IDE_Energia, https://www.sernageomin.cl/catastro-relaves.html, https://esri.ciren.cl/server/rest/services, https://arclim.mma.gob.cl/api/attributos/comunas/, https://sinca.mma.gob.cl/
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. The MMA GeoServer layer list was checked a
second time. The article 11 letters (Ley 19.300) refer to the official table in
[../seia/entry.md](../seia/entry.md). Mapping a layer to a letter is our own judgement, not
the SEA's.

## Traps first

- **The SEA's own project map needs a token.**
  - Layer: `https://arcgisv11.sea.gob.cl/server/rest/services/Produccion/EdicionPuntoRepresentativo/MapServer/0`.
  - Without a token it answers "499 Token Required". The viewer gets its token from an
    internal PHP endpoint.
  - Do not reuse that token: the terms do not clearly allow it.
  - Use the SNIFA CSV below instead.
- **MMA GeoServer: use the workspace URL.** `https://ide.mma.gob.cl/geoserver/<Workspace>/wfs`
  serves the real layers. The root `/geoserver/wfs` lists only demo layers (`ne:countries`…).
- **WFS axis order.** In WFS 2.0.0 with EPSG:4326, coordinates are lat/lon. Use
  `version=1.0.0`, which takes lon/lat.
- **MMA features are heavy.**
  - Every feature carries a large `geom_3857` attribute: always pass `propertyName=`, and
    check each layer's real field names first.
  - The full SNASPE layer is 216 MB and took 30 s. Filter on the server, and never send whole
    layers to the browser.
- **The SMA server is old.** It runs ArcGIS 10.3: use `f=json` (no GeoJSON), at most 1,000
  records per page. Its `RCA` layer stops in 2016, and its CONADI layers come from a 2015 tender.
- **The SNIFA CSV needs cleaning.**
  - Encoding is ISO-8859-1 and the separator is `;`. `LinkSNIFA` has trailing spaces, and two
    rows have coordinates outside Chile.
  - There is one row per facility per instrument, so deduplicate on `UnidadFiscalizableId`.
  - It covers only approved, regulated facilities, not projects still under evaluation or rejected.
- **CMN layers are approximate.** CMN calls its layers "representación cartográfica
  referencial", and polygons exist only for 734 monuments; fall back to the points layer. Keep
  the disclaimer in the UI.
- **No official indigenous-land service was found.** No CONADI service and no Registro
  Público de Tierras Indígenas layer turned up. The only route is SMA's republication of 2015
  data. Say this in the UI: a result of "no indigenous area nearby" is not proof.
- **No spatial layer of threatened species** (especies en categoría de conservación) was found.
- **The legacy map at `seia.sea.gob.cl/mapa/`** uses the dead Google Maps v2 API: ignore it.

## Layers by article 11 letter

| Asset | Publisher | Contents | Format | Endpoint | Tested | Art. 11 |
|---|---|---|---|---|---|---|
| **MMA GeoServer, workspace `Medio_ambiente`** | MMA | `snaspe` (105), `parques_nacionales`, `reservas_nacionales`, `monumentos_naturales`, `santuarios_de_la_naturaleza` (98), `sitios_prioritarios_ley_n19300` (63), `sitios_ramsar`, `reserva_de_la_biosfera`, `paisaje_de_conservacin`, marine parks and reserves, `depsitos_de_relaves` (741), Gran Santiago noise maps 2023 | WFS/WMS. GeoJSON via `outputFormat=application/json`. Served in 4326 | `https://ide.mma.gob.cl/geoserver/Medio_ambiente/wfs` | yes. `CQL_FILTER=DWITHIN(geom,POINT(lon lat),5000,meters)` and `INTERSECTS` work | d |
| MMA GeoServer, other workspaces | MMA | `Aguas_continentales`: `humedales_urbanos_declarados` (137: the largest of the three urban-wetland sources; see [water.md](water.md)), wetlands, protected aquifers, vegas and bofedales. `Clima_atmosfera`: zones under a decontamination or prevention plan (21, with the decree and a BCN link), point-source emissions. `Flora_fauna`: Pliscoff vegetation belts, Gajardo formations. `Oceanos_costa`: coastal and marine protected areas | WFS/WMS | `https://ide.mma.gob.cl/geoserver/{Workspace}/wfs` | yes | d, a (saturated zones), b |
| **SNIFA `UF_Instrumentos.csv`** | SMA | 34,009 rows covering 22,515 regulated facilities, 22,265 of them with coordinates. Columns include `Nombre`, `RegionNombre`, `ComunaNombre`, `Latitud`, `Longitud`, `CategoriaEconomicaNombre`, `IdSea` (the SEIA expediente id), `SiglaInstrumento` (RCA, NE, PPDA…), `LinkDocumentoExterno` (SEIA ficha), `FechaActualizacion` | CSV, WGS84 | Landing page in Sources. Direct, 13 MB: `https://drive.google.com/uc?export=download&id=1kihw_FskVY4bVLCBHyHn22MrA2en4cy4` | yes. Refreshed daily (2026-12-05) | Projects already approved nearby (cumulative context) |
| SMA IDE `Patrimonio_cultural` | SMA, republishing CONADI | CONADI indigenous communities (4,311 points), Áreas de Desarrollo Indígena (11 polygons), Mercedes indígenas (2,916 polygons) | MapServer, 4326, JSON | `https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/Patrimonio_cultural/MapServer` | yes (`distance` and `units=esriSRUnit_Meter`) | c, d |
| SMA IDE, other services | SMA | `Areas_proteccion_oficial2` (SNASPE, Ramsar, urban wetlands, CMN points), `Otras_bajo_proteccion` (ECMPO, private protected areas), `UF_total` (23,948), `Energia` | MapServer | same root | yes | d, f |
| **CMN official monuments** | CMN | Polygons for monumentos históricos, zonas típicas and santuarios (734); official points (1,438); archaeological monuments 2025 (4,718) | FeatureServer, `outSR=4326` works | `https://services2.arcgis.com/mQ0T5ijzGExuCc9o/arcgis/rest/services/Polígonos_Oficiales_Monumentos_Nacionales_1/FeatureServer/0`, `…/Puntos_Oficiales_Monumentos_Nacionales_(Vista)/FeatureServer/0`, `…/monumentos_arqueo_2025/FeatureServer` | yes (a 500 m buffer around central Santiago returned zonas típicas with decree links) | f |
| IDE Energía | Ministerio de Energía | Power plants by technology, substations (1,217), transmission lines (1,128), pipelines, fuel stations, renewable potential | FeatureServer, `f=geojson` works | `https://ide-energia.minenergia.cl/server/rest/services/IDE_Energia/Visor_IDE_Energía/FeatureServer` | yes. Field `FECH_ACT` about 2026-06-30 | Context (no art. 11 letter) |
| SERNAGEOMIN tailings 2026 | SERNAGEOMIN | 839 tailings deposits with status and resource | FeatureServer, 3857 | `https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services/Catastro_Relaves_Dashboard/FeatureServer/30` (points), `/31` (polygons) | yes. Nov 2026 | a |
| SERNAGEOMIN mining concessions | SERNAGEOMIN | Pertenencia, Concesión, Demasía | MapServer, WGS84 | `https://arcgisawa.sernageomin.cl/server/rest/services/VIEW_WGS84/MapServer` | directory only | Context |
| CONAF land use and vegetation (via CIREN) | CONAF / CIREN | Land-use polygons by region (2014-2024 vintages), with a `nom_snaspe` field | MapServer, 3857 | `https://esri.ciren.cl/server/rest/services/USOS_DE_LA_TIERRA__CONAF/MapServer/{0-19}` | yes | b |
| CONAF wildfires (via CIREN) | CONAF / CIREN | Fire ignition points by season, 2010-2025 (no burnt-area polygons) | MapServer | `https://esri.ciren.cl/server/rest/services/INCENDIOS_FORESTALES/MapServer/16` | yes | Risk context |
| ARClim | MMA | Climate-risk indicators by commune | JSON/GeoJSON API, no key | `https://arclim.mma.gob.cl/api/attributos/comunas/`, `/api/datos/comunas/json/?attributes=…` | yes (`/api/capas/` returns 404) | Climate context |
| SINCA | MMA | Air-quality stations with lat/lon and live PM2.5 | JSON, undocumented | `https://sinca.mma.gob.cl/index.php/json/listadomapa2k19/` (1.5 MB) | yes | a |

## Recommended for a 24-hour build

1. **One server-side check per layer at the user's point.** Query MMA WFS `DWITHIN` on
   `snaspe`, `santuarios_de_la_naturaleza`, `sitios_prioritarios_ley_n19300`,
   `humedales_urbanos_declarados`, `sitios_ramsar` and the plan zones. Add the CMN polygons,
   SMA `Patrimonio_cultural` layers 0-2, tailings, and energy. Return "within X m of …"
   together with the art. 11 letter.
2. **Load the SNIFA CSV at startup** as the "approved projects nearby" layer. Link each row to
   its SEIA ficha through `LinkDocumentoExterno` or `IdSea`.
3. **Cache every response.** The ArcGIS Online services are fast; the ministries' own servers
   are not always up.
4. **Do not republish personal data.** Some layers name people (titulares, owners). Show only
   what the analysis needs.
