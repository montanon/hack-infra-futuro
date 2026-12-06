# Visual inspiration for the demo
- Sources: every URL cited inline below (all opened 2026-12-03); isometric.nyc writeup http://cannoneyed.com/projects/isometric-nyc; deck.gl showcase https://deck.gl/showcase; OpenFreeMap https://openfreemap.org; Mapterhorn https://mapterhorn.com
- Last verified: 2026-12-04
- Confidence: second-hand

Curated research on impressive web visualizations for the demo, collected for ~19.5 build
hours on React + Vite + strict TypeScript. Data assumed georeferenced by region/comuna with
statuses and dates (SEIA-style), so map + timeline are the natural axes.

## 1. The "tiny isometric city" movement (the Platanus team's references)

Mapas pixel-art isométricos generados con modelos de imagen, tile a tile.

| Referencia | Qué es | Cómo se hizo |
|---|---|---|
| isometric.nyc | Giant isometric pixel-art map of NYC, by Andy Coenen | Google Maps 3D Tiles API → orthographic "whitebox" renders → Nano Banana paints each tile → Qwen/Image-Edit LoRA fine-tuned on Oxen.ai (~40 examples, ~200 img/h, <$3/h) → ~40k tiles in a zoom pyramid. Open source: https://github.com/cannoneyed/isometric-nyc . Writeup: http://cannoneyed.com/projects/isometric-nyc · Show HN: https://news.ycombinator.com/item?id=46721802 |
| tinyrj.com | Same recipe for Rio de Janeiro, by @xthomasms | Interactive variant: user picks tiles and an agent (Codex) paints them on demand, RunPod backend. Siblings: https://tinylasvegas.com , https://tinygyn.com . Includes "Tiny RJ Radio" CRT aesthetic and a drivable car. https://tinyrj.com |
| Rome by @dom_gag_96 | Living version: real buses/trams on real lines, TomTom traffic, Open-Meteo weather, night mode with 47k street lamps | 112k OSM buildings + Codex painting, 1,324 windows, 3 days. Described in https://pasqualepillitteri.it/en/news/33616/isometric-city-maps-made-with-ai |
| Pixel-art gaussian splats | Real orbitable 3D drawn as pixel art (surfels, palette, dither, outlines) | Clone-and-run: https://github.com/cobanov/pixelart-gaussiansplat (Vite + three.js + Spark, scenes in code, GLB converter). Also https://github.com/iamvillain/SyntaxSplat , https://github.com/xikhar/splat-shader-demo , https://bitsplat.mintlify.site , https://blobscape.dev/experiments/splat-to-sprite/ |
| Pixel-art stacking (cars) | Sprite stacking: N rotated 2D slices stacked = fake 3D, no WebGL | https://projects.lukezhang.si/sprite-stack/ (drivable car, WASD) · https://www.emergentmind.com/visualizations/sprite-stacking (cozy town, day/night, has a ready-to-paste agent prompt) · https://aasprite.com/iso/ (WebGL2 lib + iso tilemap) · https://f40-stack-3euyxc4f.sauna.new/ · https://www.8x.gg/apps/wbfhwLWj09O7-iRO . Agent SKILL for it: https://raw.githubusercontent.com/danielwh2/sprite-stacking/main/skills/sprite-stacking/SKILL.md |

Key lesson from isometric.nyc: the whole pipeline (GIS renderer, prompting, stitching,
zoom pyramid) was written by coding agents. A "tiny city" of a Chilean comuna is buildable,
but generating thousands of tiles takes GPU hours/days → pre-generate BEFORE the event.

## 2. 3D maps — the most feasible route with Chilean data

All free, no API keys:

| Piece | What it gives |
|---|---|
| MapLibre GL JS (`maplibre-gl`) | Map engine: pitch/3D, globe projection, sky/atmosphere. https://maplibre.org/maplibre-gl-js/docs/examples/3d-terrain/ |
| OpenFreeMap | Free OSM vector tiles, no key/registration, bundled "3D" style: `https://tiles.openfreemap.org/styles/liberty` · https://openfreemap.org |
| Mapterhorn | Free global 30m terrain tiles (covers Chile), no key → real 3D terrain in MapLibre · https://mapterhorn.com |
| deck.gl | The "wow" layers: TripsLayer (animated paths with trails), HexagonLayer, ArcLayer, HeatmapLayer, ScatterplotLayer. https://deck.gl/showcase · https://deck.gl/docs/api-reference/geo-layers/trips-layer |
| maplibre-gl-splat | Georeferenced gaussian splats ON the map (.ply/.spz/.ksplat, React components) — direct bridge to the splat inspiration. https://registry.npmjs.org/maplibre-gl-splat |

Direct precedent: Platanus Hack 26 Bogotá team **PULSE** used deck.gl + MapLibre to visualize
emergencies over Cali with Voronoi cells and dispatch animations:
https://hack.platan.us/26-co/vote/pulse . Same civic-data-on-map pattern.

Chile geodata:
- https://github.com/caracena/chile-geojson — GeoJSON of the 16 regions and comunas
- https://github.com/fcortes/Chile-GeoJSON — regenerated from official BCN shapefiles
- https://arcgiswebad.bcn.cl/arcgis/rest/services/tematico/Comunas_Generalizadas/MapServer/0 — official BCN service, answers geoJSON
- https://github.com/robsalasco/censo_2017_geojson_chile — census boundaries
- https://tgb.cl/comunas/ — CUT codes, CSV/JSON (comuna → code mapping)

## 3. Pure 3D (React Three Fiber) and splats

- R3F + drei + @react-three/postprocessing is the standard path. Categorized showcase: https://threejsresources.com/react-three-fiber/examples
- Splats in React: @speridlabs/visus (`<Splat plyUrl>` in R3F, https://registry.npmjs.org/@speridlabs%2Fvisus), https://github.com/AlfredoChavez/Splatz (embeddable viewer), https://github.com/MicroPasts/splat-viewer (viewer with HUD and share-links). Common engine: Spark (sparkjs.dev, PlayCanvas).
- Getting an own splat in minutes: scan an object with Scaniverse or Polycam on a phone → export .ply/.spz → drop into the viewer.
- Top-end inspiration: https://bruno-simon.com/ (Awwwards SOTY 2019, drivable car portfolio; 2025 rewrite WebGPU+TSL, MIT code on GitHub) · The Monolith: https://uiuxshowcase.com/resources/the-monolith/ · Atelier Vivance scroll-film: https://discourse.threejs.org/t/atelier-vivance-a-studio-site-that-plays-as-one-continuous-scroll-film-r3f-gpu-dust-field-stable-fluids/94462

## 4. Timelines, processes and "trámites"

The SEIA is a staged pipeline (Admisión → Calificación → ICSARA → RCA...): it reads better
as an animated process than as a historical timeline.

- React Flow (`@xyflow/react`) — standard for navigable node graphs/pipelines: zoom, minimap, custom nodes. Serpentine-timeline and BPMN examples exist.
- d3-sankey / echarts sankey — for "how many projects reach each outcome" (approved/rejected/desisted by sector).
- Knight Lab TimelineJS — classic timeline in minutes: https://timeline.knightlab.com/
- Gold reference for "trámite visualizado": *I Want a Better Catastrophe* — giant interactive flowchart, IIB Award gold 2025, narrative + free-explore modes: https://www.fh-potsdam.de/en/news-media/news/interactive-flowchart-wins-gold-information-beautiful-awards
- More timelines: https://timelinesrevisited.github.io/supplemental/gallery/ (academic design gallery) · https://simile-widgets.org/timeline/

## 5. Scrollytelling

Good format if the demo is narrated (3-minute pitch):

- React libs: @bsmnt/scrollytelling (componentized over GSAP ScrollTrigger, https://github.com/basementstudio/scrollytelling), react-scrollama (The Pudding's sticky-graphic pattern, https://github.com/squirrelsquirrel78/react-scrollama), gsap + @gsap/react.
- School: https://pudding.cool/ and https://scrollytell.ing/ — technical breakdowns of how each Pudding effect is built (sticky pinning, reveals, progressive dataset filtering).
- Applicable Pudding pattern: start with ALL projects as dots and filter them visually on scroll ("of 7,000, only 21 reach...").

## 6. Visualizing the agent working (agent-track relevant)

- AgentPrism (Evil Martians) — React components for agent traces: span tree, tool calls, hierarchical timeline; https://github.com/evilmartians/agent-prism
- agent-trace-vis (Google PAIR) — multi-lane timeline: conversation / thinking / tool calls / files, side-by-side compare; https://github.com/PAIR-code/agent-trace-vis
- agentviz and claude-trace-replay — video-style replay of agent sessions; https://github.com/arv100kri/agentviz · https://github.com/harrylettering/claude-trace-replay

## 7. Iconic pieces and galleries to keep mining

Pieces: https://earth.nullschool.net (live global wind, open source) · https://radio.garden (one gesture: spin the globe) · https://windy.com · https://neal.fun (The Deep Sea, Size of Space — Neal's lesson: a small idea understood before the first click) · NASA Eyes on the Solar System (three.js) · 100,000 Stars · LightningMaps · OneZoom.

Chilean civic work: https://interactivo.latercera.com/tu-match-electoral/ (electoral match, ideological map) · "Chile Visualizado" by Unholster (dictatorship victims map) · CIPER zonas ocupadas https://www.ciperchile.cl/2021/04/20/zonas-ocupadas-se-duplicaron-en-una-decada-territorios-dominados-por-el-narco-en-la-region-metropolitana-pasaron-de-80-a-174/ · INE Galería de Mapas.

Galleries: https://deck.gl/showcase · https://makewithmaplibre.com/demos/ (all keyless, with code) · https://codethatmoves.com/maps/ (hidden gem: map/globe/orbit demos with labeled stacks) · https://geolibre.app/demos/ (Manhattan building itself year by year with a time-slider — directly applicable to "Santiago being built") · https://www.awwwards.com/websites/webgl/ · https://threejsresources.com/showcase/technologies/react-three-fiber · https://informationisbeautiful.net/2025/information-is-beautiful-awards-winners/ · discourse.threejs.org #showcase · github.com/simsieg/awesome-maps.

## 8. Recommendation for the 19.5 hours

Wow-per-hour, ordered:

1. **3D map of Chile/Santiago** (2-4h): MapLibre + OpenFreeMap dark style + Mapterhorn terrain + deck.gl ScatterplotLayer/HexagonLayer with projects by comuna, colored by status. The PULSE-proven path, all free without keys.
2. **Expediente as animated process** (2-3h): React Flow with the stages lighting up, or a custom stepper with framer-motion. Steal the narrative pattern of *I Want a Better Catastrophe*.
3. **One pre-generated "tiny" piece** (pre-hackathon): sprite-stack of an object (car/building — the danielwh2 SKILL does it in one agent session) or a Scaniverse splat mounted with @speridlabs/visus. Generating isometric.nyc-style tiles for a comuna is viable only BEFORE Saturday (~GPU hours, not code hours).
4. **If time remains:** TripsLayer animating the expediente's "journey" between services, or maplibre-gl-splat with a georeferenced splat on the terrain.

Not recommended inside 19.5h: training the tile LoRA during the event, CesiumJS (heavier
without gain), Mapbox/Google (keys/billing), full scrollytelling (eats narrative hours).

Single verified risk: OpenFreeMap/Mapterhorn depend on external services — download the
PMTiles extract for Chile before the event as an offline fallback.

## 9. Deep dive: full-Chile SEIA map (researched 2026-12-04)

**Format:** dark MapLibre globe (OpenFreeMap dark/liberty + Mapterhorn 30m terrain). Chile's
4,300km vertical strip is the narrative axis: camera flies north→south, Andes extrude in 3D,
projects light up as hexagons/dots by status or sector. Views: (1) whole-country
HexagonLayer/ScatterplotLayer of ~10-15k historical projects (trivial for deck.gl); (2)
time-slider 1997→2026 ("Manhattan being built" effect); (3) flyTo comuna → expediente card +
agent Q&A → the "tiny" piece (splat or sprite-stack of ONE iconic site) appears on zoom.
Overlays: declared sacrifice zones; arcs for interregional projects (transmission lines).

**Official numbers for the pitch:** 91.6% of projects enter as DIA (2,179 in 2022–2026;
OECD: 94% in 2022; 87% of 68 in Quintero-Puchuncaví). 97.1% approval (2025, 368 qualified);
9.5% judicialized. Record 2024: US$72.3B entered; top sectors Energía 30%, Inmobiliarios
22%, Minería 13%. SEA already has a basic map panel (sea.gob.cl → "Información de Proyectos
Ingresados al SEIA") — the baseline to beat. INDH runs mapaconflictos.indh.cl (~127 active
conflicts, filterable) — state precedent + data source.

**Iconic projects to seed the map:** HidroAysén (Aysén, 5 dams, rejected 2014, dead 2017 —
biggest citizen movement "Patagonia sin represas"); Dominga (Coquimbo, US$3B mine+port,
~12yr spiral, Comité rejection annulled by tribunal Dec 2024); Pascua Lama (Atacama,
Barrick on glaciers, US$16M SMA fine, halted); sacrifice zones (Quintero-Puchuncaví,
Coronel, Mejillones, Tocopilla, Huasco); H2 Magallanes (US$16B, 616 turbines, EIA in
qualification since 2025-05) + HNH US$11B + INNA US$10B Antofagasta; data centers (23
approved since 2011; Google Cerrillos RCA partially revoked 2024; DS30/2023 diesel
threshold now exempts most — "evaluation being dismantled" narrative).

**SEIA problems documented by academia/state → features:** DIA self-screening loophole
(OECD 2024) → agent "did this deserve an EIA?" checks DIA vs art. 11 ECC; no cumulative
assessment (Navea & Oyarzún 2025) → the map IS the cumulative view + saturated-zone
overlay; non-binding late participation, 60/20-day windows ("susurros al viento" doctrine)
→ PAC radar alerting nearby projects + plain-language EIA summaries + assisted
observations; information asymmetry (OECD) → agent Q&A over the expediente; monitoring and
communication weakest (44%/20%, T&F 2022) → post-RCA view vs SNIFA/SMA enforcement data;
political influence in Comité de Ministros (OECD/Chile Transparente) → reclamación layer;
PCPI overloaded (LyD 2017) → indigenous consultation layer; fragmented no-API data → the
agent-ready interface itself (track fit, pre-kickoff wording: "datos públicos que nadie puede consultar"; since the
kickoff this fits Track 01 "Datos desconectados", see `tracks.md`).

**Three personas = the "complete" project:** citizen (radar + LLM-assisted observations
inside the legal window), industry (pertinencia/instrument pre-check before spending
US$10M on an EIA), state/academia (cumulative analytics + transparency) — same map for all.

**19.5h plan:** globe map with real comuna data (2-4h) → expediente card with agent
explain+Q&A (3-4h) → PAC radar over 2-3 curated iconic cases (2h) → outcome sankey if time
remains. Pixel-art piece: ONE pre-generated splat/sprite-stack of an iconic site (Quintero
bay or La Higuera) on zoom — the pitch's "wow" moment.

## 10. Spike findings (ICK-13 / ICK-14 — landed as PRs #22 + #21)

Verified in code, 2026-12-04 (first-party):

- **MapLibre GL 6.19**: ESM-only, requires WebGL2; `sky` is a root style prop (setSky),
  not a layer. Globe projection chosen — flat Mercator renders 4,300 km Chile as a sliver.
  maplibre-gl adds ~292 kB gz → lazy `import()` if bundle weight matters. (6.20.0 existed
  but was <7 days old at spike time — skipped per dependency policy.)
- **deck.gl 9.4**: the MapLibre control is `MapLibreOverlay` (was `MapboxOverlay` in 8.x);
  `HexagonLayer` lives in `@deck.gl/aggregation-layers`. `@deck.gl/geo-layers` skipped —
  sole source of all 11 npm-audit vulnerabilities. `gpuAggregation:false` on HexagonLayer
  keeps per-bin `points` in pick info (GPU bins report counts only) — fine at this data size.
- **Integration contract now in the app**: `ChileMap({ onMapReady })` fires with the
  `maplibregl.Map` on `load` → `<ProjectOverlay map>` attaches a deck.gl overlay in
  "overlaid" mode and owns the points/density toggle + year slider → `ProjectCard` renders
  a `ProjectSelection` (single project or hexagon cluster of up to N).
- **Seeded data shape that works**: 53 comuna interior points (all 16 regions + capitals,
  computed from caracena/chile-geojson) + mulberry32 deterministic seed → 300 projects with
  official e-SEIA status/sector vocabulary. Swap the generator for real SEA data.
