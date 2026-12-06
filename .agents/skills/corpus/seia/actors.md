# Actors and entities register
- Sources: Ley 19.300 arts. 8, 9 ter, 18 ter, 18 quáter, 20, 30 bis, 71, 80-86 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667 (version 2026-11-01), DS 40/2012 arts. 2, 14, 24-26, 33-34, 61, 68-69, 73-76, 85-86, 109 and 6º transitorio via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1053563 (version 2026-01-21), Ley 20.417 art. 2 (LOSMA) arts. 3, 24-26, 56, Ley 21.600 art. 5, Ley 20.600 arts. 17, 24, 26 as amended by Ley 21.850; texts as in force on 2026-12-05, Contraloría dictamen E118757 (2021-07-02), Ley 20.530 art. 17, Ley 20.600 arts. 17 and 26 (BCN idNorma 1041361), RSEIA arts. 80, 87; audited by an independent review on 2026-12-05
- Last verified: 2026-12-05
- Confidence: official

Everyone who acts in an SEIA process, or can be drawn into one. The `id` column is a stable key
for code (entity tables, graph nodes, tags on documents); `phase` refers to the phases of
`process-map.md` (0 before filing, 1 filing and admission, 2 evaluation, 3 qualification,
4 appeals and courts, 5 life of the RCA). The 50 sectoral permits and their agencies are in
`pas-permits.md`.

## Traps first

- **Who is an OAECA depends on the project.** An agency must take part when it holds a
  sectoral permit or pronouncement for *this* project; other agencies with environmental
  powers may join, and must say in writing within the report deadline if they will not
  (RSEIA art. 24). There is no fixed list.
- **Always asked, whatever the project**: the Gobierno Regional, the municipalities and, where
  relevant, the maritime authority, on territorial compatibility and on regional and
  communal plans (Ley arts. 8, 9 ter; RSEIA arts. 24, 33, 34).
- **The law's text is outdated in places.** Ley art. 86 still says the Comisión de Evaluación
  is chaired by the "Intendente" and includes a "SEREMI de Planificación". Today: the
  **Delegado Presidencial Regional** chairs it (Contraloría, dictamen E118757 of 2021-07-02,
  an interpretation; the statute was not amended), and the planning seat passes to the
  **SEREMI de Desarrollo Social y Familia** (Ley 20.530 art. 17 makes that ministry the legal
  successor of Planificación; the SEREMI step follows from succession, not from an express rule).
- **No RSEIA article names CONADI.** The PCPI is run by the SEA with the indigenous peoples'
  representative institutions (RSEIA art. 85); indigenous status is proved under Ley 19.253.
- **The RSEIA still predates SBAP**: its 6º transitorio kept the Santuario de la Naturaleza
  permit (PAS art. 120) with the Consejo de Monumentos Nacionales only until the SBAP law;
  Ley 21.600 was published 2023-09-06, and Ley 17.288 art. 31 gives the permit to "el
  Servicio". By text the grantor is SBAP (`pas-permits.md`); **not verified:** the date it
  took the function over in practice.

## Deciding bodies

| id | Entity | Role in the SEIA | Phase | Source |
|---|---|---|---|---|
| `sea` | Servicio de Evaluación Ambiental (SEA) | Administers the SEIA; "rectoría técnica"; runs the procedure and coordinates the agencies; may issue binding general instructions; considers only relevant, on-time agency pronouncements; keeps public systems for permits and baselines; keeps the **registro público de consultores certificados**; interprets RCAs; runs PAC and PCPI. Decentralised, supervised by the President through the Ministry of Environment | 0-5 | Ley arts. 80, 81 |
| `sea-director-ejecutivo` | Director Ejecutivo del SEA | Head of the SEA; qualifies **interregional** projects; grants **urgency** (EIA); decides **DIA reclamaciones** (cannot delegate this); answers pertinencias and early terminations at national level | 1-4 | Ley arts. 9, 9 bis, 15, 20, 82, 83; RSEIA arts. 26, 67 |
| `sea-direccion-regional` | Dirección Regional de Evaluación Ambiental (one per region) | Runs regional evaluations; secretary of the Comisión de Evaluación; orders DIA PAC; holds meetings with indigenous groups; answers regional pertinencias | 0-3 | Ley arts. 84, 86, 30 bis; RSEIA arts. 26, 86 |
| `comision-evaluacion` | Comisión de Evaluación (one per region) | **Qualifies** projects whose impacts stay in one region, on the ICE only. As written: chaired by the Intendente, with the SEREMIs of Medio Ambiente, Salud, Economía, Energía, Obras Públicas, Agricultura, Vivienda y Urbanismo, Transportes y Telecomunicaciones, Minería and Planificación (now Desarrollo Social y Familia); the Director Regional of the SEA is secretary | 3 | Ley arts. 86, 9 bis; Contraloría dictamen E118757/2021; Ley 20.530 art. 17 |
| `comite-tecnico` | Comité Técnico (regional) | Chaired by the SEREMI de Medio Ambiente, with the SEA Director Regional, the regional directors of agencies with environmental powers (including the **Gobernador Marítimo**) and the **Consejo de Monumentos Nacionales**; writes a public **acta de evaluación** of each project before the ICE | 2-3 | Ley art. 86; RSEIA art. 25 |
| `comite-ministros` | Comité de Ministros | Decides **EIA reclamaciones** (60 días): Ministers of Environment (chair), Health, Economy, Agriculture, Energy and Mining; meets at least 10 times a year | 4 | Ley art. 20 |
| `mma` | Ministerio del Medio Ambiente | Supervises the SEA; must issue the **new RSEIA** within a year of Ley 21.850; reports on RCA interpretation | 0, 5 | Ley arts. 80, 81 g; Ley 21.850 13º transitorio |
| `consejo-ministros-sustentabilidad` | Consejo de Ministros para la Sustentabilidad y el Cambio Climático | Not part of a single evaluation. Rules on the criteria for PAC in DIAs, on policies for strategic environmental assessment and on environmental norms; chaired by the Minister of Environment with 13 other ministers | — | Ley art. 71 |

## Agencies consulted during evaluation (OAECA and always-asked bodies)

| id | Entity | Role | Phase | Source |
|---|---|---|---|---|
| `oaeca` | Órganos de la Administración del Estado con Competencia Ambiental (generic) | Report on the DIA/EIA, the Adendas and the ICE; grant the sectoral permits (PAS). Mandatory if they hold a PAS or pronouncement for the project; optional otherwise. Reports follow Ley 19.880 art. 38 | 2-3 | RSEIA art. 24; Ley art. 9 |
| `gobierno-regional` | Gobierno Regional | Reports on territorial compatibility (only valid, in-force planning instruments) and on relation to regional development policies, plans and programmes | 2 | Ley arts. 8, 9 ter; RSEIA arts. 33, 34 |
| `municipalidad` | Municipalidades of the area of influence | Same, for communal development plans (PLADECO); receive the EIA extract or DIA list for public consultation; grant riverbed gravel permits (PAS 159) | 1-2 | Ley arts. 8, 9 ter, 31; RSEIA arts. 33, 34; Ley 11.402 art. 11 |
| `autoridad-maritima` | Autoridad marítima competente (Gobernador Marítimo) | Territorial compatibility report where relevant; sits on the Comité Técnico; likely grantor of the maritime-pollution PAS (`pas-permits.md`) | 2 | Ley arts. 8, 86; RSEIA arts. 25, 33 |
| `organos-cambio-climatico` | Agencies competent for climate instruments | Report on sectoral mitigation and adaptation plans, regional and communal climate action plans, river-basin water plans, disaster-risk plans | 2 | RSEIA art. 34 |
| `cmn` | Consejo de Monumentos Nacionales | Sits on the Comité Técnico; heritage permits (PAS arts. 131-133) and, per the RSEIA, the Santuario de la Naturaleza permit (art. 120) | 2-3 | Ley art. 86; RSEIA art. 25, 6º transitorio |
| `sbap` | Servicio de Biodiversidad y Áreas Protegidas | Pronounces on a project's impacts on biodiversity, including mitigation, restoration or compensation conditions, within the SEIA | 2 | Ley 21.600 art. 5 i |
| `organos-sectoriales` (group) | Sectoral permit agencies (DIRECTEMAR, Subpesca, SAG, SEREMI de Salud, CONAF, DGA, CChEN, SERNAGEOMIN, SEREMI MINVU, DOH, ...) | Grant the 50 PAS; the agency for each is **inferred**, see `pas-permits.md`. They must inform the SMA of every PAS request; told by the SMA to abstain when a project lacks a required RCA | 2-5 | RSEIA arts. 108-160, 109 |

## Sectoral permit agencies (ids used in `pas-permits.md`)

Which permits each grants is in `pas-permits.md`, with "confirmed" or *inferred* per row.

| id | Entity | PAS | Source |
|---|---|---|---|
| `subpesca` | Subsecretaría de Pesca y Acuicultura | 116-119 | Ley 20.256 art. 11; LGPA art. 99 |
| `sag` | Servicio Agrícola y Ganadero | 123 (with SBAP), 124, 146, 147; report on 160 | Ley de Caza arts. 5, 9, 25; LGUC art. 55 |
| `seremi-salud` | SEREMI de Salud (the health authority) | 125-126, 138-145; pronouncement 161 | Código Sanitario; DS 148/2003 |
| `conaf` | Corporación Nacional Forestal | 127-129, 148-152 | Ley 20.283 arts. 5, 19, 60 |
| `dga` | Dirección General de Aguas | 130, 154-158 | Código de Aguas |
| `doh` | Dirección de Obras Hidráulicas | 157 (approval, per audit) | Código de Aguas art. 171 |
| `dgop` | Dirección General de Obras Públicas | report on 159 | Ley 11.402 art. 11 |
| `cchen` | Comisión Chilena de Energía Nuclear | 134 | Ley 18.302 art. 67 |
| `sernageomin` | Servicio Nacional de Geología y Minería | 135-137 | Ley 20.551 art. 6 |
| `seremi-agricultura` | SEREMI de Agricultura | 160 (subdivision) | LGUC art. 55 inc. 3 |
| `seremi-minvu` | SEREMI de Vivienda y Urbanismo | reports on 160 | LGUC art. 55 |
| `ministerio-agricultura` | Ministerio de Agricultura | sets the conditions for 153 | Ley 18.378 art. 4 |
| `presidente-republica` | Presidente de la República | 122 | Código de Minería art. 17 N° 6 |
| `dom` | Dirección de Obras Municipales | approves constructions under 160; **no final reception (recepción definitiva) without a favourable RCA** | LGUC art. 55; Ley art. 25 bis |
| `desarrollo-social` | Ministerio de Desarrollo Social y Familia | Weighs the RCA in the socio-economic evaluation of public-sector projects (as successor of Planificación); its SEREMI sits on the Comisión | Ley art. 22; Ley 20.530 art. 17 |

## Enforcement, certification and control

| id | Entity | Role | Phase | Source |
|---|---|---|---|---|
| `sma` | Superintendencia del Medio Ambiente | Decides **fraccionamiento** and requires entry; approves compliance programmes that send projects in; receives pertinencia answers and every RCA; keeps the **public RCA register**; verifies **caducidad** and asks the SEA to declare it; may ask for an RCA **revisión**; reports on RCA interpretation; enforces and sanctions (`enforcement.md`) | 0, 5 | RSEIA arts. 14, 26, 61, 73, 74, 76, 109; Ley art. 25 quáter; LOSMA art. 3 |
| `etfa` | Entidades técnicas acreditadas (by the SMA) | Carry out inspections, measurements and analyses the SMA assigns them | 5 | LOSMA arts. 24-26 |
| `certificador-conformidad` | Accredited persons for "evaluación y certificación de conformidad" | Certify a DIA so it is qualified in 30 días; the SMA keeps their register | 2 | Ley art. 18 ter; RSEIA art. 68 |
| `perito-independiente` | Independent third-party experts | Reports commissioned in reclamaciones | 4 | RSEIA art. 80 |
| `consultor-certificado` | Certified consultants | Prepare DIAs/EIAs; listed in the SEA's public register | 1 | Ley art. 81 f |
| `ministro-de-fe` | Ministro de fe | Records the commitments agreed with the community in the small-business DIA route | 2 | Ley art. 18 quáter |

## Courts

| id | Entity | Role | Phase | Source |
|---|---|---|---|---|
| `tribunal-ambiental-antofagasta`, `tribunal-ambiental-santiago`, `tribunal-ambiental-valdivia` | Tribunales Ambientales (1º, 2º, 3º) | Claims against the reclamación decision (20 días; tribunal where the project was evaluated, Ley 20.600 art. 17 N° 5-6); against SMA resolutions (15 días hábiles; where the infringement arose, N° 3); authorise SMA provisional measures and review closure and RCA-revocation sanctions sent in consultation (N° 4); invalidation of other environmental acts, **not the RCA** (30 días; domicile of the deciding body, N° 8). Injunctions against an RCA capped (`appeals-and-rca.md`) | 4-5 | Ley art. 20 e; Ley 20.600 arts. 17, 24; LOSMA art. 56 |
| `corte-apelaciones` | Corte de Apelaciones of the tribunal's seat | Hears appeals on inadmissibility, injunctions, evidence orders and rulings that end the case | 4 | Ley 20.600 art. 26 |
| `corte-suprema` | Corte Suprema | Casación en el fondo (CPC art. 767) and, on listed grounds, en la forma (CPC art. 768) against final judgments of the Tribunales Ambientales, filed before the tribunal; deadlines per the CPC (not read here) | 4 | Ley 20.600 art. 26 |

## Private and civil parties

| id | Entity | Role | Phase | Source |
|---|---|---|---|---|
| `titular` | Titular / proponente | Files the DIA/EIA, answers ICSARAs with Adendas, publishes the EIA extract and radio notices, may opt into the special regime, may appeal; informs the SMA when execution starts | 0-5 | Ley arts. 20, 25 septies, 28, 30 ter; RSEIA art. 73 |
| `observante-pac` | PAC observer (natural or legal person) | Files observations; must get a reasoned answer; may appeal only on own observations and essential procedural defects; notified of the RCA | 2-4 | Ley arts. 20, 29, 30 bis |
| `organizacion-ciudadana` | Citizen organisation with legal personality | Two of them (or ten affected natural persons) can trigger PAC on a DIA within 30 días; at least three are called to the hearing of the small-business route | 2 | Ley arts. 30 bis, 18 quáter |
| `persona-afectada` | Directly affected natural person | Ten of them can trigger DIA PAC; may request an RCA revisión | 2, 5 | Ley arts. 30 bis, 25 quinquies |
| `interesado` | Interested party (Ley 19.880 art. 21) | May appeal on direct effects and essential defects without having filed observations | 4 | Ley art. 20 a |
| `pueblo-indigena` | Indigenous peoples, through their representative institutions | Consulted in good faith (PCPI) when RSEIA arts. 7, 8 or 10 effects directly affect them; only those affected take part | 2 | RSEIA art. 85; ILO 169 |
| `grupo-humano-indigena` | Indigenous human groups in or near the project | Meetings with the SEA (EIA 30 / DIA 20 días) even when no such effect is claimed | 2 | RSEIA art. 86 |

## Publication channels and systems

| id | Entity | What appears there | Source |
|---|---|---|---|
| `diario-oficial` | Diario Oficial | EIA extract; monthly DIA list (starts the DIA PAC request clock) | Ley arts. 28, 30, 30 bis |
| `prensa-radio` | Regional or national newspaper; local radio | EIA extract; at least five radio notices | Ley arts. 28, 30 ter; RSEIA art. 87 |
| `e-seia` | e-SEIA (SEA platform and website) | Expediente, notifications of the RCA, publication that starts third parties' appeal clock, deemed-rejection certificates | Ley art. 20 b, g; `systems-and-data.md` |
| `snifa` | SNIFA (SMA) | RCA register, inspections, sanctions, compliance programmes | `enforcement.md` |

## Law-making (outside a single evaluation)

Congress enacted Ley 21.850 (a Mensaje authored by the Ministerio de Hacienda, per the bill
record); the Tribunal Constitucional struck parts of it before publication; boletín 16552-12
is still in Congress (`reforms.md`). The Contraloría has no statutory SEIA role but its
dictámenes settle questions such as who chairs the Comisión.
