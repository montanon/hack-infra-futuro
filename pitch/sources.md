# Pitch sources: every on-slide number and where it comes from

HIF-105. Research read on 2026-12-06. Every figure here is also written, with its context and
traps, in the corpus topic [`pitch/sources-economy/`](sources-economy/README.md)
(column "Corpus"). AGENTS.md rule 10: a number that is not in this file does not go on a slide.
The repository is public: all sources are public web pages.

**Confidence** follows the corpus: `official` (owner's own page or data), `second-hand` (a
report or press account of someone else's data, or our own calculation from official inputs),
`unverified` (our estimate or a lead). **"Our calc"** means we computed it from sourced inputs;
the slide must say so ("cálculo propio") or "equivale a".

## How to word it on a slide (rules from the research)

1. **No official share of GDP exists.** The SEA reports declared capex of projects, spread over years;
   GDP is one year. Write "equivale a ~28% del PIB", never "es el 28% de la economía".
2. **Delay cost is a range, not a number.** Show "US$1.300 M (U. de Chile, 2025, parcial) a US$2.960 M (USS, 2025)".
3. **Legal days are días hábiles and the clock stops while the titular answers.** Compare real
   days only with the data's own baseline; say "plazo legal: 120 días hábiles" next to "790 días corridos".
4. **Dominga is contested**: "rechazado por el Comité de Ministros en 2025; la empresa disputa la decisión".
   It is **13 años** since filing (2013-09-13), not 12.
5. **Our savings are a model** ("estimación"), with the formula and three inputs on screen.

## A. The SEIA in numbers (scene 3)

| ID | Candidate on-slide figure | Value | What it measures exactly | Source (title) | URL | Date | Conf. | Corpus |
|---|---|---|---|---|---|---|---|---|
| N1 | Investment approved in 2025 | **US$41.530 M**, 356 projects | Declared capex of projects with a favourable RCA, calendar 2025; record since 1993 | SEA cierra 2025 con récord histórico: aprobación ambiental supera USD$41.500 millones | https://www.sea.gob.cl/noticias/sea-cierra-2025-con-record-historico-aprobacion-ambiental-supera-usd41500-millones | 2026-01-05 | official | seia-investment |
| N2 | Investment submitted in 2024 | **US$72.310 M**, 561 projects (to 2024-12-27) | Declared capex of projects filed in the year; highest since 2010 | SEIA cierra el 2024 con el mayor monto de inversión en 14 años (SEA page, quoting La Segunda) | https://www.sea.gob.cl/noticias/seia-cierra-el-2024-con-el-mayor-monto-de-inversion-en-14-anos | 2024-12-31 | second-hand | seia-investment |
| N3 | Waiting for a verdict now | **US$99.793 M**, 373 projects | Declared capex of projects in evaluation on 2026-07-29 | SEA aprobó en menos de cinco meses casi US$20 mil millones (BioBioChile, on the SEA Cuenta Pública) | https://www.biobiochile.cl/noticias/economia/actualidad-economica/2026/07/30/sea-aprobo-en-menos-de-cinco-meses-casi-us20-mil-millones-en-inversiones.shtml | 2026-07-30 | second-hand | seia-investment |
| N3b | Same stock a year earlier | "about **US$108.000 M**" | In evaluation, July 2025 | SEA destaca aprobación de proyectos por más de US$20.500 millones en 2024 | https://www.sea.gob.cl/noticias/sea-destaca-aprobacion-de-proyectos-por-mas-de-us20500-millones-en-2024 | 2025-07-02 | official | seia-investment |
| N9 | Awaiting environmental approval vs GDP (third party) | **≈ 25%** of GDP | J.P. Morgan chief economist for the Southern Cone (Diego Pereira): almost US$93.000 M awaiting environmental approval, "cerca de 25% del PIB"; the bank's own computation, GDP basis not stated | Ex-Ante, "JP Morgan: US$ 93.000 millones en proyectos están detenidos en el sistema de permisos ambientales" (summarises the bank's report, linked there) | https://www.ex-ante.cl/economia/jp-morgan-us-93-000-millones-en-proyectos-estan-detenidos-en-el-sistema-de-permisos-ambientales/ | 2026-02-09 | second-hand | seia-investment |
| B1 | Replay of real expedientes through the SEIA kernel | **142 of 180** real steps accepted (79%): Cerrillos 63/83, ST5 51/69, EDCSCL11 28/28; final state equals the real outcome in **2 of 3** cases (ST5 stops at adenda review: PAC requests not modelled) | Our measurement: `uv run python -m scripts.seia_replay.replay`, run 2026-12-06 on origin/dev (replay by HIF-103); accepted + rejected steps only, skipped documents (forwards, minutes) not counted; Kimal-Lo Aguirre has no manifest in this run | evidence/replay-2026-12-06.txt; public e-SEIA documents | https://seia.sea.gob.cl/ | 2026-12-06 | own measurement | n/a |
| N4 | In evaluation vs GDP | **≈ 28%** of 2025 GDP | 99.793 / 357.371 (our calc). Capex vs one year of output | N3 + World Bank API, GDP current US$ 2025 = 357.371 M | https://api.worldbank.org/v2/country/CHL/indicator/NY.GDP.MKTP.CD?format=json&date=2022:2025 | 2026-11-11 (WB update) | second-hand (our calc) | seia-investment |
| N5 | Submitted 2024 vs GDP | **≈ 22%** of 2024 GDP | 72.310 / 329.261 (our calc) | N2 + World Bank API, GDP 2024 = 329.261 M | same | 2026-11-11 | second-hand (our calc) | seia-investment |
| N6 | Approved 2025 vs GDP | **≈ 12%** of 2025 GDP | 41.530 / 357.371 (our calc) | N1 + World Bank | same | 2026-11-11 | second-hand (our calc) | seia-investment |
| N7 | Projects approved by the Coevas, 2024 | **297 of 318** voted (93%); 21 rejected | Regional commissions' votes | SEIA cierra el 2024... (as N2) | same as N2 | 2024-12-31 | second-hand | seia-investment |
| N8 | Challenged projects hold a quarter of the capex | 110 projects (5.6%) = **26,4%** of approved capex, about US$23.000 M (2019-2023, 1.978 projects, US$87.000 M) | Approved projects that were appealed or challenged | CNEP advierte que permisos ambientales y judicialización de proyectos frenan productividad (El Mostrador, talk at the OECD Global Forum on Productivity) | https://www.elmostrador.cl/noticias/pais/2026/10/19/cnep-advierte-que-permisos-ambientales-y-judicializacion-de-proyectos-frenan-productividad-en-chile/ | 2026-10-19 | second-hand | seia-investment |

## B. Time against the legal deadline (scene 3, process animation)

| ID | Candidate figure | Value | What it measures exactly | Source (title) | URL | Date | Conf. | Corpus |
|---|---|---|---|---|---|---|---|---|
| T1 | Legal deadline | DIA **60 días hábiles** (+30); EIA **120 días hábiles** (+60) | Evaluation period in Ley 19.300 arts. 15-19; the clock stops during suspensions | SEA: ¿Cuál es el proceso de evaluación de impacto ambiental? (and Ley 19.300) | https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental | read 2026-12-05 | official | seia/procedure |
| T2 | Real time, EIA | **790 días** (2025) | Average processing time, calendar days, USS definition | Informe USS: Permisología le costó a Chile casi US$3 mil millones | https://www.uss.cl/noticias/uss-costo-permisologia-chile/ | 2026-05-19 | second-hand | permitting-delays |
| T3 | Real time, DIA | **304 días** (2025) | Same, DIAs | same | same | 2026-05-19 | second-hand | permitting-delays |
| T4 | Record quarter | **421 días**, Q1 2026; historic average 232 | Average of all projects, all instruments | same | same | 2026-05-19 | second-hand | permitting-delays |
| T5 | EIA since 2008 | 355 → **1.175 días** (DIA 234 → 401) | Filing to RCA, approved or rejected, to June 2025 | Los permisos ambientales en Chile demoran casi cuatro veces más que en 2008 (Sofofa; data from Prisma). The title overstates: 3,3 times, not four | https://www.sofofa.cl/politicas-publicas/los-permisos-ambientales-en-chile-demoran-casi-cuatro-veces-mas-que-en-2008/ and https://prisma.sofofa.cl/articulos/tiempo-tramitacion | 2025-07-23 | second-hand | permitting-delays |
| T6 | Share of projects delayed | **77%** (2025); 72% of those in qualification on 2026-05-05 | Projects past their legal terms, USS definition | USS (as T2) | same | 2026-05-19 | second-hand | permitting-delays |
| T7 | Average approval time | **20,9 meses** in 2025 (18,8 in 2024) | Time to approval of projects approved in the year (CChC) | Autorización ambiental en Chile: aprobaciones suben, pero la demora llega a 21 meses (PaisLobo, quoting El Mercurio) | https://www.paislobo.cl/2026/01/autorizacion-ambiental-en-chile-aprobaciones-suben-pero-la-demora-llega-21-meses.html | 2026-01 | second-hand | permitting-delays |
| T8 | How much of the time is waiting for the titular | **69%** (ST5, DIA: 253 of 368 days) and **67%** (Kimal - Lo Aguirre, EIA: 497 of 744) | Suspension days over calendar days in the SEIA's Plazos view of two real expedientes; two cases, not a statistic | e-SEIA expedientes 2161802015 and 2160211381 (Plazos) | https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015 and ...id_expediente=2160211381 | read 2026-12-05 | official (our reading, N = 2) | seia/benchmark-cases, seia/benchmark-kimal-lo-aguirre |
| T9 | Participation adds time | **+159 días** (DIA), **+234** (EIA) | Projects with PAC against without | Sofofa Prisma: Tiempo de tramitación | https://prisma.sofofa.cl/articulos/tiempo-tramitacion | 2025-07 | second-hand | permitting-delays |
| T10 | Observations nobody needed | **660** discarded in 120 ICSARAs (114 projects), 5,5 per report | SEA's new "observaciones no consideradas" section, May 2025 to May 2026 | 165 organismos hicieron observaciones improcedentes en el SEIA (Sofofa Prisma) | https://prisma.sofofa.cl/articulos/observaciones-no-consideradas-en-el-seia | 2026-06 | second-hand | permitting-delays |

## C. What delay costs (scene 3)

| ID | Candidate figure | Value | What it measures exactly | Source (title) | URL | Date | Conf. | Corpus |
|---|---|---|---|---|---|---|---|---|
| C1 | Cost of delay, 2025 | **US$2.960 M**, "0,9% del PIB" (0,83% with 2025 GDP; our calc) | USS model: lost value of delayed SEIA projects, from investment, expected return, time and delay | USS (as T2) | https://www.uss.cl/noticias/uss-costo-permisologia-chile/ | 2026-05-19 | second-hand | permitting-delays |
| C2 | Lower estimate | **más de US$1.300 M** in 2025, "could reach 1% of GDP" | OTEI overcost from delays, partial year | Informe OTEI FEN U. de Chile: Permisología ambiental supera los US$ 1.300 millones en costo | https://fen.uchile.cl/informe-otei-fen-uchile-permisologia-ambiental-supera-los-us-1-300-millones-en-costo/ | 2025-08-07 | second-hand | permitting-delays |
| C3 | Cost trend | 0,2% (2022) → 0,58% (2023) → 0,7% (2024, US$2.200 M) → 0,9% (2025) | Same USS index, by year | USS 2024-05-23; USS 2025-06-06 | https://www.uss.cl/noticias/permisologia-chile/ and https://politicaspublicas.uss.cl/noticia/permisologia-le-costo-a-chile-us2-200-millones-y-freno-la-creacion-de-30-mil-empleos-permanentes/ | 2024-05 / 2025-06 | second-hand | permitting-delays |
| C4 | Investment stuck | **≈ US$61.000 M** in projects delayed on 2026-05-05 (72% of those in qualification) | Declared capex of delayed projects in evaluation | USS (as T2); CNN Chile version | https://www.cnnchile.com/negocios/permisologia-costo-chile-3-mil-millones-2025-empleos-bloqueados/ | 2026-05 | second-hand | permitting-delays |
| C5 | Jobs waiting | **≈ 40.000** in construction, 23.000 in operation, 11.000 at closure | USS projection if the delayed projects were approved | USS (as T2) | same as C1 | 2026-05-19 | second-hand | permitting-delays |
| A1 | SEIA projects in the platform | **30.002** projects (1.594 EIA, 28.408 DIA) | Every project point in the SEA's public map service, loaded into our app (`data/seed/seia/proyectos_seia.csv`) | SEA, ProyectosSEIA MapServer | https://arcgisv11.sea.gob.cl/server/rest/services/WEBServices/ProyectosSEIA/MapServer | 2026-12-02 (retrieved) | official | seia-data |
| P1 | Years in the SEIA, Planta de Producción de Sales de Potasio, SLM NX Uno de Peine | **16,4 años** (2009-02-20 → 2025-08-01) | EIA, filing date to qualification date (fields FECHA_PRESENTACION, FECHA_CALIFICACION), expediente 3569205; our subtraction | SEA, ProyectosSEIA MapServer (as A1) | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=3569205 | 2026-12-02 (retrieved) | official (our calc) | seia-data |
| P2 | Years in the SEIA, Terminal Cerros de Valparaíso TCVAL | **11,4 años** (2014-09-25 → 2026-03-03) | EIA, filing date to qualification date (fields FECHA_PRESENTACION, FECHA_CALIFICACION), expediente 2129815535; our subtraction | SEA, ProyectosSEIA MapServer (as A1) | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2129815535 | 2026-12-02 (retrieved) | official (our calc) | seia-data |
| P3 | Years in the SEIA, Proyecto Continuidad Operacional Cerro Colorado | **8,4 años** (2013-07-18 → 2021-12-28) | EIA, filing date to qualification date (fields FECHA_PRESENTACION, FECHA_CALIFICACION), expediente 8342382; our subtraction | SEA, ProyectosSEIA MapServer (as A1) | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=8342382 | 2026-12-02 (retrieved) | official (our calc) | seia-data |
| P4 | Years in the SEIA, Desarrollo Urbano Habitacional Maratué de Puchuncaví | **7,1 años** (2017-09-14 → 2024-10-15) | EIA, filing date to qualification date (fields FECHA_PRESENTACION, FECHA_CALIFICACION), expediente 2132710903; our subtraction | SEA, ProyectosSEIA MapServer (as A1) | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2132710903 | 2026-12-02 (retrieved) | official (our calc) | seia-data |
| P5 | Years in the SEIA, Embalse Punilla VIII Región del Bio Bio | **6,7 años** (2004-05-17 → 2011-01-11) | EIA, filing date to qualification date (fields FECHA_PRESENTACION, FECHA_CALIFICACION), expediente 6295; our subtraction | SEA, ProyectosSEIA MapServer (as A1) | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=6295 | 2026-12-02 (retrieved) | official (our calc) | seia-data |
| AG1 | Speed: SEA vs our agent | **53 días** (DIA filed 2024-04-11, first ICSARA 2024-06-03) vs **≈ 50 s** per agent run | Calendar days, our subtraction; agent: "sin duplicados" configuration, one call | e-SEIA expediente 2161802015 (corpus `seia/benchmark-cases.md` §2); `docs/research/hif-147-seia-evaluator-results.md` | https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2161802015 | 2026-12-06 | official (dates) + our measurement | agent-eval |
| AG2 | What the agent anticipates | **≈ 30 of 123** scorable observations of the first ICSARA on average over 4 runs (7/26 detectable, 23/97 expert judgement) = **1 de cada 4**; best run 38/123 (31 %) | Recall against the real ICSARA; ST5 is the **development case** (the prompt was tuned on it), not a clean test | `docs/research/hif-147-seia-evaluator-results.md` | (repository) | 2026-12-06 | our measurement, development case | agent-eval |
| AG3 | How much of what it says is right | precision **0,43** (formal) and **0,57** (clarifications): "cerca de la mitad" | Share of the agent's observations that match a real one | `docs/research/hif-147-seia-evaluator-results.md` | (repository) | 2026-12-06 | our measurement, development case | agent-eval |
| AG4 | Cost of one review | **≈ US$ 0,03** | Estimate from the model's official prices, one call without duplicates | `docs/research/hif-147-seia-evaluator-results.md` | (repository) | 2026-12-06 | our estimate | agent-eval |
| AG5 | First ICSARA of ST5 | **125** observations; **14** public services plus the SEA | Observation count and the bodies whose letters carry them | corpus `seia/benchmark-cases.md` §2, `seia/gold-st5-attribution.md` | https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf | 2026-12-06 | official (our count) | agent-eval |
| C6 | Not the SEIA | 7,3% of GDP (CEP) | All regulatory red tape reported by firms, not environmental permits. **Do not use as the SEIA's cost** | El costo económico de la permisología (CEP) | https://www.cepchile.cl/investigacion/el-costo-economico-de-la-permisologia/ | 2025-06 | second-hand | permitting-delays |

## D. Dominga (scene 2): dated facts

| ID | Fact | Date | Source (title) | URL | Conf. |
|---|---|---|---|---|---|
| D1 | EIA filed (Andes Iron) | **2013-09-13** | SEA: Concluye proceso de evaluación ambiental del proyecto "Dominga" | https://www.sea.gob.cl/noticias/concluye-proceso-de-evaluacion-ambiental-del-proyecto-dominga | official |
| D2 | Coeva Coquimbo rejects; 27 agencies, 3 PAC processes, **1.231** citizen observations | **2017-03-09** | same | same | official |
| D3 | Comité de Ministros confirms the rejection (3-2) | **2017-08-21** (the Ministry's 2023 note says "octubre", probably the written act) | La Tercera, "Para entender el controversial Proyecto Dominga"; DF 2017 | https://www.latercera.com/politica/noticia/para-entender-el-controversial-proyecto-dominga-los-hitos-en-mas-de-11-anos-de-historia/AEYITIAR25AI3AFI6Q43XI7ZRU/ | second-hand |
| D4 | Tribunal Ambiental upholds the company; back to the Coeva | **2021-04-16** | same | same | second-hand |
| D5 | Coeva Coquimbo approves 11-1 (RCA 161, 2021-08-24) | **2021-08-11** | same; CNN Chile cronología | https://www.cnnchile.com/negocios/dominga-13-anos-cuatro-rechazos-querella-cohecho-retiro-recursos-andes-iron/ | second-hand |
| D6 | Comité de Ministros rejects, unanimous | **2023-01-18** | Ministerio del Medio Ambiente: Comité de Ministros... resolvió la calificación ambiental del Proyecto Dominga | https://mma.gob.cl/comite-de-ministros-realizo-primera-sesion-del-ano-y-resolvio-la-calificacion-ambiental-del-proyecto-dominga/ | official |
| D7 | Tribunal annuls the 2023 decision; new vote in 15 days | **2024-12-09** | La Tercera, "Corte Suprema rechaza recursos..." | https://www.latercera.com/pulso/noticia/corte-suprema-rechaza-recursos-y-respalda-polemico-proyecto-dominga/ | second-hand |
| D8 | Comité (deputies) rejects again, unanimous | **2025-01-08** | same | same | second-hand |
| D9 | Supreme Court declares inadmissible the appeals; Andes Iron then withdraws its own (2026-09-25/28); the rejection stands | 2025-09-16; 2026-09 | Terram, "El incansable círculo vicioso de Dominga"; La Tercera 2026-09 | https://www.terram.cl/el-incansable-circulo-vicioso-de-dominga/ | second-hand |
| D10 | Size | **US$2.500 M** at filing; "cerca de US$3.000 M" now (company); 12 Mt iron and 150 kt copper concentrate a year | CNN Chile cronología | CNN link in D5 | second-hand |
| D11 | Counters | Comité rejections **3**; years since filing **13,2** (4.832 days on 2026-12-06); evaluation to first vote **3,5 años** (1.273 days) | our calc from D1-D8 | n/a | second-hand (our calc) |
| D12 | Company's claim | RCA valid; first works 2026-08-10. Opponents: no RCA. Show as a dispute | La Tercera 2026-09 | https://www.latercera.com/pulso/noticia/dominga-andes-iron-desiste-de-recursos-ante-la-suprema-y-apunta-a-destrabar-solicitudes-de-invalidacion/ | second-hand (company claim) |

## E. Coordinates (opening zoom)

| ID | Point | Latitude, longitude | Source | URL | Conf. |
|---|---|---|---|---|---|
| G1 | Mine site (Dominga sector) | **-29,3692, -71,1921** (29°22′09″ S, 71°11′31″ O) | Wikipedia (es) "Mina Dominga" infobox; OCMAL project 502 gives -29,37 / -71,19 | https://es.wikipedia.org/wiki/Mina_Dominga and https://mapa.conflictosmineros.net/ocmal_db-v2/proyecto/view/502 | second-hand (two sources agree) |
| G2 | Port area, Totoralillo Norte (hamlet) | -29,4942, -71,3268 | OpenStreetMap Nominatim node 248071196 (ODbL), read 2026-12-06 | https://nominatim.openstreetmap.org/search?q=Totoralillo+Norte,+La+Higuera,+Chile&format=json | second-hand |
| G3 | Midpoint of G1 and G2 (our calc), if the camera must show both | -29,4317, -71,2595; ~19 km between G1 and G2 | our calc | n/a | second-hand (our calc) |
| G4 | **Marker of the opening zoom: the SEA's own dataset point for Dominga** (project id 2128565332) | **-29,36283, -71,14452** | `packages/map-data/projects.json` (SEA e-SEIA export captured 2026-12-05, committed in this repo) | n/a (repo file) | official |
| G5 | La Higuera (commune centroid), map label only | -29,5116, -71,2015 | OpenStreetMap Nominatim relation 1588846 (ODbL), read 2026-12-06; corpus `economy/dominga.md` | https://nominatim.openstreetmap.org/ | second-hand |

G4 is 4,7 km from G1 (Wikipedia/OCMAL). The deck uses G4 because the demo clips click the same dataset point. Not checked against the EIA's own UTM coordinates in e-SEIA (automated fetch timed out). Good
to about 1 km. The flight can end on G1; the project's port is on the coast at G2.

## F. Savings model (scene 5): formula and inputs

`Ahorro anual ≈ C × σ × q`. Full text, traps and the cross-check in the corpus file [`savings-model`](sources-economy/savings-model.md).

| ID | Input | Value | Kind | Source |
|---|---|---|---|---|
| M1 | C, annual cost of delay | **US$2.960 M** | sourced (C1) | USS ICEP 2025, 2026-05-19 |
| M2 | σ, suspended share of the time | **0,68** (0,69 and 0,67) | sourced (T8), N = 2 | e-SEIA Plazos views |
| M3 | q, base: one check before filing | **13%** | derived from our labels (21% of ST5's observations, 12,8% of Kimal's, proportional effort: 33,5 of 253 days) | `seia/gold-st5-adenda.md`, `seia/gold-kimal-icsara1.md` (model-vs-model labels) |
| M4 | q, high: checks before filing and before each Adenda | **34%** (86 of 253 days, ST5) | derived, one case | `seia/gold-st5-adenda.md` |
| M5 | q, low | **0%** if no round disappears | derived | same |
| M6 | Result | **US$260 M** base, **US$680 M** high, **0** low, per year (≈ 0,07-0,19% of 2025 GDP) | our model: estimación | savings-model |
| M7 | Cross-check | I × r × (T × σ × q) / 365 with I = US$41.530 M (N1), T = 304 or 790 days (T2, T3), **r = 5% (assumption)**: US$153-1.039 M | assumption flagged | savings-model |
| M8 | Unit economics | 1 month of delay on a US$1.000 M project ≈ **US$4,2 M** at r = 5% | assumption | savings-model |

## G. Not sourced, or deliberately not used

- **A share of Chile's GDP or investment that "is subject to the SEIA":** no official figure found. Use N4-N6 as labelled ratios.
- **A measured effect of guidance on ICSARA rounds:** none found, in Chile or abroad. `q` rests on our labels (M3-M5) and the SEA's own claim of 20-30% shorter evaluations in large projects (2026-01-05), which is not a counterfactual.
- **SEA's national suspension statistics:** the Plazos dashboard (días de suspensión since 2011) was not readable by automated fetch; `σ` should be replaced by it.
- **"Más del 70% de los proyectos del SEIA están suspendidos"** (Diario Financiero, 2026-02-16): only the headline was readable. Not used.
- **"15 meses de estudios antes de ingresar"** (Diario Financiero on Prisma Sofofa): headline only. Not used.
- **Dominga's official coordinates and expediente figures from e-SEIA** (ICSARA count, exact days): not read. D2 uses the SEA's 2017 note.
- **Not searched in depth:** Horizontal, Espacio Público, Libertad y Desarrollo, OECD country notes, Banco Central tables (GDP and investment come from the World Bank API, built on national accounts).

## H. Coverage: every number on a slide, by scene
Generated reading of `evidence/numbers.md` (last frame of each scene) mapped by hand to the IDs above. Check that every `Pitch.fig("ID")` and every `src` in `content/` is an ID of this file.
| Scene | Number on the slide | ID | How it is shown |
|---|---|---|---|
| 1 `zoom` | -29,36 / -71,14 (centre readout at arrival); marker | G4 | decimal degrees, 2 decimals |
| 1 `zoom` | La Higuera, Puerto (Totoralillo Norte): labels only, no number | G5, G2 | place names |
| 1 `zoom` | scale bar (2.000 km ... 10 km) and the coordinate readout while flying | none | geometry of the projection, not data |
| 2 `dominga` | 13,2 años; 13 pages numbered 1-13; axis 2013 and 2026 | D11, D1 | "años en el SEIA, y sigue sin resolverse": 4.832 days / 365,25 |
| 2 `dominga` | 1.231 observaciones ciudadanas | D2 | SEA 2017 note |
| 2 `dominga` | 27 organismos del Estado | D2 | SEA 2017 note ("27 agencies") |
| 2 `dominga` | pile of 13 sheets (one per year) and four stamps: rechazado 2017, aprobado 2021, rechazado otra vez 2023 y 2025, en disputa hoy | D1, D2, D5, D6, D8, D12 | `content/dominga-timeline.js` |
| 3 `seia-money` (fuera del corte desde 2026-12-06) | US$ 41.530 M, 356 proyectos, "récord desde 1993", 2025 | N1 | official, SEA 2026-01-05; two columns from one baseline, height proportional to the amount |
| 3 `seia-money` (fuera del corte desde 2026-12-06) | US$ 99.793 M, 373 proyectos, julio 2026 | N3 | second-hand (BioBioChile on the SEA) |
| 3 `seia-money` (fuera del corte desde 2026-12-06) | ≈ 28 %; PIB 2025 US$ 357.371 M | N4 | "equivale a", "cálculo propio"; GDP from the World Bank API |
| 4 `cost` | 120 días hábiles, "≈ 6 meses" (number only) | T1 | 120 días hábiles ≈ 168 días corridos ≈ 6 meses (our conversion) |
| 4 `cost` | 790 días, 2025, "≈ 26 meses" (number only) | T2 | USS, tiempo medio de un EIA; 790 / 30,44 (our conversion) |
| 4 `cost` | 77 %, "fuera de plazo" | T6 | USS 2025 |
| 4 `cost` | US$ 2.960 M al año (USS, "lo que nos cuesta hoy"); "≈ US$ 8,1 M cada día" | C1 | since 2026-12-06 the USS figure alone (the OTEI US$ 1.300 M low end is no longer shown); 2.960 / 365 = 8,1 (our calc, "cálculo propio") |
| 6 `jobs` (solution side, since 2026-12-06) | 40.000 empleos de construcción, 23.000 permanentes; 1 figure = 1.000 | C5 | USS projection if the delayed projects were approved |
| 6 `seia-delay` (fuera del corte desde 2026-12-06) | six actors and documents travelling between them ("esquema simplificado"); day counter to 790 | T2 | the rounds are a scheme, not data |
| 6 `seia-delay` (fuera del corte desde 2026-12-06) | "2 de cada 3" días esperando al titular | T8 | N = 2, said on the slide |
| 6 `seia-delay` (fuera del corte desde 2026-12-06) | 660 observaciones descartadas, 120 informes, may 2025 - may 2026 | T10 | Sofofa Prisma |
| 7 `solution` | none (before and after hub drawing around one Territoria card; the agent's four checks are the proposal, tagged "propuesta") | none | |
| 8 `savings` | ≈ US$ 260 M al año (one circle: the saving if suspended days drop 13 %); on the left, `C × σ × q`, `= US$ 2.960 M × 0,68 × 13 %`, `≈ US$ 260 M` with a legend; foot "Fuente: cálculo propio con datos públicos (USS 2025 y e-SEIA)"; tagged "cálculo propio" and listed as such on the sources slide | M6 (M1-M3, M5) | "cálculo propio"; q from our labels on real expedientes; rounded down to tens; the high scenario (M4, US$ 680 M) stays in savings-model.md, not on the slide |
| 9 `demo` | 30.002 proyectos del SEIA; wall of 12 screenshots of the real app (`media/app/`) | A1 | screenshots taken 2026-12-06 from the running app with the public data |
| 9a `compare` | "53 días en el caso que medimos" (hoy) vs "antes de ingresar, en menos de un minuto"; the other two rows describe the app, not figures | AG1 | same case as `platform` |
| 9b `platform` (fuera del corte) | 53 días vs < 1 minuto; 1 de cada 4 observaciones anticipadas; cerca de la mitad coincide; US$ 0,03; 125 observaciones, 15 organismos | AG1-AG5 | "caso de desarrollo" said on the slide |
| 10 `close` | piles of sheets, one per year in the SEIA: Dominga 13,2 (still open) and five EIAs from 6,7 to 16,4 years; legal term ≈ 6 meses | D11, P1-P5, T1 | the five are among the longest finished EIAs in the SEA's map service |
| rows not used on any slide | N2, N3b, N5, N6, N7, N8, N9, B1, T3-T5, T7, T9, C3, C4, C6, D3-D8 as counters, D10, M7, M8 | | research only ("no usado en diapositivas"); the benchmark scene (B1) is out of the 3-minute cut |
