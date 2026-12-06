# Entry and instrument (with diagram)
- Sources: https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental (diagram https://www.sea.gob.cl/sites/default/files/imce/2.2.png), https://www.sea.gob.cl/consulta-de-pertinencia, Ley 19.300 arts. 2 f, 8-11 ter, 12 bis, 18, 18 bis and 19 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 (BCN version 2026-10-17, in force 2026-11-01), Ley 21.850 art. 11, noveno and décimo tercero transitorios, DS 40/2012 arts. 2-14 and 26 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 (version 2026-01-21)
- Last verified: 2026-12-06
- Confidence: official

## The decision (SEA diagram, redrawn)

Redrawn from SEA's diagram "Instrumentos de evaluación"
([original image](https://www.sea.gob.cl/sites/default/files/imce/2.2.png)).

```mermaid
flowchart TD
    A["¿El proyecto debe someterse al SEIA?<br/>Ley art. 10 · RSEIA art. 3<br/>Modificaciones: RSEIA art. 2 letra g"] -->|Sí| C
    A -->|No| B["¿Se somete voluntariamente al SEIA?"]
    B -->|Sí| C{"¿Con qué instrumento?<br/>Ley art. 11 · RSEIA Título II"}
    B -->|No| S["Tramitación sectorial<br/>(permisos fuera del SEIA)"]
    C -->|"No genera ningún efecto (ECC) del art. 11"| DIA(("DIA"))
    C -->|"Genera al menos un efecto (ECC) del art. 11"| EIA(("EIA"))
```

![SEA diagram: does the project enter the SEIA, and with which instrument](images/sea-instrumentos-de-evaluacion.png)

*Original image: Servicio de Evaluación Ambiental (SEA), Chile, from https://www.sea.gob.cl/sites/default/files/imce/2.2.png, reproduced with attribution.*

## Must it enter? Ley 19.300 art. 10 (detailed in RSEIA art. 3)

| Letter | Project type (paraphrased; thresholds from RSEIA art. 3) |
|---|---|
| a | Aqueducts, reservoirs, dams, drainage, dredging, defence or alteration of water bodies (if significant) |
| b | High-voltage transmission lines and substations (RSEIA: lines > 23 kV and > 2 km) |
| c | Power plants **> 3 MW**. Ley 21.850 rewrote this letter to "Centrales generadoras de energía" with no threshold, but that change takes effect only with the new RSEIA, which may not go below 3 MW (`reforms.md`) |
| d | Nuclear reactors and establishments |
| e | Airports, bus/truck/rail terminals, railways, service stations, motorways, public roads that may affect protected areas (RSEIA: bus or truck terminals of 50+ bays; service-station threshold changed by DS 17/2025, see RSEIA art. 3 e.6) |
| f | Ports, navigation channels, shipyards, maritime terminals |
| g | Urban or tourist development outside evaluated plans (RSEIA: 80 dwellings, or 160 social housing) |
| h | Industrial or real-estate projects in zones declared **latente or saturada** (RSEIA h.1: 7 ha or 300 dwellings, own water/sewage systems, a trunk road, buildings for 5,000 people or 1,000 parking spaces; h.2: industrial subdivisions of 20 ha, or 5% of the zone's daily emissions) |
| i | Mining, coal, oil and gas (prospecting, extraction, processing, tailings) and industrial aggregates (RSEIA: extraction **> 5,000 t/month**) |
| j | Oil, gas and mining pipelines |
| k | Industrial plants of industrial size (RSEIA: installed power of 2,000 kVA) |
| l | Agro-industry, slaughterhouses, livestock, dairy of industrial size |
| m | Forestry on fragile soils or native forest, pulp and paper, sawmills (RSEIA: 20 to 1,000 ha/year by region) |
| n | Intensive aquaculture and hydrobiological processing |
| ñ | Habitual production, storage, transport or disposal of toxic, explosive, radioactive, flammable, corrosive or reactive substances (RSEIA ñ.3: flammable storage **≥ 1,000 t** since DS 17/2025; was 80,000 kg) |
| o | Environmental sanitation: sewerage, drinking water, treatment plants, landfills, outfalls, industrial waste treatment |
| p | Works in protected areas and urban wetlands, where the law allows |
| q | Massive application of chemicals near population centres, wetlands or water bodies |
| r | Genetically modified organisms in non-confined areas |
| s | Works in urban wetlands that alter them physically or chemically |
| t | **From 2027-11-13:** industrial desalination plants and intensive seawater extraction (Ley 21.813 art. 44) |

RSEIA art. 3 also lists hunting estates and subsoil concessions. Projects outside the list may
enter **voluntarily** (Ley art. 9).

**Modifications** must enter when they are "cambios de consideración" (RSEIA art. 2 letter g):
the new works are a listed type themselves (g.1); the sum of unqualified works is a listed
type (g.2); they substantially change the extent, magnitude or duration of impacts (g.3); or
they substantially change the mitigation, repair or compensation measures (g.4). Successive
changes add up. The RCA covers the modification, but impacts are assessed together with the
existing project (Ley art. 11 ter). **New, in force 2026-11-01** (Ley 21.850): a
modification of a project with a favourable RCA, carried out in the same evaluated area, needs
a new evaluation only if the magnitude or extent of its impacts changes substantively, and
modifications that are only technological improvements need none (Ley art. 10, last inciso);
the new RSEIA will detail it.

**Splitting** a project to avoid the SEIA or change instrument is prohibited; the SMA decides,
after a report from the SEA. Genuine staged execution is allowed if proven (Ley art. 11 bis;
RSEIA art. 14).

Routes into the SEIA, as the SEIA project search classifies them: by typology (RSEIA art. 3),
voluntary, modification by cambios de consideración, **SMA requirement to enter**,
**SMA-approved compliance programme**, and **court ruling**.

## DIA or EIA? Ley art. 11 (detailed in RSEIA arts. 5-10)

The default instrument is a DIA (RSEIA art. 4). An **EIA** is required if the project generates
or presents at least one of:

| Ley art. 11 | Effect, characteristic or circumstance | RSEIA |
|---|---|---|
| a | Health risk to the population from effluents, emissions or waste | art. 5 |
| b | Significant adverse effects on the quantity or quality of renewable natural resources (soil, water, air) | art. 6 |
| c | Resettlement of human communities, or significant alteration of their systems of life and customs | art. 7 |
| d | Location in or near populations, resources and protected areas, priority conservation sites, protected wetlands, glaciers | art. 8 |
| e | Significant alteration of landscape or tourist value | art. 9 |
| f | Alteration of monuments and cultural heritage | art. 10 |

Effects (a) and (b) are measured against Chilean quality and emission norms; where none exists,
RSEIA art. 11 lists reference countries' norms (Germany, Argentina, Australia, Brazil, Canada,
Spain, Mexico, USA, New Zealand, Netherlands, Italy, Japan, Sweden, Switzerland).

## Who says a DIA has no art. 11 effect: the titular, under oath (Ley arts. 2 f, 12 bis, 18, 18 bis, 19)

Trap: the absence of art. 11 effects is not something the SEA certifies before a DIA is filed. The
**titular** states it, and the SEA can only overturn it afterwards.

- A DIA must include "los antecedentes necesarios que justifiquen la inexistencia" of the art. 11
  effects (Ley art. 12 bis b).
- The titular files it "bajo la forma de una declaración jurada" (Ley art. 18); a DIA is
  "otorgado bajo juramento por el respectivo titular" (Ley art. 2 f).
- If the project does need an EIA, the authority ends the procedure by "resolución fundada" within the
  first **30 días** (Ley art. 18 bis; recurso de reposición within 5 días, decided in 20), or later
  rejects the DIA (Ley art. 19).

For the kernel: `no_art_11_effect`, the guard of `file_dia`, is the titular's sworn declaration made with
the filing, not a finding of the SEA (HIF-216). **Not in docs:** the law does not name the official who
signs the art. 18 bis resolution.

## Not sure? Consulta de pertinencia

A proponent may ask the Director Regional or Ejecutivo whether a project or modification must
enter (RSEIA art. 26). The answer is copied to the SMA. **Not in the text:** a response
deadline. Filing is online at https://pertinencia.sea.gob.cl/ (simple signature, advanced
electronic signature or ClaveÚnica). Past answers: https://seia.sea.gob.cl/pertinencia/buscar.php.
