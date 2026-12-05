# Enforcement (SMA) and SNIFA
- Sources: https://portal.sma.gob.cl/index.php/que-es-la-sma/, https://portal.sma.gob.cl/index.php/datos-abiertos/, https://snifa.sma.gob.cl/, https://snifa.sma.gob.cl/DatosAbiertos, Ley 19.300 arts. 11 bis, 24, 25 via https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=30667
- Last verified: 2026-11-29
- Confidence: official

## The SMA

The Superintendencia del Medio Ambiente (created by Ley 20.417; enforcement powers since
28 December 2012) has the **exclusive** power to monitor and enforce RCAs, decontamination
plans (PPDA), quality and emission norms and management plans. It inspects directly, through
sectoral agencies, or through accredited third parties. In the SEIA specifically it:

- decides **fraccionamiento** and **elusión** and can require a project to enter the SEIA
  (Ley art. 11 bis; such projects then appear in the SEIA as "requerimiento de ingreso");
- sanctions breaches of RCA conditions (Ley art. 25);
- approves **compliance programmes** (programas de cumplimiento), which can also send a project
  into the SEIA;
- keeps the public register of RCAs and receives pertinencia answers from the SEA.

**Not in the pages read:** the list of sanction types and the rules for compliance programmes
(both are in Ley 20.417, not ingested yet).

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
