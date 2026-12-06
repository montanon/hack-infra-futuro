# Holidays (feriados legales) 2021-2027
- Sources: https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=2977, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=19668, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=19973, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=20148, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=20215, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=20299, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=20983, https://www.leychile.cl/Consulta/obtxml?opt=7&idLey=21357, https://www.leychile.cl/Consulta/obtxml?opt=7&idNorma=1181203 (Ley 21.482), Dirección del Trabajo, Ord. N°594/23 (2024-08-29) http://www.dt.gob.cl/legislacion/1624/w3-article-126661.html, press calendars per year (listed below)
- Last verified: 2026-12-05
- Confidence: second-hand

The national holidays that make a weekday a día inhábil for SEIA plazos, each with the law that
fixes it, for 2021-2027. The kernel's calendar (`formal/lean/Seia/Calendar.lean`, ADR-0022) is
this list; `Seia.ClockProofs` proves the list equals the rules below applied year by year.

**Confidence.** The rules are **official** (law texts read on leychile.cl, 2026-12-05/06; the
Dirección del Trabajo's Ord. N°594/23). Applying them to each year is computed, and each year was
cross-checked against a press calendar (second-hand), and against e-SEIA's own counts (official,
below). Hence the file is second-hand. In the kernel's data each holiday carries an `unverified` note
saying why when it is not confirmed by an official source: the solstice dates of 2022-2025 and
2027, every 1 May (see the rules), and all of 2027 (still ahead).

## Traps

- **Días hábiles exclude Saturday** (Monday to Friday, holidays excluded, counted from the day
  after notification; RSEIA art. 23, `overview.md`). A holiday on a weekend changes nothing.
- **Movable holidays move by different laws**: 29 June and 12 October go to a Monday (Ley
  19.668); 31 October goes to a Friday (Ley 20.299); the extra Fiestas Patrias day is the 17th or
  the 20th (Ley 20.983, Código del Trabajo art. 35 ter); 2 January only after a Sunday 1 January
  (Ley 20.983). The solstice holiday is 20 or 21 June (Ley 21.357).
- **One-off laws add days**: 16 September 2022 (Ley 21.482). Check the Diario Oficial for new
  ones before relying on 2027.
- **Regional holidays are not in the calendar** (see Gaps).
- **Checked against e-SEIA**: the kernel's calendar, counting días hábiles after the start day
  up to and including the end day, gives 249 for ST5 (2024-04-18 → 2025-04-21; e-SEIA Plazos
  view 78 + 171) and 506 for HVDC Kimal - Lo Aguirre (2023-10-31 → 2025-11-13; 167 + 339),
  exactly e-SEIA's numbers (`benchmark-cases.md`, `benchmark-kimal-lo-aguirre.md`). Including
  the start day instead gives 250 and 507, so e-SEIA also counts from the day after.

## The rules

| Holiday | Date or rule | Law (official, leychile.cl unless noted) |
|---|---|---|
| Año Nuevo; Asunción; Todos los Santos; Inmaculada Concepción; Navidad | 1 Jan, 15 Aug, 1 Nov, 8 Dec, 25 Dec | Ley 2.977 art. 1 N° 2 (1927); DT Ord. N°594/23 lists them as in force |
| Viernes y Sábado Santo | Friday and Saturday of Holy Week | Ley 2.977 art. 1 N° 3 |
| Glorias Navales | 21 May | Ley 2.977 art. 1 N° 5 |
| Independencia; Glorias del Ejército | 18 and 19 Sep | Ley 2.977 art. 1 N° 4-5 |
| Día Nacional del Trabajo | 1 May | Ley 19.973 art. 2 makes it "obligatorio e irrenunciable" for commerce, which presupposes it is a feriado. **Not in docs:** the norm that first declared it (press: 1931) was not located |
| San Pedro y San Pablo | 29 Jun; on Tue-Thu moved to that week's Monday, on Fri to the next Monday | Ley 2.977 art. 1 N° 2; Ley 19.668 artículo único |
| Encuentro de Dos Mundos | 12 Oct; moved as 29 Jun | Ley 19.668 artículo único (it names the day; the base law, Ley 3.810 per press, not read) |
| Virgen del Carmen | 16 Jul, fixed | Ley 20.148 art. 1 (replaced Corpus Christi; art. 2 removed Corpus from Ley 19.668) |
| Iglesias Evangélicas y Protestantes | 31 Oct; on a Wednesday moved to that Friday, on a Tuesday to the Friday before | Ley 20.299 arts. 1-2 |
| Feriado adicional de Año Nuevo | Monday 2 Jan when 1 Jan is a Sunday | Ley 20.983 artículo único |
| Feriado adicional de Fiestas Patrias | Friday 17 Sep when 18-19 are Sat-Sun | Ley 20.983 artículo único |
| Feriado adicional de Fiestas Patrias | Monday 17 Sep when 18-19 are Tue-Wed; Friday 20 Sep when Wed-Thu | Código del Trabajo art. 35 ter, added by Ley 20.215 art. 1 ("será feriado") |
| Día Nacional de los Pueblos Indígenas | The day of the southern winter solstice; 21 Jun in 2021 | Ley 21.357 artículo único and art. transitorio (DO 2021-06-19) |
| One-off | 16 Sep 2022 | Ley 21.482 (DO 2022-09-10) |
| Election and plebiscite days | The voting day | Ley 18.700 art. 169 (cited in Ley 19.973 art. 3; DT Ord. N°594/23 cites DFL 2/2017) |

Weekday anchor: Ley 20.215's art. transitorio declares a holiday on "lunes 17 de septiembre de
2007"; the kernel's weekday function is proved to agree.

## Per-year checks

| Year | Checked against (second-hand) | Notes |
|---|---|---|
| 2021 | pauta.cl calendar, 2021-10-05 (whole year); redgol.cl, 2021-08-08 | Elections 15-16 May (Sat-Sun), 13 Jun, 18 Jul, 21 Nov, 19 Dec (Sundays) |
| 2022 | cnnchile.com "listado completo feriados 2022" (January 2022) | 16 Sep added later by Ley 21.482 (official). Plebiscite 4 Sep (Sunday) |
| 2023 | 24horas.cl calendario oficial 2023; redgol.cl and chocale.cl for 2 Jan and 27 Oct | Elections 7 May, 17 Dec (Sundays) |
| 2024 | biobiochile.cl, 2023-12-08 | Elections 9 Jun, 27 Oct, 24 Nov (Sundays) |
| 2025 | 24horas.cl calendario oficial 2025, 2025-07-15 | Elections 29 Jun, 16 Nov, 14 Dec (Sundays) |
| 2026 | 24horas.cl calendario 2026, 2026-01-02 | No election ("no tendrá elecciones"). Solstice on Sunday 21 Jun |
| 2027 | 24horas.cl calendario 2027, 2026-11-18 | **Future: pending** any one-off law or election not yet known. Solstice date (21 Jun) **unverified** against an astronomical source |

Solstice dates (Ley 21.357 names no authority that fixes them): 2022 and 2023 on 21 Jun, 2024
and 2025 on 20 Jun, as the press calendars of those years report; **unverified** against SHOA.
2026 falls on a Sunday either way. Easter dates match every year's press calendar.

Election days are holidays, but every national vote 2021-2025 fell on a Saturday or Sunday, so
the calendar does not list them. A weekday vote would need a row.

## Gaps

- **Regional holidays** are not in the calendar: Arica y Parinacota 7 Jun (Ley 20.663 per
  press), Chillán and Chillán Viejo 20 Aug (Ley 20.768 per press), 8 Sep 2023 Antofagasta and 20
  Sep 2023 Coquimbo (Ley 21.609, DT Ord. N°594/23), and a Magallanes 21 Sep announced in 2026
  (instrument not found). Whether a regional holiday makes a day inhábil for a SEIA plazo in that
  region is **not in docs**; ask a lawyer.
- **Ascensión and Corpus Christi** are in Ley 2.977's text as leychile.cl serves it (version
  1927). Corpus was replaced by Ley 20.148; Ascensión is in no current official list (DT Ord.
  N°594/23) and no press calendar. The norm that removed it was not located.
- **31 December** is a bank holiday (Ley 21.791 per press), not a feriado legal: not in the
  calendar.
- **2028 onwards** is not covered: the kernel refuses dates past 2027-12-31.

## The calendar, weekday holidays

### 2021

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2021-01-01 | Fri | Año Nuevo | Ley 2.977 art. 1 N° 2 |
| 2021-04-02 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2021-05-21 | Fri | Día de las Glorias Navales | Ley 2.977 art. 1 N° 5 |
| 2021-06-21 | Mon | Día Nacional de los Pueblos Indígenas | Ley 21.357 art. transitorio |
| 2021-06-28 | Mon | San Pedro y San Pablo | Ley 2.977 art. 1 N° 2; Ley 19.668 |
| 2021-07-16 | Fri | Virgen del Carmen | Ley 20.148 art. 1 |
| 2021-09-17 | Fri | Feriado adicional de Fiestas Patrias | Ley 20.983 |
| 2021-10-11 | Mon | Encuentro de Dos Mundos | Ley 19.668 |
| 2021-11-01 | Mon | Día de Todos los Santos | Ley 2.977 art. 1 N° 2 |
| 2021-12-08 | Wed | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 04-03 Sábado Santo; 05-01 Día Nacional del Trabajo; 08-15 Asunción de la Virgen; 09-18 Independencia Nacional; 09-19 Día de las Glorias del Ejército; 10-31 Día de las Iglesias Evangélicas y Protestantes; 12-25 Navidad.

### 2022

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2022-04-15 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2022-06-21 | Tue | Día Nacional de los Pueblos Indígenas | Ley 21.357 |
| 2022-06-27 | Mon | San Pedro y San Pablo | Ley 2.977 art. 1 N° 2; Ley 19.668 |
| 2022-08-15 | Mon | Asunción de la Virgen | Ley 2.977 art. 1 N° 2 |
| 2022-09-16 | Fri | Feriado nacional 16 de septiembre de 2022 | Ley 21.482 |
| 2022-09-19 | Mon | Día de las Glorias del Ejército | Ley 2.977 art. 1 N° 5 |
| 2022-10-10 | Mon | Encuentro de Dos Mundos | Ley 19.668 |
| 2022-10-31 | Mon | Día de las Iglesias Evangélicas y Protestantes | Ley 20.299 arts. 1-2 |
| 2022-11-01 | Tue | Día de Todos los Santos | Ley 2.977 art. 1 N° 2 |
| 2022-12-08 | Thu | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 01-01 Año Nuevo; 04-16 Sábado Santo; 05-01 Día Nacional del Trabajo; 05-21 Día de las Glorias Navales; 07-16 Virgen del Carmen; 09-18 Independencia Nacional; 12-25 Navidad.

### 2023

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2023-01-02 | Mon | Feriado adicional de Año Nuevo | Ley 20.983 |
| 2023-04-07 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2023-05-01 | Mon | Día Nacional del Trabajo | Ley 19.973 art. 2 |
| 2023-06-21 | Wed | Día Nacional de los Pueblos Indígenas | Ley 21.357 |
| 2023-06-26 | Mon | San Pedro y San Pablo | Ley 2.977 art. 1 N° 2; Ley 19.668 |
| 2023-08-15 | Tue | Asunción de la Virgen | Ley 2.977 art. 1 N° 2 |
| 2023-09-18 | Mon | Independencia Nacional | Ley 2.977 art. 1 N° 4 |
| 2023-09-19 | Tue | Día de las Glorias del Ejército | Ley 2.977 art. 1 N° 5 |
| 2023-10-09 | Mon | Encuentro de Dos Mundos | Ley 19.668 |
| 2023-10-27 | Fri | Día de las Iglesias Evangélicas y Protestantes | Ley 20.299 arts. 1-2 |
| 2023-11-01 | Wed | Día de Todos los Santos | Ley 2.977 art. 1 N° 2 |
| 2023-12-08 | Fri | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |
| 2023-12-25 | Mon | Navidad | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 01-01 Año Nuevo; 04-08 Sábado Santo; 05-21 Día de las Glorias Navales; 07-16 Virgen del Carmen.

### 2024

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2024-01-01 | Mon | Año Nuevo | Ley 2.977 art. 1 N° 2 |
| 2024-03-29 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2024-05-01 | Wed | Día Nacional del Trabajo | Ley 19.973 art. 2 |
| 2024-05-21 | Tue | Día de las Glorias Navales | Ley 2.977 art. 1 N° 5 |
| 2024-06-20 | Thu | Día Nacional de los Pueblos Indígenas | Ley 21.357 |
| 2024-07-16 | Tue | Virgen del Carmen | Ley 20.148 art. 1 |
| 2024-08-15 | Thu | Asunción de la Virgen | Ley 2.977 art. 1 N° 2 |
| 2024-09-18 | Wed | Independencia Nacional | Ley 2.977 art. 1 N° 4 |
| 2024-09-19 | Thu | Día de las Glorias del Ejército | Ley 2.977 art. 1 N° 5 |
| 2024-09-20 | Fri | Feriado adicional de Fiestas Patrias | Código del Trabajo art. 35 ter |
| 2024-10-31 | Thu | Día de las Iglesias Evangélicas y Protestantes | Ley 20.299 arts. 1-2 |
| 2024-11-01 | Fri | Día de Todos los Santos | Ley 2.977 art. 1 N° 2 |
| 2024-12-25 | Wed | Navidad | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 03-30 Sábado Santo; 06-29 San Pedro y San Pablo; 10-12 Encuentro de Dos Mundos; 12-08 Inmaculada Concepción.

### 2025

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2025-01-01 | Wed | Año Nuevo | Ley 2.977 art. 1 N° 2 |
| 2025-04-18 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2025-05-01 | Thu | Día Nacional del Trabajo | Ley 19.973 art. 2 |
| 2025-05-21 | Wed | Día de las Glorias Navales | Ley 2.977 art. 1 N° 5 |
| 2025-06-20 | Fri | Día Nacional de los Pueblos Indígenas | Ley 21.357 |
| 2025-07-16 | Wed | Virgen del Carmen | Ley 20.148 art. 1 |
| 2025-08-15 | Fri | Asunción de la Virgen | Ley 2.977 art. 1 N° 2 |
| 2025-09-18 | Thu | Independencia Nacional | Ley 2.977 art. 1 N° 4 |
| 2025-09-19 | Fri | Día de las Glorias del Ejército | Ley 2.977 art. 1 N° 5 |
| 2025-10-31 | Fri | Día de las Iglesias Evangélicas y Protestantes | Ley 20.299 arts. 1-2 |
| 2025-12-08 | Mon | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |
| 2025-12-25 | Thu | Navidad | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 04-19 Sábado Santo; 06-29 San Pedro y San Pablo; 10-12 Encuentro de Dos Mundos; 11-01 Día de Todos los Santos.

### 2026

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2026-01-01 | Thu | Año Nuevo | Ley 2.977 art. 1 N° 2 |
| 2026-04-03 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2026-05-01 | Fri | Día Nacional del Trabajo | Ley 19.973 art. 2 |
| 2026-05-21 | Thu | Día de las Glorias Navales | Ley 2.977 art. 1 N° 5 |
| 2026-06-29 | Mon | San Pedro y San Pablo | Ley 2.977 art. 1 N° 2; Ley 19.668 |
| 2026-07-16 | Thu | Virgen del Carmen | Ley 20.148 art. 1 |
| 2026-09-18 | Fri | Independencia Nacional | Ley 2.977 art. 1 N° 4 |
| 2026-10-12 | Mon | Encuentro de Dos Mundos | Ley 19.668 |
| 2026-12-08 | Tue | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |
| 2026-12-25 | Fri | Navidad | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 04-04 Sábado Santo; 06-21 Día Nacional de los Pueblos Indígenas; 08-15 Asunción de la Virgen; 09-19 Día de las Glorias del Ejército; 10-31 Día de las Iglesias Evangélicas y Protestantes; 11-01 Día de Todos los Santos.

### 2027

| Date | Day | Holiday | Law |
|---|---|---|---|
| 2027-01-01 | Fri | Año Nuevo | Ley 2.977 art. 1 N° 2 |
| 2027-03-26 | Fri | Viernes Santo | Ley 2.977 art. 1 N° 3 |
| 2027-05-21 | Fri | Día de las Glorias Navales | Ley 2.977 art. 1 N° 5 |
| 2027-06-21 | Mon | Día Nacional de los Pueblos Indígenas | Ley 21.357 |
| 2027-06-28 | Mon | San Pedro y San Pablo | Ley 2.977 art. 1 N° 2; Ley 19.668 |
| 2027-07-16 | Fri | Virgen del Carmen | Ley 20.148 art. 1 |
| 2027-09-17 | Fri | Feriado adicional de Fiestas Patrias | Ley 20.983 |
| 2027-10-11 | Mon | Encuentro de Dos Mundos | Ley 19.668 |
| 2027-11-01 | Mon | Día de Todos los Santos | Ley 2.977 art. 1 N° 2 |
| 2027-12-08 | Wed | Inmaculada Concepción | Ley 2.977 art. 1 N° 2 |

On a weekend (no effect on días hábiles): 03-27 Sábado Santo; 05-01 Día Nacional del Trabajo; 08-15 Asunción de la Virgen; 09-18 Independencia Nacional; 09-19 Día de las Glorias del Ejército; 10-31 Día de las Iglesias Evangélicas y Protestantes; 12-25 Navidad.
