# Procedure and deadlines (with diagrams)
- Sources: https://www.sea.gob.cl/evaluacion-de-impacto-ambiental/cual-es-el-proceso-de-evaluacion-de-impacto-ambiental (diagrams https://www.sea.gob.cl/sites/default/files/imce/3.1.png and https://www.sea.gob.cl/sites/default/files/imce/3.1v2.png), Ley 19.300 arts. 9 bis-19 bis and 25 septies via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 (BCN version 2026-10-17, in force 2026-11-01), DS 40/2012 arts. 12-19, 23, 31-70 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 (version 2026-01-21), pointer to agency-reports.md (RSEIA arts. 24, 38, 44, 50; Ley 19.300 art. 81 a; Ley 19.880 art. 38), read 2026-12-06
- Last verified: 2026-12-06
- Confidence: official

All Reglamento deadlines are **días hábiles** (RSEIA art. 23). The deadlines in both SEA
diagrams were checked against the Reglamento article by article and match.

## DIA and EIA at a glance (SEA table)

| | DIA | EIA |
|---|---|---|
| Evaluation period | **60 días** (Ley art. 18) | **120 días** (Ley art. 15) |
| Extension, once, in qualified cases | **30 días** (Ley art. 19; RSEIA art. 57) | **60 días** (Ley art. 16; RSEIA art. 45) |
| Early termination window (lacks relevant or essential information; a DIA also if it needs an EIA), counted from admission | first **30 días** (Ley art. 18 bis; RSEIA art. 48) | first **40 días** (Ley art. 15 bis; RSEIA art. 36) |
| Citizen participation (PAC) | Only if the project generates environmental burdens and PAC is requested | Always |
| Indigenous consultation | Not applicable (per SEA's table) | When there is significant impact on indigenous groups |
| Reclamación | Before the Director Ejecutivo of the SEA | Before the Comité de Ministros |

## EIA flow (SEA diagram, redrawn)

Redrawn from SEA's "Diagrama de Flujo de un Estudio de Impacto Ambiental"
([original image](https://www.sea.gob.cl/sites/default/files/imce/3.1.png)). The original's
fourth box reads "evaluación de la DIA"; it is the EIA flow, so it is corrected here.
SEA's image draws the agencies' 4-día visación after the 5-día ICE publication; RSEIA art. 44
sends the ICE for visación at the same time it is published, so the redraw runs them in
parallel.

```mermaid
flowchart TD
    A["Titular ingresa EIA"] -->|"5 días"| B{"SEA: test de admisibilidad"}
    B -->|No| INADMIS["Resolución de inadmisibilidad"]
    B -->|Sí| C["Resolución de admisibilidad"]
    C --> D["SEA solicita a OAECA evaluación del EIA"]
    D -->|"30 días"| E["OAECA evalúan y emiten informes"]
    E --> F{"¿Errores, omisiones o inexactitudes?"}
    F -->|No| ICE1(("ICE"))
    F -->|"Sí · 30 días"| G["SEA elabora ICSARA"]
    G --> H["Titular presenta Adenda<br/>(plazo suspendido)"]
    H --> I["SEA solicita a OAECA informar Adenda"]
    I -->|"15 días"| J{"¿Errores, omisiones o inexactitudes?"}
    J -->|No| ICE2(("ICE"))
    J -->|"Sí · 15 días"| K["SEA elabora ICSARA complementario<br/>(*casos excepcionales: nuevo ICSARA complementario)"]
    K --> L["Titular presenta Adenda complementaria"]
    L --> M["SEA solicita a OAECA informar Adenda complementaria"]
    M -->|"15 días"| N["SEA elabora y publica ICE"]
    N -->|"5 días · visación OAECA 4 días, en paralelo"| P["Califica Comisión de Evaluación o Director Ejecutivo"]
    P --> RCA(("RCA"))
```

![SEA diagram: EIA evaluation flow](images/sea-flujo-eia.png)

*Original image: Servicio de Evaluación Ambiental (SEA), Chile, from https://www.sea.gob.cl/sites/default/files/imce/3.1.png, reproduced with attribution.*

## DIA flow (SEA diagram, redrawn)

Redrawn from SEA's "Diagrama de Flujo de una Declaración de Impacto Ambiental"
([original image](https://www.sea.gob.cl/sites/default/files/imce/3.1v2.png)).

```mermaid
flowchart TD
    A["Titular ingresa DIA"] -->|"5 días"| B{"SEA: test de admisibilidad"}
    B -->|No| INADMIS["Resolución de inadmisibilidad"]
    B -->|Sí| C["Resolución de admisibilidad"]
    C --> D["SEA solicita a OAECA evaluación de la DIA"]
    D -->|"15 días"| E["OAECA evalúan y emiten informes"]
    E --> F{"¿Errores, omisiones o inexactitudes?"}
    F -->|No| ICE1(("ICE"))
    F -->|"Sí · 15 días"| G["SEA elabora ICSARA"]
    G --> H["Titular presenta Adenda<br/>(plazo suspendido)"]
    H --> I["SEA solicita a OAECA informar Adenda"]
    I -->|"10 días"| J{"¿Errores, omisiones o inexactitudes?"}
    J -->|No| ICE2(("ICE"))
    J -->|"Sí · 15 días"| K["SEA elabora ICSARA complementario"]
    K --> L["Titular presenta Adenda complementaria"]
    L --> M["SEA solicita a OAECA informar Adenda complementaria"]
    M -->|"10 días"| N["SEA elabora y publica ICE"]
    N -->|"5 días"| P["Califica Comisión de Evaluación o Director Ejecutivo"]
    P --> RCA(("RCA"))
```

![SEA diagram: DIA evaluation flow](images/sea-flujo-dia.png)

*Original image: Servicio de Evaluación Ambiental (SEA), Chile, from https://www.sea.gob.cl/sites/default/files/imce/3.1v2.png, reproduced with attribution.*

## Every deadline, with its article

| Step | DIA | EIA |
|---|---|---|
| Admission check (admisibilidad) | 5 días (RSEIA art. 31) | 5 días (art. 31) |
| Extract published (EIA) / monthly DIA list | DIAs listed monthly in the Diario Oficial (Ley art. 30) | Extract within 10 días of admission, when the filing counts as presented (Ley art. 28; RSEIA arts. 32, 88) |
| Agencies (OAECA) report | 15 días (art. 47) | 30 días (art. 35) |
| ICSARA issued | within 15 días after the agencies' term (art. 50) | within 30 días after the agencies' term (art. 38) |
| Proponent answers (Adenda) | period set by the SEA; clock suspended; up to 2 extension requests (art. 50) | same (art. 38) |
| Agencies report on Adenda | 10 días (art. 52) | 15 días (art. 40) |
| Complementary ICSARA | within 15 días (art. 53) | within 15 días (art. 41) |
| Agencies report on Adenda complementaria | 10 días (art. 55) | 15 días (art. 43) |
| ICE published before the decision | at least 5 días (art. 56) | at least 5 días (art. 44) |
| Agencies sign off (visación) on the ICE | — | 4 días (art. 44) |
| Decision blocked by a missing sectoral permit: agency required to issue it | 10 días, else deemed granted (Ley art. 18; RSEIA art. 58) | 15 días, else deemed granted (Ley art. 15; RSEIA art. 46) |
| RCA issued after the qualification vote | 10 días (art. 59) | 10 días (art. 59) |

An agency that misses its term is **not** deemed to have reported favourably: the SEA goes on
without the report and does not consider a late one; the visación is not a veto. Details and
articles: `agency-reports.md`.

**Not in docs:** a fixed number of days for the proponent's Adenda. The SEA sets it, and the
evaluation clock is suspended meanwhile (RSEIA arts. 38, 41, 50, 53).

## Special routes and rules

| Rule | What it does | Source |
|---|---|---|
| Urgency | **EIA only**: evaluation period halved for calamity or essential services, and the PAC period too; requested with the filing, granted by the Director Ejecutivo together with admissibility | Ley art. 15; RSEIA art. 67 |
| Positive silence | If the periods lapse with no decision, the proponent denounces the delay; with no decision within 5 días the DIA/EIA is deemed approved and the Director Regional or Ejecutivo issues a certificate on request | Ley 19.880 art. 64; Ley art. 19 bis; RSEIA art. 66 |
| Early termination | Returned without evaluation if relevant or essential information is missing, or (DIA) if it needs an EIA; reposición within 5 días, resolved within 20 días | Ley arts. 15 bis, 18 bis; RSEIA arts. 36, 48 |
| DIA with conformity certification | Qualified within 30 días; agencies have 10 días | Ley art. 18 ter; RSEIA art. 68 |
| Small firms, DIA with certification | Verification within 10 días; registered DIA acts as RCA | Ley art. 18 quáter; RSEIA art. 69 |
| Special regime (Ley 21.850, in force 2026-11-01, no end date) | Opt-in when filing: a DIA gets clarification requests in one round only; an EIA in up to two (the second exceptional) | Ley art. 25 septies |
| Decision basis | The Comisión or Director decides only on the ICE; otherwise it is an essential procedural defect | Ley art. 9 bis |

## What a DIA and an EIA must contain (SEA tables)

Common to both (RSEIA arts. 12-17): whether it modifies an existing project (12); relation
to regional and communal development plans, PLADECO (13); whether it runs in stages (14);
relation to strategically evaluated plans (15); the minimum act that marks the start of
execution (16); negotiations with interested parties (17).

| Content | EIA (RSEIA art. 18) | DIA (RSEIA art. 19) |
|---|---|---|
| Project description | yes | yes |
| Area of influence: determination, justification, general description | yes | yes |
| Detailed baseline of the area of influence | yes | — |
| Prediction and evaluation of impacts | yes | — |
| Evidence that no art. 11 effect exists | yes | yes |
| Description of the art. 11 effects that require the EIA | yes | — |
| Mitigation, repair and compensation plan | yes | — |
| Contingency prevention and emergency plans | yes | when applicable |
| Monitoring plan for environmental variables | yes | — |
| Compliance plan: applicable norms and sectoral permits | yes | yes |
| Voluntary environmental commitments | if any | if any |
