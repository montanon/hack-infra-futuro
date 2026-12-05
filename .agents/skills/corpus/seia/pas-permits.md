# Sectoral environmental permits (PAS), RSEIA arts. 111-161
- Sources: DS 40/2012 arts. 107-161 and 6º transitorio (version 2026-01-21), BCN consolidated text (idNorma 1053563) as of 2026-12-05; for the granting agency, the laws each permit cites, as consolidated by BCN on 2026-12-05: Código de Minería (idNorma 29668) art. 17, Ley de Caza (30840) arts. 5, 9, 25, Ley 17.288 (28892) arts. 11-12, 22-23, 30-31, Código de Aguas (5605) arts. 41, 58, 63, 66, 171, 294, LGUC (13560) art. 55, Ley 11.402 art. 11, Ley 18.378 art. 4, Ley 18.302 art. 67, Ley 20.551 art. 6, Ley 20.283 arts. 5, 19, 60, Ley 20.256 art. 11, LGPA art. 99, Código Sanitario arts. 71, 74, 79, 80, DS 148/2003; audited by an independent review on 2026-12-05
- Last verified: 2026-12-05
- Confidence: unverified

**Why unverified:** article, permit and legal basis are official (RSEIA text), and the agency is
**confirmed from the cited law** for most rows, but no PAS article names its grantor and some
rows remain inferred. The `Agency` column says which. Entity ids are those of `actors.md`.
The "confirmed" readings come from the 2026-12-05 audit of BCN's texts; re-checked directly:
120 (RSEIA 6º transitorio), 121 (Código de Minería art. 17), 123 (Ley de Caza art. 25), 160
(LGUC art. 55) and the 111-130 / 131-160 / 161 split.

## How PAS work

- Every environmental permit for a project in the SEIA is granted **through** the SEIA (Ley
  art. 8). RSEIA Título VII has three paragraphs: **arts. 111-130 únicamente ambientales**
  (the RCA orders the permit granted), **arts. 131-160 mixtos** (the RCA certifies the
  environmental requirements; the agency still rules on the rest), and **art. 161, a
  pronouncement** (industrial qualification of a facility, by the health authority) (RSEIA
  arts. 108, 161; paragraph headings in BCN's text).
- A missing PAS that blocks the decision is deemed granted after 15 (EIA) or 10 (DIA) días;
  a favourable RCA bars refusal on environmental grounds (Ley arts. 15, 18, 24). Since Ley
  21.770 the agency issues the permit inside the evaluation, conditioned on a favourable RCA,
  and may not re-ask environmental requirements for a mixto (Ley 21.770 art. 4; `reforms.md`).
- Agencies must tell the SMA of every PAS request (RSEIA art. 109).
- **Trap:** the RSEIA text is intact for all of 111-160, but the law behind **art. 121 was
  repealed**: Código de Minería art. 17 N° 2 reads "Suprimido" (Ley 21.600 art. 154,
  2023-09-06). Do not treat PAS 121 as an obtainable permit without legal advice.
- RSEIA arts. 130 and 154 cover regions XV, I and II; Código de Aguas arts. 58 and 63 now also
  reach Atacama and Coquimbo (the RSEIA predates that change).

## The permits

Agency: **confirmed** = named in the cited law's text; *inferred* = not named, best reading.

| Art. | Permit | Legal basis | Agency (id) |
|---|---|---|---|
| 111 | Dumping from ships, platforms or port works into Chilean waters | DS 1/1992 MINDEF art. 108 | *inferred* `autoridad-maritima` |
| 112 | Shore facilities receiving oily mixtures in ports | DS 1/1992 MINDEF art. 113 | *inferred* `autoridad-maritima` |
| 113 | Treatment plants for oily mixtures discharging to water | DS 1/1992 MINDEF art. 116 | *inferred* `autoridad-maritima` |
| 114 | Marine terminals and pipelines carrying pollutants | DS 1/1992 MINDEF art. 117 | *inferred* `autoridad-maritima` |
| 115 | Discharging harmful substances into water | DS 1/1992 MINDEF art. 140 | *inferred* `autoridad-maritima` |
| 116 | Aquaculture | DS 430/1991 (LGPA) art. 87 | *inferred* `subpesca` (art. 87 is a regulation mandate) |
| 117 | Restocking and seeding of aquatic species (recreational fishing) | Ley 20.256 art. 11 | confirmed `subpesca` (or its Director Zonal) |
| 118 | Aquaculture in management areas (AMERB) | DS 314/2004 MINECON art. 7 | *inferred* `subpesca` |
| 119 | Research fishing | DS 430/1991 (LGPA) art. 99 | confirmed `subpesca` |
| 120 | Works in a Santuario de la Naturaleza | Ley 17.288 art. 31 | confirmed `sbap` by text ("el Servicio"; RSEIA 6º transitorio kept it with `cmn` only until the SBAP law, published 2023-09-06). Art. 31 is repealed by Ley 21.600 art. 152 with a deferred effect. **Not verified:** the date SBAP took it over in practice |
| 121 | Mining in national parks, reserves or natural monuments | Código de Minería art. 17 N° 2 | **underlying permit repealed** (see trap) |
| 122 | Mining in guano deposits or places of historical or scientific interest | Código de Minería art. 17 N° 6 | confirmed `presidente-republica` |
| 123 | Releasing wildlife into the wild | Ley 19.473 art. 25 | confirmed `sag` jointly with `sbap` |
| 124 | Capturing protected species to control animals seriously harming the ecosystem | Ley 19.473 art. 9 | confirmed `sag` |
| 125 | Mine works that strike groundwater or affect flows | Código Sanitario art. 74 | confirmed health authority (law says "Servicio Nacional de Salud"; today *inferred* `seremi-salud`) |
| 126 | Sludge facilities of sewage treatment plants | DS 4/2009 SEGPRES art. 9 | *inferred* `seremi-salud` |
| 127 | Felling Alerce | DS 490/1976 MINAGRI art. 2 | *inferred* `conaf` |
| 128 | Felling live Araucaria | DS 43/1990 MINAGRI art. 2 | *inferred* `conaf` |
| 129 | Felling Queule, Pitao, Belloto, Ruil | DS 13/1995 MINAGRI art. 2 | *inferred* `conaf` |
| 130 | New groundwater extraction feeding vegas and bofedales | Código de Aguas arts. 63, 64 | confirmed `dga` |
| 131 | Works on Monumentos Históricos | Ley 17.288 arts. 11, 12 | confirmed `cmn` |
| 132 | Archaeological, anthropological, palaeontological excavation | Ley 17.288 arts. 22, 23 | confirmed `cmn` |
| 133 | Building in a Zona Típica | Ley 17.288 art. 30 | confirmed `cmn` |
| 134 | Siting nuclear and radioactive installations | Ley 18.302 arts. 4, 67 | confirmed `cchen` (nuclear installations and first-category radioactive ones); health authority for the rest |
| 135 | Tailings dams | DS 248/2006 MINMINERÍA art. 9 | *inferred* `sernageomin` |
| 136 | Waste-rock dumps or ore stockpiles | DS 132/2002 MINMINERÍA art. 339 | *inferred* `sernageomin` |
| 137 | Mine closure plan | Ley 20.551 art. 6 | confirmed `sernageomin` |
| 138 | Sewage collection, treatment and disposal works | Código Sanitario art. 71 b | confirmed health authority (*inferred* `seremi-salud`) |
| 139 | Industrial or mining waste-water works | Código Sanitario art. 71 b | confirmed health authority (*inferred* `seremi-salud`) |
| 140 | Waste treatment plants and dumps | Código Sanitario arts. 79, 80 | confirmed health authority (*inferred* `seremi-salud`) |
| 141 | Sanitary landfill | DS 189/2005 MINSAL art. 5 | *inferred* `seremi-salud` |
| 142 | Hazardous waste storage | DS 148/2003 MINSAL art. 29 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 143 | Hazardous waste transport and facilities | DS 148/2003 art. 36 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 144 | Hazardous waste disposal | DS 148/2003 art. 44 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 145 | Hazardous waste recycling | DS 148/2003 art. 52 | confirmed "Autoridad Sanitaria" (`seremi-salud`) |
| 146 | Hunting protected species (research, breeding, sustainable use) | Ley 19.473 art. 9 | confirmed `sag` |
| 147 | Collecting eggs and young (science, breeding) | Ley 19.473 art. 5 | confirmed `sag` |
| 148 | Felling native forest | Ley 20.283 art. 5 | confirmed `conaf` |
| 149 | Felling plantations on forestry-suited land | DL 701/1974 art. 21 | *inferred* `conaf` |
| 150 | Intervening classified native plant species in native forest | Ley 20.283 art. 19 | confirmed `conaf` |
| 151 | Clearing xerophytic formations | Ley 20.283 art. 60; DS 93/2008 MINAGRI art. 3 | confirmed `conaf` |
| 152 | Managing native preservation forest | Ley 20.283 art. 2 N° 4; DS 93/2008 art. 4 | *inferred* `conaf` |
| 153 | Felling isolated trees in declared protection areas | Ley 18.378 art. 4 | *inferred*: the law says "en la forma y condiciones que señale el Ministerio de Agricultura" (`ministerio-agricultura`); CONAF not named |
| 154 | Exploration in zones feeding vegas and bofedales | Código de Aguas art. 58 | confirmed `dga` |
| 155 | Certain hydraulic works | Código de Aguas art. 294 | confirmed `dga` |
| 156 | Channel modifications | Código de Aguas arts. 41, 171 | confirmed `dga` |
| 157 | Regulation or defence works on natural channels | Código de Aguas art. 171 | confirmed `dga`; the audit also reads a required `doh` approval in art. 171 N° 1 (not re-checked) |
| 158 | Artificial aquifer recharge | Código de Aguas art. 66 | confirmed `dga` |
| 159 | Gravel and sand extraction from riverbeds | Ley 11.402 art. 11 | confirmed `municipalidad`, after a favourable report of the Dirección General de Obras Públicas (`dgop`) |
| 160 | Subdividing or building on rural land outside urban limits | DFL 458/1975 (LGUC) art. 55 incs. 3-4 | confirmed: subdivision authorised by `seremi-agricultura` with a prior favourable report of `seremi-minvu`; construction needs favourable reports of `seremi-minvu` and `sag` before the municipal works department (`dom`) approves |
| 161 | Pronouncement on the industrial qualification of a facility (not a permit) | RSEIA art. 161 | health authority (`seremi-salud`) per the audit; not re-checked |
