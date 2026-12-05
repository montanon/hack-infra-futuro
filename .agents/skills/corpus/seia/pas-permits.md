# Sectoral environmental permits (PAS), RSEIA arts. 111-161
- Sources: Ley 19.300 arts. 8, 15, 18, 24, Ley 21.770 art. 4 a, DS 40/2012 arts. 18, 19, 35, 38, 44, 46, 47, 50, 56, 58, 107-161 and 6º transitorio (version 2026-01-21), BCN consolidated text (idNorma 1053563) as of 2026-12-05; for the granting agency, the laws each permit cites, as consolidated by BCN on 2026-12-05: Código de Minería (idNorma 29668) art. 17, Ley de Caza (30840) arts. 5, 9, 25, Ley 17.288 (28892) arts. 11-12, 22-23, 30-31, Código de Aguas (5605) arts. 41, 58, 63, 66, 66 bis, 171, 294, LGUC (13560) art. 55, Ley 11.402 art. 11, Ley 18.378 art. 4, Ley 18.302 arts. 4, 67, Ley 20.551 art. 6, Ley 20.283 arts. 5, 19, 60, Ley 20.256 art. 11, LGPA art. 99, Código Sanitario arts. 71, 74, 79, 80, DS 148/2003, DS 1/1992 MINDEF arts. 4, 108-140, DS 43/1990, DS 13/1995, DS 248/2006, DS 132/2002, DS 4/2009, OGUC art. 4.14.2, Ley 21.600 arts. 152, 4º-5º transitorios, SEA guías trámite https://www.sea.gob.cl/guias-para-los-permisos-ambientales-sectoriales-pas, SEA Res. Ex. 202399101279, DS 189/2005 MINSAL art. 5, DS 297/2020 Interior arts. 1, 2, 4, 6 (BCN idNorma 1170705, version 2023-01-06); audited by an independent review on 2026-12-05
- Last verified: 2026-12-05
- Confidence: unverified

**Why unverified:** article, permit and legal basis are official (RSEIA text), and the agency is
**confirmed from the cited law** for most rows, but no PAS article names its grantor and some
rows remain inferred (127, 152, 153). The `Agency` column says which. Entity ids are
those of `actors.md`. The "confirmed" readings come from two independent audits of BCN's texts
and SEA's guías trámite (RSEIA art. 110) on 2026-12-05; SEA publishes guides for only 16 PAS.

## How PAS work

- Every environmental permit for a project in the SEIA is granted **through** the SEIA (Ley
  art. 8). RSEIA Título VII has four paragraphs: general rules (arts. 107-110), **arts. 111-130 únicamente ambientales**
  (the RCA orders the permit granted), **arts. 131-160 mixtos** (the RCA certifies the
  environmental requirements; the agency still rules on the rest), and **art. 161, a
  pronouncement** (industrial qualification of a facility, by the health authority) (RSEIA
  arts. 108, 161; paragraph headings in BCN's text).
- A missing PAS that keeps the Comisión or Director from ruling is required from the agency,
  then deemed granted after 15 (EIA) or 10 (DIA) días; a favourable RCA bars refusal on
  environmental grounds (Ley arts. 15, 18, 24; RSEIA arts. 46, 58).
- **Ley 21.770 art. 4 a** (published in the Diario Oficial 2025-09-29; **its
  effective date was not checked**: read its transitorios before relying on it) has two regimes. Permits processed
  entirely in the SEIA (únicamente ambientales): the agency must issue the terminal act inside
  the evaluation, conditioned on a favourable RCA; if it has not by the RCA, the 15/10-día rule
  applies and the RCA records the permit as granted. Mixtos: the sectoral procedure follows Ley
  21.770; the agency may not ask again for, deny on, or add conditions to environmental
  requirements already assessed, and the titular files the RCA as soon as it is notified
  (`reforms.md`).
- Agencies must tell the SMA of every PAS request, saying whether an RCA was attached; if the
  SMA finds the project needed an RCA and has none, the agency abstains and informs the SEA
  (RSEIA art. 109; Ley art. 24).
- **Trap:** the RSEIA text is intact for all of 111-160, but the law behind **art. 121 was
  repealed**: Código de Minería art. 17 N° 2 reads "Suprimido" (Ley 21.600 art. 154,
  2023-09-06). Do not treat PAS 121 as an obtainable permit without legal advice.
- **Same trap, two more rows:** PAS 118 rests on DS 314/2004 MINECON, which BCN records as
  derogated (last version 2016-01-27; the replacing rule was not identified); PAS 158 cites
  Código de Aguas art. 66, but artificial recharge is now in **art. 66 bis** (prior favourable
  DGA report; rainwater recharge exempt).
- RSEIA arts. 130 and 154 cover regions XV, I and II; Código de Aguas arts. 58 and 63 now also
  reach Atacama and Coquimbo (the RSEIA predates that change).

## The PAS flow

How a PAS moves through the evaluation (RSEIA arts. 107-109; Ley arts. 8, 15, 18, 24; Ley
21.770 art. 4). The same path runs for a DIA and an EIA; the deadlines differ (agency reports
E 30 / D 15 días; deemed grant E 15 / D 10 días).

```mermaid
flowchart TD
    NEED["Project needs a permit listed in<br/>RSEIA arts. 111-160"] --> FILE["Titular lists each applicable PAS and proves its<br/>requirements in the DIA/EIA (plan de cumplimiento)<br/>RSEIA arts. 18 l, 19 c, 107"]
    FILE -. "every PAS request" .-> SMAN["Agency informs the SMA; if the project needed<br/>an RCA and lacks one, the agency abstains<br/>RSEIA art. 109 · Ley art. 24"]
    FILE --> REP["Each agency reports on the PAS in its remit:<br/>applicability, requirements, technical content<br/>E 30 / D 15 días · RSEIA arts. 35, 47, 107"]
    FILE -. "industrial or storage site where<br/>a planning instrument requires it" .-> P161["Health authority pronounces on the industrial<br/>qualification during the evaluation (not a permit)<br/>RSEIA art. 161"]
    REP --> OK{"Requirements<br/>proven?"}
    OK -->|"No, curable"| ICS["ICSARA asks for the missing content;<br/>titular answers in an Adenda<br/>RSEIA arts. 38 h, 50 e"]
    ICS --> REP
    OK -->|"Yes"| ICE["ICE: the PAS and their conditions<br/>go to the vote · RSEIA arts. 44 m, 56 i"]
    P161 -.-> ICE
    ICE --> VOTE{"Can the Comisión or Director<br/>rule on the project?"}
    VOTE -->|"No: a needed sectoral<br/>pronouncement is missing"| DG["Agency required to issue it: E 15 / D 10 días;<br/>then the RCA records it as granted<br/>Ley arts. 15, 18 · RSEIA arts. 46, 58 · Ley 21.770 art. 4 a<br/>(no deemed grant for art. 161)"]
    DG --> RCA
    VOTE -->|"Yes"| RCA{"RCA"}
    RCA -->|"Favourable"| KIND{"Kind of PAS"}
    RCA -->|"Unfavourable"| DENY["Agencies must deny the PAS (mixtos: on the<br/>environmental requirements), until a contrary<br/>decision is notified · RSEIA art. 108 · Ley art. 24"]
    KIND -->|"únicamente ambiental<br/>arts. 111-130"| G1["Granted under the RCA's conditions: the agency issues it<br/>inside the evaluation, conditioned on the RCA (Ley 21.770 art. 4 a);<br/>otherwise on showing the RCA, 'sin más trámite' (RSEIA art. 108)"]
    KIND -->|"mixto<br/>arts. 131-160"| G2["RCA certifies the environmental requirements; the agency<br/>rules only on the non-environmental part (may start before<br/>the RCA) and adds no environmental conditions;<br/>titular files the RCA once notified · RSEIA art. 108 · Ley 21.770 art. 4 a"]
```

## The permits

Agency: **confirmed** = named in the cited law's text, or, where the row says so, in the SEA's
guía trámite for that PAS (RSEIA art. 110); *inferred* = not named, best reading.

| Art. | Permit | Legal basis | Agency (id) |
|---|---|---|---|
| 111 | Dumping from ships, platforms or port works into Chilean waters | DS 1/1992 MINDEF art. 108 | confirmed `autoridad-maritima` ("la Dirección General", i.e. DIRECTEMAR; DS 1/1992 art. 4 c) |
| 112 | Shore facilities receiving oily mixtures in ports | DS 1/1992 MINDEF art. 113 | confirmed `autoridad-maritima` ("la Dirección General", i.e. DIRECTEMAR; DS 1/1992 art. 4 c) |
| 113 | Treatment plants for oily mixtures discharging to water | DS 1/1992 MINDEF art. 116 | confirmed `autoridad-maritima` ("la Dirección General", i.e. DIRECTEMAR; DS 1/1992 art. 4 c) |
| 114 | Marine terminals and pipelines carrying pollutants | DS 1/1992 MINDEF art. 117 | confirmed `autoridad-maritima` ("aprobadas y autorizadas por la Autoridad Marítima") |
| 115 | Discharging harmful substances into water | DS 1/1992 MINDEF art. 140 | confirmed `autoridad-maritima` ("la Dirección General", i.e. DIRECTEMAR; DS 1/1992 art. 4 c) |
| 116 | Aquaculture | DS 430/1991 (LGPA) art. 87 | confirmed `subpesca` (SEA guía trámite PAS 116, 2021) |
| 117 | Restocking and seeding of aquatic species (recreational fishing) | Ley 20.256 art. 11 | confirmed `subpesca` (or its Director Zonal) |
| 118 | Aquaculture in management areas (AMERB) | DS 314/2004 MINECON art. 7 | `subpesca` under the last text (arts. 7, 11), but **DS 314/2004 is derogated** (see trap) |
| 119 | Research fishing | DS 430/1991 (LGPA) art. 99 | confirmed `subpesca` |
| 120 | Works in a Santuario de la Naturaleza | Ley 17.288 art. 31 | confirmed `sbap` by text ("autorización previa del Servicio"; RSEIA 6º transitorio kept it with `cmn` only until the SBAP law, published 2023-09-06). The repeal of art. 31 (Ley 21.600 art. 152 N° 3) takes effect only after the reclassification process (4º and 5º transitorios). The SEA reported taking part in the launch of SBAP's operations on 2026-02-02 (https://www.sea.gob.cl/noticias/servicio-de-evaluacion-ambiental-participa-en-lanzamiento-de-operaciones-de-sbap); no official text read gives the start date. **Not verified:** when SBAP began ruling on PAS 120 |
| 121 | Mining in national parks, reserves or natural monuments | Código de Minería art. 17 N° 2 | **underlying permit repealed** (see trap) |
| 122 | Mining in guano deposits or places of historical or scientific interest | Código de Minería art. 17 N° 6 | confirmed `presidente-republica` |
| 123 | Releasing wildlife into the wild | Ley 19.473 art. 25 | confirmed `sag` jointly with `sbap` |
| 124 | Capturing protected species to control animals seriously harming the ecosystem | Ley 19.473 art. 9 | confirmed `sag` |
| 125 | Mine works that strike groundwater or affect flows | Código Sanitario art. 74 | confirmed health authority (law says "Servicio Nacional de Salud"; today *inferred* `seremi-salud`) |
| 126 | Sludge facilities of sewage treatment plants | DS 4/2009 SEGPRES art. 9 | confirmed health authority ("aprobado por la Autoridad Sanitaria"; `seremi-salud`) |
| 127 | Felling Alerce | DS 490/1976 MINAGRI art. 2 | *inferred* `conaf` (DS 490/1976 text not obtainable from BCN on 2026-12-05; CONAF authorises the other monumento-natural species, DS 43/1990 and DS 13/1995) |
| 128 | Felling live Araucaria | DS 43/1990 MINAGRI art. 2 | confirmed `conaf` (DS 43/1990) |
| 129 | Felling Queule, Pitao, Belloto, Ruil | DS 13/1995 MINAGRI art. 2 | confirmed `conaf`, its Director Ejecutivo (DS 13/1995 N° 2) |
| 130 | New groundwater extraction feeding vegas and bofedales | Código de Aguas arts. 63, 64 | confirmed `dga` |
| 131 | Works on Monumentos Históricos | Ley 17.288 arts. 11, 12 | confirmed `cmn` |
| 132 | Archaeological, anthropological, palaeontological excavation | Ley 17.288 arts. 22, 23 | confirmed `cmn` |
| 133 | Building in a Zona Típica | Ley 17.288 art. 30 | confirmed `cmn` |
| 134 | Siting nuclear and radioactive installations | Ley 18.302 arts. 4, 67 | confirmed `cchen` (nuclear installations and first-category radioactive ones), "Servicios de Salud" for the rest; nuclear power plants, enrichment and reprocessing plants and permanent waste repositories also need a supreme decree through the Ministerio de Energía (Ley 18.302 art. 4) |
| 135 | Tailings dams | DS 248/2006 MINMINERÍA art. 9 | confirmed `sernageomin` (DS 248/2006 art. 9; SEA guía PAS 135) |
| 136 | Waste-rock dumps or ore stockpiles | DS 132/2002 MINMINERÍA art. 339 | confirmed `sernageomin` (DS 132/2002 art. 339; SEA guía PAS 136) |
| 137 | Mine closure plan | Ley 20.551 art. 6 | confirmed `sernageomin` |
| 138 | Sewage collection, treatment and disposal works | Código Sanitario art. 71 b | confirmed health authority (*inferred* `seremi-salud`) |
| 139 | Industrial or mining waste-water works | Código Sanitario art. 71 b | confirmed health authority (*inferred* `seremi-salud`) |
| 140 | Waste treatment plants and dumps | Código Sanitario arts. 79, 80 | confirmed health authority (*inferred* `seremi-salud`) |
| 141 | Sanitary landfill | DS 189/2005 MINSAL art. 5 | confirmed health authority: "un proyecto de ingeniería aprobado por la Autoridad Sanitaria" (`seremi-salud`; DS 189/2005 MINSAL art. 5) |
| 142 | Hazardous waste storage | DS 148/2003 MINSAL art. 29 | confirmed health authority, "autorización sanitaria de instalación" (`seremi-salud`) |
| 143 | Hazardous waste transport and facilities | DS 148/2003 art. 36 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 144 | Hazardous waste disposal | DS 148/2003 art. 44 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 145 | Hazardous waste recycling | DS 148/2003 art. 52 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 146 | Hunting protected species (research, breeding, sustainable use) | Ley 19.473 art. 9 | confirmed `sag` |
| 147 | Collecting eggs and young (science, breeding) | Ley 19.473 art. 5 | confirmed `sag` |
| 148 | Felling native forest | Ley 20.283 art. 5 | confirmed `conaf` |
| 149 | Felling plantations on forestry-suited land | DL 701/1974 art. 21 | confirmed `conaf` by the SEA guía PAS 149 (current DL 701 art. 21 not read) |
| 150 | Intervening classified native plant species in native forest | Ley 20.283 art. 19 | confirmed `conaf`, with a favourable report of `sbap` (Ley 20.283 art. 19 inc. 3) |
| 151 | Clearing xerophytic formations | Ley 20.283 art. 60; DS 93/2008 MINAGRI art. 3 | confirmed `conaf` |
| 152 | Managing native preservation forest | Ley 20.283 art. 2 N° 4; DS 93/2008 art. 4 | *inferred* `conaf`: no agency named, but CONAF approves the planes de manejo (Ley 20.283 arts. 2 N° 4, 5; DS 93/2008) |
| 153 | Felling isolated trees in declared protection areas | Ley 18.378 art. 4 | *inferred*: the law says "en la forma y condiciones que señale el Ministerio de Agricultura" (`ministerio-agricultura`); CONAF not named |
| 154 | Exploration in zones feeding vegas and bofedales | Código de Aguas art. 58 | confirmed `dga` |
| 155 | Certain hydraulic works | Código de Aguas art. 294 | confirmed `dga` |
| 156 | Channel modifications | Código de Aguas arts. 41, 171 | confirmed `dga` |
| 157 | Regulation or defence works on natural channels | Código de Aguas art. 171 | confirmed `dga`, which grants it; also needs `doh` approval, 30 días hábiles (Código de Aguas art. 171 N° 1; SEA guía PAS 157, 2022) |
| 158 | Artificial aquifer recharge | Código de Aguas art. 66 (now art. 66 bis) | confirmed `dga`: now art. 66 bis, prior favourable DGA report (see trap) |
| 159 | Gravel and sand extraction from riverbeds | Ley 11.402 art. 11 | confirmed `municipalidad`, after a favourable report of the Dirección General de Obras Públicas (`dgop`) |
| 160 | Subdividing or building on rural land outside urban limits | DFL 458/1975 (LGUC) art. 55 incs. 3-4 | confirmed: subdivision authorised by `seremi-agricultura` after a favourable report of `seremi-minvu`; construction needs favourable reports of `seremi-minvu` and `sag` before the municipal works department (`dom`) approves. DS 297/2020 Interior moved the art. 55 reports to the `gobierno-regional` where a PRI/PRM regulates the area, but only **temporarily**: one year from the end of a 270-día period after publication (arts. 4, 6; published 2021-12-31), i.e. to about 2023-09; BCN's consolidated text (version 2023-01-06, the latest read) has no extension; a later renewal was not checked. The SEA's 2023 resolution (Res. Ex. 202399101279) still named both |
| 161 | Pronouncement on the industrial qualification of a facility (not a permit) | RSEIA art. 161 | confirmed `seremi-salud`, case by case (RSEIA art. 161; OGUC art. 4.14.2) |
