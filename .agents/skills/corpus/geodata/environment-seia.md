# Environmental and SEIA-relevant layers
- Sources: https://ide.mma.gob.cl/servicios-de-interoperabilidad, https://snifa.sma.gob.cl/DatosAbiertos, https://sig.sea.gob.cl/, https://seia.sea.gob.cl/mapa/generarKMZ.php, https://seia.sea.gob.cl/mapa/info.php, https://www.sea.gob.cl/sites/default/files/imce/archivos/2025/09/04/Manual_Geoinformacion_V.16092025.pdf, https://clasificacionespecies.mma.gob.cl/ (RCE xlsx of 2026-10-20), https://api.gbif.org/v1/occurrence/search, https://ideserver.sma.gob.cl/arcgis/rest/services/IDE, https://services2.arcgis.com/mQ0T5ijzGExuCc9o/arcgis/rest/services, https://ide-energia.minenergia.cl/server/rest/services/IDE_Energia, https://www.sernageomin.cl/catastro-relaves.html, https://esri.ciren.cl/server/rest/services, https://arclim.mma.gob.cl/api/attributos/comunas/, https://sinca.mma.gob.cl/
- Last verified: 2026-12-05
- Confidence: second-hand

Research agents compiled this file on 2026-12-05. The MMA GeoServer layer list was checked a
second time. The article 11 letters (Ley 19.300) refer to the official table in
[../seia/entry.md](../seia/entry.md). Mapping a layer to a letter is our own judgement, not
the SEA's.

## Traps first

- **Every SEIA project as a point, with no token: the e-SEIA KMZ export** (tested 2026-12-05).
  - What it is: the "Descargar proyectos en formato KMZ" button behind the e-SEIA search,
    `https://seia.sea.gob.cl/mapa/generarKMZ.php?validado=1`.
  - How to call it: it exports whatever the PHP session last searched. With a cookie jar, first
    GET `/busqueda/buscarProyectoResumen.php?nombre=`, then
    `/busqueda/buscarProyectoResumenAction.php?offset=1&limit=10`, then the KMZ. Alone, it
    returns an empty 559-byte KMZ.
  - What it returns: 29,368 placemarks, about 1.3 MB in about 5 s. Each has the project name,
    coordinates and `info.php?id=<id_expediente>`.
  - **Parsing trap:** the KML is **ISO-8859-1** (read the XML declaration; decoding it as UTF-8
    garbles the accents). `<name>` is **empty**: the project name is the `<b>` inside
    `<description>`. A first parser that read `<name>` produced 29,368 empty names. Since data-repo
    commit `35c5570` the layer `data/seia/geodata/layers/sea/seia_proyectos.geojson` is fixed (fields `id_expediente`,
    `nombre`, `estilo`), built by `scripts/geodata/seia.py`.
  - Instrument and status are encoded in the style:

    | `styleUrl` value | Projects | Meaning |
    |---|---|---|
    | `diaApDot` | 17,808 | DIA approved |
    | `diaReDot` | 10,013 | DIA, rejected or another outcome (meaning inferred) |
    | `eiaApDot` | 911 | EIA approved |
    | `eiaReDot` | 579 | EIA, rejected or another outcome (meaning inferred) |
    | `diaCaDot`, `eiaCaDot` | 18, 16 | Probably caducado (meaning inferred) |
    | empty | 23 | Probably en calificación (meaning inferred) |

    The counts come from the export downloaded on 2026-12-05.

  - Limits: points only, no polygons. Filtered searches work: `nombre=parque solar` returns 376.
  - Data is current: one project was filed on 2026-11-24. No licence is stated, so download once
    and cache.
  - The popup page, `/mapa/info.php?id=<id>` (latin-1), shows the titular, which can be a
    natural person. **Do not store or show it.**
- **The SEA's ArcGIS map layer is not an alternative.**
  `https://arcgisv11.sea.gob.cl/server/rest/services/Produccion/EdicionPuntoRepresentativo/MapServer/0`
  answers "499 Token Required", and the services root serves an anti-bot page. Do not reuse the
  viewer's token. The SEA *Manual de Geoinformación* (v. 16-09-2025, on sea.gob.cl) lists no
  public REST, WMS or WFS service.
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
  records per page.
  - Its `RCA` layer (15,181) stops in 2016, and its `IdSea` field is broken.
  - Its CONADI layers are more recent than first noted: the service metadata dates the ADIs to
    2024 and the títulos de merced to 2022.
- **The SNIFA CSV needs cleaning.**
  - Encoding is ISO-8859-1 and the separator is `;`. `LinkSNIFA` has trailing spaces, and two
    rows have coordinates outside Chile.
  - There is one row per facility per instrument, so deduplicate on `UnidadFiscalizableId`.
  - It covers only approved, regulated facilities, not projects still under evaluation or rejected.
- **CMN layers are approximate.** CMN calls its layers "representación cartográfica
  referencial", and polygons exist only for 734 monuments; fall back to the points layer. Keep
  the disclaimer in the UI.
- **No CONADI service of its own was reachable** (rechecked 2026-12-05).
  - siti.conadi.cl refuses ports 80 and 443, the other `*.conadi.cl` map hosts do not resolve,
    and datos.gob.cl has no CONADI dataset.
  - No Registro Público de Tierras polygons were found anywhere.
  - Use SMA `Patrimonio_cultural`, described in the table below.
  - Its coverage is partial: communities exclude Araucanía and Los Lagos, and títulos de merced
    cover only Biobío to Los Ríos.
  - Say this in the UI: "no indigenous area nearby" is not proof.
- **No official spatial layer of threatened species exists.**
  - Join GBIF occurrences to the official RCE list (see "Threatened species" below).
  - Present the result as an indicator, not proof that a species is present.
- **The legacy map at `seia.sea.gob.cl/mapa/`** uses the dead Google Maps v2 API: ignore it.

## Layers by article 11 letter

| Asset | Publisher | Contents | Format | Endpoint | Tested | Art. 11 |
|---|---|---|---|---|---|---|
| **MMA GeoServer, workspace `Medio_ambiente`** | MMA | `snaspe` (105), `parques_nacionales`, `reservas_nacionales`, `monumentos_naturales`, `santuarios_de_la_naturaleza` (98), `sitios_prioritarios_ley_n19300` (63), `sitios_ramsar`, `reserva_de_la_biosfera`, `paisaje_de_conservacin`, marine parks and reserves, `depsitos_de_relaves` (741), Gran Santiago noise maps 2023 | WFS/WMS. GeoJSON via `outputFormat=application/json`. Served in 4326 | `https://ide.mma.gob.cl/geoserver/Medio_ambiente/wfs` | yes. `CQL_FILTER=DWITHIN(geom,POINT(lon lat),5000,meters)` and `INTERSECTS` work | d |
| MMA GeoServer, other workspaces | MMA | `Aguas_continentales`: `humedales_urbanos_declarados` (137: the largest of the three urban-wetland sources; see [water.md](water.md)), wetlands, protected aquifers, vegas and bofedales. `Clima_atmosfera`: zones under a decontamination or prevention plan (21, with the decree and a BCN link), point-source emissions. `Flora_fauna`: Pliscoff vegetation belts, Gajardo formations. `Oceanos_costa`: coastal and marine protected areas | WFS/WMS | `https://ide.mma.gob.cl/geoserver/{Workspace}/wfs` | yes | d, a (saturated zones), b |
| **SNIFA `UF_Instrumentos.csv`** | SMA | 34,009 rows covering 22,515 regulated facilities, 22,265 of them with coordinates. Columns include `Nombre`, `RegionNombre`, `ComunaNombre`, `Latitud`, `Longitud`, `CategoriaEconomicaNombre`, `IdSea` (the SEIA expediente id), `SiglaInstrumento` (RCA, NE, PPDA…), `LinkDocumentoExterno` (SEIA ficha), `FechaActualizacion` | CSV, WGS84 | Landing page in Sources. Direct, 13 MB: `https://drive.google.com/uc?export=download&id=1kihw_FskVY4bVLCBHyHn22MrA2en4cy4` | yes. Refreshed daily (2026-12-05) | Projects already approved nearby (cumulative context) |
| SMA IDE `Patrimonio_cultural` | SMA, republishing CONADI | Layer 0: indigenous communities (4,311 points; RNAI March 2024; excludes Araucanía and Los Lagos; it has an address field, do not use it). Layer 1: ADI 2024, all 11 official ADIs (`NOMBRE`, `ETNIA`, `HA`, `REGION`, `COMUNAS`). Layer 2: Catastro de Tierras y Aguas Indígenas 2022, títulos de merced (2,916 polygons, Biobío to Los Ríos; `COMUNIDAD`, `TM`) | MapServer, 4326, JSON | `https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/Patrimonio_cultural/MapServer` | yes (`distance` and `units=esriSRUnit_Meter`) | c, d |
| ECMPO (coastal marine spaces of indigenous peoples) | SMA, republishing SUBPESCA | 147 polygons with name, status (`ESTADO`), decree, commune and hectares. `SOLICITANT` may hold personal names: drop it | MapServer | `https://ideserver.sma.gob.cl/arcgis/rest/services/IDE/Otras_bajo_proteccion/MapServer/4` | yes | c |
| **e-SEIA KMZ export** | SEA | 29,368 SEIA projects as points, with instrument and status (see the first trap above) | KMZ | `https://seia.sea.gob.cl/mapa/generarKMZ.php?validado=1` (session search first) | yes | Projects already filed nearby, all statuses |
| SMA IDE, other services | SMA | `Areas_proteccion_oficial2` (SNASPE, Ramsar, urban wetlands, CMN points), `Otras_bajo_proteccion` (ECMPO, private protected areas), `UF_total` (23,948), `Energia` | MapServer | same root | yes | d, f |
| **CMN official monuments** | CMN | Polygons for monumentos históricos, zonas típicas and santuarios (734); official points (1,438); archaeological monuments 2025 (4,718) | FeatureServer, `outSR=4326` works | `https://services2.arcgis.com/mQ0T5ijzGExuCc9o/arcgis/rest/services/Polígonos_Oficiales_Monumentos_Nacionales_1/FeatureServer/0`, `…/Puntos_Oficiales_Monumentos_Nacionales_(Vista)/FeatureServer/0`, `…/monumentos_arqueo_2025/FeatureServer` | yes (a 500 m buffer around central Santiago returned zonas típicas with decree links) | f |
| IDE Energía | Ministerio de Energía | Power plants by technology, substations (1,217), transmission lines (1,128), pipelines, fuel stations, renewable potential | FeatureServer, `f=geojson` works | `https://ide-energia.minenergia.cl/server/rest/services/IDE_Energia/Visor_IDE_Energía/FeatureServer` | yes. Field `FECH_ACT` about 2026-06-30 | Context (no art. 11 letter) |
| SERNAGEOMIN tailings 2026 | SERNAGEOMIN | 839 tailings deposits with status and resource | FeatureServer, 3857 | `https://services1.arcgis.com/OyjvVdFTl5hfSdX3/arcgis/rest/services/Catastro_Relaves_Dashboard/FeatureServer/30` (points), `/31` (polygons) | yes. Nov 2026 | a |
| SERNAGEOMIN mining concessions | SERNAGEOMIN | Pertenencia, Concesión, Demasía | MapServer, WGS84 | `https://arcgisawa.sernageomin.cl/server/rest/services/VIEW_WGS84/MapServer` | directory only | Context |
| CONAF land use and vegetation (via CIREN) | CONAF / CIREN | Land-use polygons by region (2014-2024 vintages), with a `nom_snaspe` field | MapServer, 3857 | `https://esri.ciren.cl/server/rest/services/USOS_DE_LA_TIERRA__CONAF/MapServer/{0-19}` | yes | b |
| CONAF wildfires (via CIREN) | CONAF / CIREN | Fire ignition points by season, 2010-2025 (no burnt-area polygons) | MapServer | `https://esri.ciren.cl/server/rest/services/INCENDIOS_FORESTALES/MapServer/16` | yes | Risk context |
| ARClim | MMA | Climate-risk indicators by commune | JSON/GeoJSON API, no key | `https://arclim.mma.gob.cl/api/attributos/comunas/`, `/api/datos/comunas/json/?attributes=…` | yes (`/api/capas/` returns 404) | Climate context |
| SINCA | MMA | Air-quality stations with lat/lon and live PM2.5 | JSON, undocumented | `https://sinca.mma.gob.cl/index.php/json/listadomapa2k19/` (1.5 MB) | yes | a |

## Threatened species: the GBIF + RCE join

- **The official list (RCE).**
  - File: `https://clasificacionespecies.mma.gob.cl/wp-content/uploads/2026/10/NominaDeEspecies_SegunEstadoConservacion-Chile_actualizado_20mProcesoRCE_20octubre2026.xlsx`.
  - Contents: about 1,616 species, with scientific and common names, taxonomy, endemism, a
    0/1 presence column per region, the current category with its source (RCE, Caza, Libros
    Rojos) and the decree.
  - Dated 2026-10-20 (RCE process 20). No licence is stated. Tested.
- **GBIF occurrences.**
  - Query: `https://api.gbif.org/v1/occurrence/search?geoDistance=<lat>,<lon>,<X>km&hasCoordinate=true&facet=speciesKey`,
    then resolve each name with `/v1/species/{key}`. Tested: 10 km around central Santiago
    returned 565 records.
  - Caveats:
    - The `iucnRedListCategory` filter uses the **global** IUCN category, not Chile's RCE.
    - Coordinate uncertainty can reach tens of kilometres, so filter on
      `coordinateUncertaintyInMeters`.
    - Licences are per record (CC0, CC-BY or CC-BY-NC): attribute GBIF.
- **The join.** Match GBIF names to the RCE scientific names; synonyms will be missed. Flag
  species in categories CR, EN or VU. As a fallback, list the RCE species marked present in the
  point's region.
- **Avoid:**
  - SMA `IDE/Biodiversidad/MapServer/0` "Especímenes – MMA": points with no category field,
    exotic species included, and buffer queries fail with error 400.
  - SIMBIO, which returns 503.
  - IUCN range maps: registration is required and redistribution is not allowed.

## Recommended for a 24-hour build

1. **One server-side check per layer at the user's point.** Query MMA WFS `DWITHIN` on
   `snaspe`, `santuarios_de_la_naturaleza`, `sitios_prioritarios_ley_n19300`,
   `humedales_urbanos_declarados`, `sitios_ramsar` and the plan zones. Add the CMN polygons,
   SMA `Patrimonio_cultural` layers 0-2, tailings, and energy. Return "within X m of …"
   together with the art. 11 letter.
2. **Load the e-SEIA KMZ at startup** as the "SEIA projects nearby" layer: it covers every
   status. Keep only the id, name, style and coordinates. Link out to
   `https://seia.sea.gob.cl/mapa/info.php?id=<id>`, but never scrape or cache that page: it
   names the titular. Add the SNIFA CSV for regulated facilities and their instruments in force.
3. **Cache every response.** The ArcGIS Online services are fast; the ministries' own servers
   are not always up.
4. **Do not republish personal data.** Drop these fields at ingestion:
   - the titular on e-SEIA pages;
   - the SNIFA `Nombre` when the facility belongs to a natural person;
   - the ECMPO `SOLICITANT`;
   - the address in layer 0 of `Patrimonio_cultural`.

   Show only what the analysis needs.
