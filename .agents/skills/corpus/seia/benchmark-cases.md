# Benchmark cases: three real data-centre DIAs and one EIA, end to end
- Sources: https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2143763121, https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2161802015, https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=2152236746, https://www.latercera.com/pulso/noticia/segundo-tribunal-ambiental-anula-parcialmente-aprobacion-de-proyecto-cerrillos-data-center-y-ordena-incorporar-efectos-del-cambio-climatico-en-la-evaluacion-ambiental/KWPRU6PQ2NDSPHXBXO3S6D4UAU/, https://www.biobiochile.cl/noticias/nacional/region-metropolitana/2024/02/27/anulan-parcialmente-permiso-de-data-center-de-google-piden-que-incluya-efectos-de-cambio-climatico.shtml, https://www.emol.com/noticias/Economia/2024/09/17/1143027/google-data-center-grau.html, https://media-front.elmostrador.cl/2024/02/2024.02.26_Sentencia_R-271-2020_Acum._R_N%C2%B0_270-2020.pdf (ruling text, e-signed by the Tribunal), https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf (ICSARA), https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797 (ICSARA complementario), https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?modo=normal&id_expediente=2160211381; ST5 PAC opening resolution No. 202413001287 at https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2162567333 (read 2026-12-06)
- Last verified: 2026-12-06
- Confidence: second-hand

<!-- Facts in your own words, each traceable to a source above. Mark gaps as **not in docs**. -->

Confidence is mixed: the e-SEIA facts (timelines, documents, typologies, outcomes in the
files) are **official**. The court ruling is official text read from a **third-party copy**
(hosted by El Mostrador, with the Tribunal's e-signature code, not checked against
tribunalambiental.cl): treat it as second-hand until verified there. Google's ownership and
plans come from the press and are **second-hand**. Hence the file's header says second-hand.

Three real Declaraciones de Impacto Ambiental (DIA) for data centres, all in the Región
Metropolitana, read from e-SEIA in a browser on 2026-12-05. They are of the same kind, so they
can be compared, and each ends differently, so together they cover the whole process:

| # | Case | Outcome | Exercises |
|---|---|---|---|
| 1 | Cerrillos Data Center (Google per press, 2019) | Approved → invalidation requests rejected → Tribunal Ambiental partially annuls (ruling) → RCA renounced | Two ICSARA rounds, PAC request refused (reposición rejected), invalidación, judicial review, renuncia |
| 2 | Datacenter ST5 (Equinix, 2024) | Approved (2025, after DS 30/2023 but before DS 17/2025 and Ley 21.850) | Two ICSARA rounds, field visit, PAC opened for a DIA, PAS, repeated suspensions |
| 3 | Data Center EDCSCL11 (EdgeConneX, 2021) | Withdrawn 4 weeks after the ICSARA | The negative class: ICSARA observations with no adenda |
| 4 | Línea HVDC Kimal - Lo Aguirre (2023), **an EIA, not a data centre** | Approved (RCA 2025-11-13); 2 appeals rejected, 3 still open | The large-project path: EIA, interregional, Indigenous consultation, PAC reopened, 12 PAS. See [benchmark-kimal-lo-aguirre.md](benchmark-kimal-lo-aguirre.md) |

Case 4 is a different class (an interregional EIA for a transmission line). Use it for the process path, not for item-by-item comparison with the three DIAs.

## Traps first

- **The ficha's "Autor" is the office that publishes a resolution, not the body that
  decided it.** All three DIA fichas list "Servicio Evaluación Ambiental Región
  Metropolitana" as the RCA's author, yet the Comisión de Evaluación decided Cerrillos and
  ST5: look for a "Registro de Acta Comisión de Evaluación" in the index, after the RCA
  (checked 2026-12-05). Res. 524/2020 below shows the same trap for the Dirección Ejecutiva.
- **A data centre is not itself a typology.** It enters the SEIA through its parts: diesel
  storage for the emergency generators (RSEIA art. 3 letter **ñ3**, cases 2 and 3) or its
  high-voltage line (letter **b1**, case 1). An entry classifier must find the triggering
  component, not the building's use.
- **The typologies are labels for the rules in force at filing (2019, 2021, 2024), not today.**
  Since DS 17/2025 (2026-01-21), ñ.3 needs flammable storage of **≥ 1,000 t** (was 80,000 kg):
  case 3's 538,537 kg is below it, and so, by a density estimate, is case 2's 337,500 L. b.1 now
  needs lines > 23 kV **and > 2 km**; case 1's line length is not in this file. Re-label
  against the current RSEIA art. 3 (`entry.md`) before training an entry classifier.
- **Días legales are not calendar days.** "Días legales" is e-SEIA's counter of the
  evaluation deadline, which runs in días hábiles (`procedure.md`). e-SEIA shows 72, 78 and 30 días legales
  elapsed, while the calendar spans were about 7, 12.5 and 2.5 months, because the clock stops
  while the proponent answers an ICSARA (`procedure.md`).
- **Names and contacts.** These expedientes show names, e-mails and phone numbers of proponents'
  staff, officials and citizens who asked for PAC. They are public (ADR-0024); this write-up keeps only what the analysis needs.
- The document table on `expedientesEvaluacion.php` loads only after clicking **Buscar**, and
  renders inside an iframe. The page offers a **"Descargar XML"** button per expediente:
  for a **DIA**, "Descargar XML" on its document page returned the form as a 40 KB
  `text/xml` (ST5, 2026-12-05; see `expediente-anatomy.md`). Whether an XML of the whole
  index exists is **not verified**.

URLs: ficha `https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?modo=normal&id_expediente=<id>`;
documents `https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=<id>`;
appeals `https://seia.sea.gob.cl/expediente/expedientesRecursos.php?modo=ficha&id_expediente=<id>`.

## 1. Cerrillos Data Center (id_expediente 2143763121)

DIA, Cerrillos and San Bernardo, USD 200 M, typology b1, proponent Inversiones y Servicios
Dataluna Ltda (a Google subsidiary per press). Two data-centre buildings, an on-site
substation with a 2x110 kV line, diesel emergency generators and **water cooling towers**:
the water use is what the court later found under-assessed. Folio 2019-13-92; 101 documents.

| Date | Event (document) |
|---|---|
| 2019-07-17 | DIA filed |
| 2019-07-19 | Admitted (Res. 394/2019); sectoral bodies asked to report (oficios to ~20 bodies, GORE and 3 municipalities) |
| 2019-08-06 | Comité Técnico |
| 2019-08-09 → 09-10 | Pronouncements: ~17 "con observaciones" (municipalities, DGA, SEREMIs, CMN, SISS), a few "conforme", some "no participación" |
| 2019-08-19 | PAC requested by a group of natural persons |
| 2019-08-29 | **ICSARA** (No. 1552) |
| 2019-09-09 | **Resolution: no PAC** (No. 0532); a reposición against it was rejected (Res. Ex. 0641, 2019-11-08) |
| 2019-10-17 | Suspension extended at proponent's request (Res. 600/2019) |
| 2019-10-30 | **Adenda** |
| 2019-11-15 → 12-06 | Pronouncements on the adenda (several still "con observaciones": DGA, municipalities, CMN, SEREMI Salud) |
| 2019-12-09 | **ICSARA complementario** (No. 2141) |
| 2020-01-22 | **Adenda complementaria** |
| 2020-01-24 | Deadline extended (Res. 058/2020) |
| 2020-02-04 | Comité Técnico; extra report requested from the DGA (aquifer) |
| 2020-02-07 | **ICE** |
| 2020-02-25 | **RCA 127/2020: approved** (Comisión de Evaluación) |
| 2020-04-06, 04-07 | Two **solicitudes de invalidación** of the RCA (shown as "Recurso Administrativo" on the appeals tab; each is its own sub-file) |
| 2020-05-04 | Both merged (Res. 247/2020) and invalidation proceedings opened (Res. 248/2020); the proponent's reposición against opening them rejected (Res. 293/2020, 2020-06-05) |
| 2020-10-28 | **Invalidation rejected** by the SEA's Dirección Ejecutiva (Res. Ex. 524/2020, per the ruling). e-SEIA shows it uploaded on 2021-01-13 by SEA Región Metropolitana |
| 2020-11-11 | Court claims (Ley 20.600 art. 17 Nº 8) against Res. Ex. 524/2020: **R-271-2020** by the Municipalidad de Cerrillos and **R-270-2020** by a group of residents. R-270 was first declared inadmissible; after the Corte Suprema set that aside (its date is not in the ruling), the Tribunal admitted it on 2021-06-23 and joined it to R-271 |
| 2021-07-02 | Rectification of a DIA document (Res. 463) |
| 2022-06-07 | Pertinencia: the SEA rules that replacing water cooling towers with air-cooled chillers (no groundwater use) **needs no new evaluation** (Res. Ex. 202213101388). The municipality then withdrew R-271, and all but one R-270 claimant withdrew |
| 2024-02-26 | **Segundo Tribunal Ambiental**, R-271-2020 (acum. R-270-2020): claim partly upheld; RCA 127/2020 **partially annulled**; the evaluation goes back to before the last ICSARA to assess climate-change effects on the water component (Acuífero Santiago Central) "si así fuere procedente", bearing in mind an eventual change to the cooling system: new ICSARA, new adenda, new pronouncements, new ICE, then a complementary RCA. The rest of the RCA is suspended until then; no costs |
| 2024-09-03 | Proponent's letter renouncing the RCA |
| 2024-09-12 | **Renuncia RCA** accepted (Res. Ex. 202413001362) |

The ruling examines, in order: the claimant's standing (found sufficient); air (emergency
generators), cultural heritage, road impact and the water-treatment plant, **all rejected**
("se rechazará la alegación": the DIA had justified them); and the Acuífero Santiago Central,
**the only ground upheld** (climate change not considered). As a gold label it says both
what a court found missing and what it found adequately assessed: do not label the rejected
grounds as defects.

Traps the case teaches:
- **e-SEIA's "Remitido por" is who uploaded a document, not who issued it.** Res. Ex.
  524/2020 appears as sent by SEA Región Metropolitana, but the Dirección Ejecutiva issued
  it on 2020-10-28. Read the document, not the table.
- **Two routes to court, one now closed.** In 2020 invalidation (Ley 19.880 art. 53) was decided
  by the SEA and then reviewed under Ley 20.600 art. 17 Nº 8, apart from the art. 20
  reclamación. Since 2026-11-01 art. 17 N° 8 excludes the RCA ("exceptuándose la Resolución de
  Calificación Ambiental", Ley 21.850 art. 14) and the invalidación period is one year: the
  route this case took is no longer available against an RCA (`process-map.md`, phase 4).

**Second-hand (press, February and September 2024; La Tercera, BioBioChile, Emol):** Google
said it would not go ahead with this design, and would redesign with air cooling and start a
new evaluation. The remaining R-270-2020 claimant is a private person named in the ruling, not here.

## 2. Datacenter ST5 (id_expediente 2161802015)

DIA, Pudahuel, USD 130 M, typology ñ3 ("Ingreso por tipología (art. 3 del D.S. N°40)"),
proponent Equinix Chile SpA. Four data modules on 42,409 m² of land, 17 diesel generators,
337,500 L of diesel, chillers. Sectoral permits: **PAS 140, 142, 161**. Folio 2024-13-105;
116 documents.

| Date | Event (document) |
|---|---|
| 2024-04-11 | DIA filed |
| 2024-04-18 | Admitted (Res. 202413001177) |
| 2024-05-08 | Field visit record (acta de terreno) |
| 2024-04-26 → 06-13 | Pronouncements: most "con observaciones" (SISS, SEREMI Energía, SAG, DGA, SEREMI MA, CONAF, DGAC, SEREMI Salud, SEREMI MOP, SEREMI MTT, Pudahuel, Sernageomin, CMN, GORE) |
| 2024-05-28 → 06-14 | 16 PAC requests from natural persons |
| 2024-06-03 | **ICSARA** (No. 202413103279) |
| 2024-07-05 | Resolution deciding the PAC requests (No. 202413001287) |
| about 2024-07-24 | The PAC's 20 días hábiles start: the resolution counts them from the last published notice (RSEIA art. 94; [participation.md](participation.md)). The record's "Fin Participación Ciudadana" 2024-08-22 is 20 días hábiles after 2024-07-24; the notice itself is not in the document index. The last electronic observations came in on 2024-08-22 between 22:51 and 23:37; the five dated 2024-09-02 have no electronic signature and were uploaded within 40 seconds, so they look like paper observations digitized later |
| 2024-07-30 | DIA sent to PAC; 2024-10-01 "Anexo Participación Ciudadana" to the proponent. That PAC was **opened** is inferred from these two documents |
| 2024-07-01, 10-21 | Suspensions extended |
| 2024-11-11 | **Adenda** |
| 2024-11-14 → 12-17 | Pronouncements on the adenda (DGA, SEREMI MA, SEREMI Salud, CONAF, CMN, Pudahuel still with observations) |
| 2024-12-16 | **ICSARA complementario** (No. 202413103678) |
| 2025-01-06, 02-14 | Suspensions extended |
| 2025-02-13 | Comité Técnico |
| 2025-03-18 | **Adenda complementaria** |
| 2025-03-19 | Deadline extended (Res. 202513001108) |
| 2025-04-01 → 04-07 | Pronouncements: all "conforme" except Pudahuel |
| 2025-04-10 | **ICE** |
| 2025-04-30 | **RCA 202513001172: approved** |

No administrative appeals tab is shown for this project.

### ST5 in numbers (official, e-SEIA Plazos view and document index, read 2026-12-05)

**The clock.** Presentación 2024-04-18, Fin Participación Ciudadana 2024-08-22, Plazo
Evaluación 2025-04-21; 368 días transcurridos in total, 78 legales.

| Period | Días hábiles | Días inhábiles | Share of the 368 days |
|---|---|---|---|
| Evaluation | 78 | 37 | 21.2% + 10.05% |
| Suspension (waiting for the titular's answers) | 171 | 82 | 46.47% + 22.28% |

So **253 of 368 calendar days (69%) were suspension**; the titular asked four times to
extend it (letters and resolutions 2024-07-01, 2024-10-21, 2025-01-03/06 and 2025-02-13/14,
index rows 61-62, 69-70, 92-93, 98-99). The view itself calls these deadlines "solamente referenciales".

**Coordination signals in the index:**
- The SEA sent "Oficio Reitera Solicitud de Pronunciamiento" three times: to 10 bodies
  (2024-05-14), 9 (2024-11-26) and 5 (2025-04-02).
- Round 1 answers: about 14 "con observaciones", 3 "conforme", 2 "no participación".
- Late answers: the CMN (2024-06-07) and the GORE (2024-06-13) pronounced after the ICSARA
  (2024-06-03); the SEREMI de Vivienda y Urbanismo pronounced "con observaciones a la DIA" on
  2024-11-22, during the Adenda round. The DGA sent two pronouncements on the adenda the same
  morning (2024-12-02).
- Pudahuel stayed "con observaciones" after the adenda complementaria (2025-04-04); the RCA
  approved the project.

**PAC:** 16 start requests from natural persons (2024-05-28 to 06-14), the resolution opening
PAC (2024-07-05), a PAC strategy (07-23), about 10 citizen observations (08-03 to 09-02) and
the Informe final PAC (2024-09-06).

**The two ICSARAs** (structure in [expediente-anatomy.md](expediente-anatomy.md)):

| | ICSARA (2024-06-03) | ICSARA complementario (2024-12-16) |
|---|---|---|
| Document | [PDF, 54 pp](https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf) | [PDF, 25 pp](https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797) |
| Observations | 125, numbered consecutively | 46, numbered `N.M` per chapter: 21 follow up a round-1 observation, 20 are PAC threads (chapter 10), 5 are new. Item 5.1 embeds a template whose headings (5.2-5.13) are not items |
| Links to earlier rounds | — | 7 "se reitera"; about 39 references to earlier observations or answers |
| Agency named in the text | Inconsistently: about 25 mentions in 125 observations (Pudahuel about 12; GORE and CMN 3 each; others 1-2); a mention is not always the source. Attribution from the agencies' letters: [gold-st5-attribution.md](gold-st5-attribution.md) | 3 mentions in 46 (SEREMI MA, DGA, CMN, 1 each) |

The observation and item counts were checked item by item while building the gold files (see [gold-st5-icsara1.md](gold-st5-icsara1.md)); the other counts come from a regex over `pdftotext` output, so treat them as approximate.

## 3. Data Center EDCSCL11 (id_expediente 2152236746)

DIA, San Bernardo, USD 250 M, typology ñ3, proponent EdgeConneX Chile IV SpA. 34 diesel
generators, 538,537 kg of diesel, 25,119 m² built. Folio 2021-13-113; 40 documents.

| Date | Event (document) |
|---|---|
| 2021-07-19 | DIA filed |
| 2021-07-23 | Admitted (Res. 534/2021) |
| 2021-07-26 | "Solicitud especial de pronunciamiento" |
| 2021-07-26 → 09-09 | Pronouncements: mostly "con observaciones" (SEREMI Energía, Salud, MA, MOP, MTT, MINVU, SISS, DGA, CMN, San Bernardo) |
| 2021-08-16 | PAC requested by a group of natural persons (no resolution on it in the file) |
| 2021-09-03 | **ICSARA** (No. 202113103264) |
| 2021-10-01 | Proponent asks to withdraw |
| 2021-10-04 | **Desistimiento** (Res. 20211300197) |

Why it was withdrawn: **not in docs** (the letter was not read).

## Where the documents are

The raw documents of the three expedientes are in the private submodule `data/seia`
(ADR-0014; access through the repo owner). As of 2026-12-05 it holds 267 of their 278 rows,
192 of the 193 ground-truth rows: every signed e-SEIA document as HTML plus signed XML, the
direct files, the adenda attachments, ST5's DIA chapters, and the Tribunal ruling. Missing:
Cerrillos Res. Ex. 0641 (e-SEIA cannot serve it), ten minor notices, and the DIAs' annex
attachments (about 1.1 GB, held back for the LFS quota). How they were obtained, and how to
repeat it: `data/seia/README.md`. In short, `seia.sea.gob.cl` refuses scripts, but
`infofirma.sea.gob.cl` serves every signed document by its `docId` to an honestly
identified script.

## How to use them

Each document type is a gold label for one task:

| Task our system does | Input | Gold label in the file |
|---|---|---|
| Must it enter, and by which letter? | Project description | Typology (b1, ñ3) and "Razón de ingreso" |
| What will the authorities ask? | DIA | Each body's pronouncement and the **ICSARA**; then the ICSARA complementario against the adenda |
| Is the answer enough? | Adenda | Pronouncements on the adenda ("conforme" vs "con observaciones") |
| Which permits apply? | DIA | The PAS list on the ficha (case 2: 140, 142, 161) |
| What will be decided, with which conditions? | Whole file | ICE recommendation and RCA |
| How long will it take? | Filing date | Días legales and the dated timeline above |
| Will PAC open? | DIA + requests | Case 1 refused, case 2 opened |
| What can go wrong afterwards? | RCA | Case 1: invalidación, Tribunal Ambiental (art. 17 N° 8, a route closed for RCAs since 2026-11-01), renuncia |

The whole population for comparison: an e-SEIA search for "Data Center" returns 26 projects,
all DIAs: 18 approved, 6 withdrawn, 1 not admitted, 1 RCA renounced (Cerrillos).

**Gap:** none of the three DIAs is an EIA or has consulta indígena; case 4 (Kimal - Lo
Aguirre, 2026-12-05) covers both. Whether its recurso de reclamación went to the Comité de
Ministros is **not verified**.
