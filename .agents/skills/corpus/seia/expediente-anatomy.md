# Anatomy of an e-SEIA expediente: document index, Plazos, PAC tab, ICSARA
- Sources: https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf (ICSARA), https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797 (ICSARA complementario), https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2161802019 (DIA form), https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=2024/04/11/9b0b-9401-4843-b194-9a297aa4f986 (DIA form XML)
- Last verified: 2026-12-06
- Confidence: second-hand

What an expediente looks like from the inside, read in a browser on 2026-12-05 from the
Datacenter ST5 file (DIA, id_expediente 2161802015) and its two ICSARAs, downloaded as PDFs.
One case only: other files may differ in detail. What e-SEIA shows (columns, document
types, URLs, the Plazos fields) is **official**; counts come from a regex over `pdftotext`
output and are approximate; lines marked *(our inference, ST5 only)* or *(recommendation)* are
the team's reading of one case, so the file is **second-hand**. The case's timeline and numbers are in
[benchmark-cases.md](benchmark-cases.md).

## Traps first

- **Personal data everywhere.** The index lists PAC requesters and observers by full name;
  ICSARAs carry the evaluator's name, e-mail and phone, the titular's legal representative and
  the signer. Never copy any of it into the repo, fixtures or logs (`systems-and-data.md`).
- **In ST5's ICSARAs, observations mostly do not say which agency raised it** *(our inference,
  ST5 only)*. The SEA consolidates and writes in its own voice ("Se solicita al Titular...").
  *(Recommendation)* To attribute an observation, match it against the agencies'
  pronouncement oficios in the same index.
- **Documents open blank in a browser but download fine.** The links on the index return
  `application/pdf`; `curl` with a browser user agent got HTTP 200 for both ICSARAs. Opening the
  `firma.sea.gob.cl` link in Chrome showed an empty page.
- **The index loads only after "Buscar"**, and the keyword filter did not find the ICSARA by
  "ICSARA": the row's link is labelled "Documento digital". Read the table, not the search.
- **Deadlines on the Plazos view are "solamente referenciales"** (the page says so); the legal
  count is in días hábiles (`procedure.md`).

## The document index is an event log

Tab "Expediente de Evaluación de Impacto Ambiental". One row per document, oldest first
(ST5: 116 rows). Columns:

| Column | Content |
|---|---|
| Nº | Row number |
| (official number) | Resolution or oficio number when the document has one, e.g. `202413103279`; empty for letters and notifications |
| Folio | `<year>-<region>-<n>-<row>`, e.g. `2024-13-105-40` |
| Documento | Document type as a link (some titles carry an "e-signed" or "has annexes" icon) |
| Remitido por | Sender: the titular, the SEA office, an agency, or a natural person |
| Destinado A | Recipient, or "N destinatarios" (a list behind the link), or "Según distribución" |
| Fecha de Generación / Of. Partes | Timestamp to the second |
| Acciones | Download, annexes, recipients |

Document types seen in ST5, by phase:

| Phase | Types |
|---|---|
| Filing and admission | Carta de envío texto radiodifusión · Declaración de impacto ambiental (DIA) · Resolución de Admisibilidad · Notificación de documento |
| Request to agencies | Oficio solicitud de evaluación DIA (to 22 bodies) · Solicitud de evaluación de DIA a gobierno regional · ... a municipalidad · Oficio de distribución para municipalidades |
| Publicity | Carta de visación del texto para difusión · Registro de publicación en Diario Oficial · ... en diario de circulación nacional o regional · Acreditación aviso radial |
| Agency answers | Oficio pronunciamiento {conforme / con observaciones} {sobre DIA / a la DIA / sobre adenda} · Oficio no participación en la evaluación · Oficio pronunciamiento Gobierno Regional |
| SEA follow-up | **Oficio Reitera Solicitud de Pronunciamiento** (a reminder to late agencies) |
| Field visit | Invitación a terreno (titular only / all) · Acta de terreno · Visación de acta de terreno |
| Rounds | ICSARA · Resolución de rectificación de documento DIA · Adenda · Solicitud de evaluación de Adenda · ICSARA complementario · Adenda complementaria · Solicitud de Evaluación de Adenda Complementaria |
| Clock | Carta solicitud de extensión de suspensión de plazo · Resolución de Extensión de la Suspensión de Plazo · Resolución de ampliación de plazo |
| PAC | Solicitud de inicio de PAC persona natural · Resolución que Resuelve Solicitud de Inicio de PAC · Oficio de envío de DIA a PAC · Anexo Participación Ciudadana |
| Decision | Invitación a Reunión Comité Técnico · Registro acta de Comité Técnico · Lista de Asistencia · ICE · RCA · Registro de Acta Comisión de Evaluación |

Every state change of the procedure appears as a dated row with sender and recipient, so the
index can be parsed into a timeline. The DIA's own document page (`documento.php`, which redirects to
`infofirma.sea.gob.cl/DocumentosSEA/MostrarDocumento?docId=...`) has a **"Descargar XML"** link:
for ST5 it returned a 40 KB `text/xml` (ISO-8859-1) with the DIA form's fields on 2026-12-05.
**Not verified:** whether an XML export of the index itself exists or carries the same rows.

## The Plazos view

Button "Plazos" on the ficha (`newPlazos.php?modo=ficha&id_expediente=<id>`).

- **Plazos del proceso:** dates of Presentación, Fin Participación Ciudadana and Plazo
  Evaluación; Días transcurridos Totales and Legales.
- **Distribución de uso del tiempo:** for the Evaluation period and the Suspension period, the
  number and percentage of días hábiles and inhábiles.
- **A month-by-month calendar** with a legend: presentation date, today, evaluation deadline,
  closing date, suspension days, PAC period.

## The PAC tab

Button "Participación Ciudadana" on the expediente tab: a separate document table with the
same columns. In ST5: publications, PAC start requests from natural persons, the resolution
opening PAC, "Estrategia PAC", citizen observations (some marked "CU", others without a
sender organisation), a "Resuelve lo que indica" resolution and the "Informe final PAC".

## The ICSARA

**Template:** title "Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o
Ampliaciones a la Declaración de Impacto Ambiental del Proyecto ...", titular and
representative, the answer deadline (left as a placeholder in the first ST5 ICSARA; a date in
the second), the right to ask for more time in writing, an SEA contact, then the observations.
Each page carries an e-signature block; a footer gives a `validador.sea.gob.cl/validar/<id>`
link to check signatures.

**Observations are grouped by DIA chapter.** ST5, first ICSARA:

| # | Chapter |
|---|---|
| 1 | Descripción de proyecto |
| 2 | Normativa Ambiental Aplicable |
| 3 | Permisos Ambientales Sectoriales |
| 4 | Antecedentes que justifiquen la inexistencia de efectos, características o circunstancias (art. 11) |
| 5 | Plan de prevención de contingencias y de emergencias |
| 6 | Ficha resumen para cada fase del proyecto |
| 7 | Relación con los planes de desarrollo comunal |
| 8 | Relación con las políticas, planes y programas de desarrollo regional |
| 9 | Compatibilidad territorial del proyecto |
| 10 | Compromisos Voluntarios |
| 11 | Otras consideraciones relacionadas con el proceso de evaluación |

The complementary ICSARA uses the same chapters, adds **Participación Ciudadana**, and adds
"Relación con las políticas y planes evaluados estratégicamente".

**Numbering:** round 1 numbers observations consecutively across chapters (1 to about 125
in ST5), with lettered sub-items. Round 2 numbers them per chapter as `N.M` (e.g. `10.7`).

**What an observation looks like.** It cites the DIA's chapter, section, table or annex and
asks to rectify, clarify or extend. ST5 round 1 includes: internal contradictions (two
different useful lives; "built in stages" in one section and "not developed in stages" in
another, citing RSEIA art. 14 on splitting projects; a malformed surface figure), missing
content (water balance, water use of green areas, impermeable surface, the minimal act that
starts execution under RSEIA art. 16), points from the field visit, plan-compatibility
questions, and requests to add or change voluntary commitments (CAV).

**Round 2 links back to round 1.** Observations "complement", "reformulate" or **"reiterate"**
("Se reitera la observación ...") earlier ones. The PAC chapter threads citizen observations:
"complementar la respuesta N del Informe de Anexo PAC de la Adenda", and it states that each
answer to a citizen must be self-contained.

## Downloading documents

| Link pattern | Seen for | Behaviour (2026-12-05) |
|---|---|---|
| `https://seia.sea.gob.cl/archivos/<yyyy>/<mm>/<dd>/<name>.pdf` | ICSARA (round 1) | PDF, 54 pages; `curl` with a browser user agent: HTTP 200 |
| `https://firma.sea.gob.cl/publicaciones/<yyyy>/<mm>/<dd>/<ts>_<id>` | ICSARA complementario | PDF, 25 pages; `curl`: HTTP 200; blank in Chrome |
| `https://seia.sea.gob.cl/documentos/documento.php?idDocumento=<id>` | DIA, notifications | HTML page; the DIA redirects to `infofirma.sea.gob.cl/DocumentosSEA/MostrarDocumento?docId=<yyyy/mm/dd/uuid>` and renders the DIA form with one link per chapter PDF and per annex ZIP |
| `https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=<yyyy/mm/dd/uuid>` | DIA form ("Descargar XML") | `text/xml`, 40 KB for ST5; `curl`: HTTP 200 |
| `https://seia.sea.gob.cl/archivos/<yyyy>/<mm>/<dd>/<name>.pdf` or `.zip` | DIA chapters and annexes | ST5: 10 chapter PDFs about 36 MB in all; one annex ZIP alone is 162 MB (header request only) |

The PDFs are text PDFs (`pdftotext -layout` works; a few drawing errors are harmless).
Downloaded copies stay out of the public repo; store them in the private data submodule
(ADR-0014).

## Extracting text from the chapter PDFs (measured 2026-12-06, HIF-36)

Verified by running `scripts/dia_text_extract.py` on ST5's filed DIA (the ten PDFs of
document row 002 in the private corpus):

- **The DIA is filed as one PDF per chapter**, not one file: 8 chapter PDFs plus the
  "inicio de ejecución" letter and the annex index — 488 pages, about 36 MB in all.
- **Size once extracted:** ~1.45 M characters, ~148 k words, i.e. roughly 200k-360k
  tokens depending on the estimator — more than a 128k-token context window, so
  extraction must be per chapter/section, never the whole DIA at once.
- **`pdftotext -layout` extracts all 488 pages in ~1.7 s** on a laptop; every page of
  the DIA body carries an embedded text layer (zero scan-only pages).
- **Headings are numbered** `x.y` / `x.y.z` inside each chapter, so regex splitting
  works — but each heading also appears in the chapter's table of contents (dot
  leaders, sometimes wrapped across two lines) and chapter 10 numbers with a trailing
  dot (`10.1.`). Chapter 3 uses unnumbered uppercase headings, so numbering-based
  splitting degrades there to one block. Known limitation of the keep-last-occurrence
  rule: a numbered non-heading line later in the body (a table row or list item like
  `1.2 Capacidad de diseño`) overwrites the real heading and splits the section at
  the wrong place — check output against section counts when a chapter matters.
  Annexes ship as ZIPs (ST5: one annex ZIP is
  162 MB) and were not downloaded; they are the most likely source of scanned pages.
- **Scans happen in filings, not in the DIA body:** the invalidation filing of case
  2143763121 (57 pp) has one fully image-only page; `pdftotext` returns it empty and
  `tesseract -l spa` (tessdata_fast, 2.3 MB download) OCRs it cleanly in seconds at
  200 dpi. `tesseract` ships without Spanish data on a stock install: `spa` must be
  added first.
