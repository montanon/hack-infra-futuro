# Enforcement (SMA) and SNIFA
- Sources: https://portal.sma.gob.cl/index.php/que-es-la-sma/, https://portal.sma.gob.cl/index.php/datos-abiertos/, https://snifa.sma.gob.cl/, https://snifa.sma.gob.cl/DatosAbiertos, Ley 19.300 arts. 11 bis, 24, 25 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667, Ley 20.417 art. 2 (LOSMA) arts. 3, 24-26, 36-38, 42, 56 (consolidated 2023-09-06, checked 2026-12-05)
- Last verified: 2026-12-05
- Confidence: official

## The SMA

The Superintendencia del Medio Ambiente (created by Ley 20.417; enforcement powers since
28 December 2012) has the **exclusive** power to monitor and enforce RCAs, decontamination
plans (PPDA), quality and emission norms and management plans. It inspects directly, through
sectoral agencies, or through accredited third parties. In the SEIA specifically it:

- decides **fraccionamiento** (Ley art. 11 bis) and **elusión**, and can require a project to
  enter the SEIA, each time after an SEA report (LOSMA art. 3 i, j, k; such projects then
  appear in the SEIA as "requerimiento de ingreso");
- sanctions breaches of RCA conditions (Ley art. 25);
- approves **compliance programmes** (programas de cumplimiento), which can also send a project
  into the SEIA;
- keeps the public register of RCAs and receives pertinencia answers from the SEA.

**Sanctions and procedure** (Ley 20.417 art. 2, the LOSMA, consolidated 2023-09-06):

| Rule | LOSMA |
|---|---|
| Infringements are **gravísimas** (irreparable damage; serious harm to health; an art. 10 project run outside the SEIA with an art. 11 effect; repeat graves, ...), **graves** (repairable damage; significant health risk; an art. 10 project outside the SEIA otherwise; serious breach of RCA measures; ignoring SMA orders, ...) or **leves** (the rest) | art. 36 |
| Sanctions: written warning; fine of 1 to 10,000 UTA; temporary or permanent closure; revocation of the RCA | art. 38 |
| Offences prescribe after 3 años, interrupted by notified charges | art. 37 |
| Compliance programme within 10 días of charges: approval suspends the procedure; compliance ends it; breach restarts it with up to double the fine | art. 42 |
| Inspections by the SMA, by accredited third parties (entidades técnicas acreditadas) or by sectoral agencies, under SMA instructions | arts. 24-26 |
| Claim against the SMA: Tribunal Ambiental within 15 días hábiles; paying a fine within 5 días hábiles without claiming cuts it by 25% | art. 56 |
| The Tribunal Ambiental authorises certain SMA provisional measures, and closure and RCA-revocation sanctions go to it in consultation | Ley 20.600 art. 17 N° 4 |

The full flow is in `process-map.md` (phase 5).

## SNIFA (Sistema Nacional de Información de Fiscalización Ambiental)

https://snifa.sma.gob.cl is the public enforcement record:

| Section | Contents |
|---|---|
| Catastro de Unidades Fiscalizables | Every regulated site: location, applicable instruments, inspection and sanction history |
| Fiscalizaciones | Inspections |
| Procedimientos Sancionatorios | Sanction proceedings |
| Medidas Provisionales | Interim measures |
| Requerimientos de Ingreso | SMA orders to enter the SEIA |
| Registro público de sanciones | Final sanctions |
| Normativa Ambiental | Instruments, including **RCAs** (`/Instrumento/Index/1`), PPDA, emission and quality norms |
| Programa de Cumplimiento | Compliance programmes |
| Resoluciones | Inspection programmes, general instructions, repair plans, **RCA lapse (caducidad) and validity** |
| Dictámenes and Sentencias | Comptroller opinions and court rulings on environmental matters |
| Seguimiento Ambiental | Self-reported monitoring data for RCAs and PPDA |

## Open data

The SNIFA "Datos Abiertos" page offers **downloads, not an API**; each dataset links to a
Google Drive folder:

| Dataset | Since |
|---|---|
| Termoeléctricas (DS 13/2011) | 2014 |
| RILES (DS 90/2000, DS 46/2002) | 2017 |
| Unidades Fiscalizables e Instrumentos | — |
| Fiscalizaciones | — |
| Sancionatorios | — |
| Sanciones Firmes | — |
| Responsabilidad Extendida del Productor | — |
| Monitoreo de biodiversidad | — |

The SMA warns the data are as **reported by the regulated parties**, not processed or verified.
The SMA also publishes on datos.gob.cl (organisation `superintendencia_del_medio_ambiente`).
Other SMA tools: IDE SMA (https://ide.sma.gob.cl/). **Not in docs:** an API or file formats.
