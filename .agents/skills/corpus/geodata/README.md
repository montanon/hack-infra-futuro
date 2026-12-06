# Geodata (Chile)

| Question | Read |
|---|---|
| Which source for regions, communes, census manzanas and urban limits; CUT codes; CRS; basemaps | [boundaries-and-census.md](boundaries-and-census.md) |
| Cuencas, subcuencas, acuíferos, escasez hídrica, water rights, glaciers, wetlands, hydrometric stations | [water.md](water.md) |
| Protected areas, priority sites, wetlands, indigenous areas, heritage, every SEIA project with coordinates (all statuses), threatened species, tailings, energy, air quality; which Ley 19.300 art. 11 letter each supports | [environment-seia.md](environment-seia.md) |
| Which official source to use for protected/conservation areas (SNAP, ex SNASPE) and indigenous communities; formats, CRS, licence, PostGIS load test; why the SEA seed catalog is not one | [conservation-indigenous.md](conservation-indigenous.md) |
| PRC/PRMS zoning and permitted uses, urban limits, campamentos, indicators, health and schools, GTFS, roads | [urban-planning.md](urban-planning.md) |
| Tsunami, volcanic, wildfire and landslide layers, climate risk by commune, DEM and satellite imagery | [hazards-and-imagery.md](hazards-and-imagery.md) |
| Conversion commands, ArcGIS REST and WFS querying, storage choice for this repo, MapLibre and basemaps, licences | [tooling.md](tooling.md) |
| Which downloaded file (in `data/seia/geodata/`) answers which need, with feature counts | [layers-index.md](layers-index.md) |
| Which official source serves protected/conservation areas and indigenous communities, in what format, CRS and licence, and whether it loads into PostGIS today | [conservation-indigenous.md](conservation-indigenous.md) |

Open spatial data for Chile, researched on 2026-12-05 for Track 01 (Ciudades y Territorio).
Every endpoint marked *tested* answered a script on that day. Government servers are slow and
unreliable: **download or cache what the demo needs, and never depend on a live government
server during judging.**

**The data is already downloaded** (about 2 GB, 2026-12-05) in the private data repo
`montanon/seia-benchmark-data`, folder `geodata/`. You need access to that repo (ask its
owner) and git-lfs (`brew install git-lfs && git lfs install`, once). From this repo, to fetch
only the geodata:

    GIT_LFS_SKIP_SMUDGE=1 git submodule update --init data/seia
    cd data/seia && GIT_LFS_SKIP_SMUDGE=1 git checkout main && git lfs pull --include "geodata/**"

GeoJSON in EPSG:4326 is in
`layers/`; files as published are in `raw/`; licences and credit lines are in `SOURCES.md`. Keep
it out of this public repo. **Which file answers which need: [layers-index.md](layers-index.md).**
Refresh or rebuild it with `uv run python -m scripts.geodata_download [manifest id prefix …]`
(HIF-10; the sources are in `scripts/geodata/manifest.json`).

## Start here: the shortest path to a demo

| Need | Use | File |
|---|---|---|
| Communes, regions, census zones and manzanas with population counts | INE Censo 2024 GeoPackage per region (public bucket), or its FeatureServer | [boundaries-and-census.md](boundaries-and-census.md) |
| "Which zone is this point in, and which uses are allowed?" | MINVU GeoIDE `IPT` services (PRMS, and the PRC for each region), queried by point | [urban-planning.md](urban-planning.md) |
| "Which basin is this point in?" | DGA Mapoteca `SubSubCuencas_BNA` shapefile (5 MB) | [water.md](water.md) |
| "Is it near a protected area, wetland, heritage site or indigenous area?" (Ley 19.300 art. 11) | MMA GeoServer WFS (`DWITHIN`), CMN polygons, SMA IDE | [environment-seia.md](environment-seia.md) |
| Every SEIA project with coordinates, instrument and status (29,368) | e-SEIA KMZ export, after a session search; SNIFA CSV for regulated facilities | [environment-seia.md](environment-seia.md) |
| Building norms (constructibility, height, density) for a zone | Structured for 5 communes; elsewhere the ordinance PDF via the Portal IPT API | [urban-planning.md](urban-planning.md) |
| Threatened species near a point | GBIF occurrences joined to the MMA RCE list | [environment-seia.md](environment-seia.md) |
| Tsunami, volcanic and wildfire threat | SENAPRED FeatureServers; MINVU copies | [hazards-and-imagery.md](hazards-and-imagery.md) |
| A basemap without an API key, and how to load and query all of this | OpenFreeMap with MapLibre; a shapely STRtree in the backend | [tooling.md](tooling.md) |

## Traps that apply to every source

- **Many coordinate systems.** Sources come in:
  - EPSG:4674 (INE)
  - 5360, 5361 and 9184 (SIRGAS-Chile)
  - 32719 (UTM 19S, even for areas in zone 18)
  - 3857 (BCN, MINVU on ArcGIS Online)
  - PSAD56 or SAD69 (older water-rights records)

  Always request `outSR=4326` or reproject. Buffer in metres in a projected CRS, never in degrees.
- **ArcGIS servers return 1,000 to 2,000 records per request.** Page with `resultOffset` and
  `orderByFields=OBJECTID`. Older servers (MOP 10.2, SMA 10.3) reject `f=geojson`, so use `f=json`.
- **Commune codes (CUT) are stored differently.** INE files store them as integers; other
  sources use zero-padded strings. Join on a five-character zero-padded string. In 2018 the
  Ñuble communes moved from 084xx to 161xx-163xx.
- **Not every source has 346 communes.** INE 2024 has 345 (no Antártica); BCN includes a
  "Zona sin demarcar".
- **Send an honest, descriptive `User-Agent`; never disguise a script as a browser** (team
  rule).
  - Some hosts refuse the *default* User-Agent of curl and urllib: bcn.cl (401),
    sea.gob.cl (500), snia.mop.gob.cl (403). With
    `hack-infra-futuro-geodata/0.1 (+https://github.com/montanon/hack-infra-futuro)`, all of
    them answer (checked 2026-12-05).
  - shoa.cl refuses even an honest script (403): its pages are browser-only, so a person
    reads them.
- **Several MINVU FeatureServers allow anonymous edits.** Only ever send GET queries.
- **Licences.** INE is CC BY-SA 4.0, which is share-alike on derived data we publish. Most
  ministries state no licence and describe their layers only as "referencial". Credit every
  source in the app; see [tooling.md](tooling.md).
