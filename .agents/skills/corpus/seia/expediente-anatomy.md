# Anatomy of an e-SEIA expediente: endpoints, document index, UA policy, ICSARA
- Sources: https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/expediente/xhr_expediente2.php?id_expediente=2161802015, https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2161802015, https://seia.sea.gob.cl/archivos/2024/06/03/a3c_1717472866_DFE4ECFC-ED94-4467-BB66-5E396EEE24D2.pdf (ICSARA), https://firma.sea.gob.cl/publicaciones/2024/12/17/1734398125_2163899797 (ICSARA complementario), https://seia.sea.gob.cl/documentos/documento.php?idDocumento=2161802019 (DIA form), https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=2024/04/11/9b0b-9401-4843-b194-9a297aa4f986 (DIA form XML); endpoint, UA and validation facts: direct experiments of the extraction spike, 2026-12-06 (private repo seia-benchmark-data, `scripts/manifest.py`, `scripts/manifest_browser.py`)
- Last verified: 2026-12-06
- Confidence: second-hand

What an expediente looks like from the inside, read in a browser on 2026-12-05/06 from the
Datacenter ST5 file (DIA, id_expediente 2161802015) and five more benchmark files, plus the
extraction spike's direct experiments of 2026-12-06. What e-SEIA shows (endpoints, columns,
document types, URLs, the Plazos fields) and the UA behaviour are **verified by direct
experiment**; ICSARA counts come from a regex over `pdftotext` output and are approximate;
lines marked *(our inference, ST5 only)* or *(recommendation)* are the team's reading of one
case, so the file is **second-hand**. The case timeline and numbers: [benchmark-cases.md](benchmark-cases.md).

## Traps first

- **Names everywhere.** The index lists PAC requesters and observers by full name;
  ICSARAs carry the evaluator's name, e-mail and phone, the titular's legal representative and
  the signer. All public.
- **Never disguise a script as a browser.** e-SEIA answers HTTP 500 to honest script
  user-agents (see below); getting 200 by sending a browser UA from `curl` is a disguise and
  is not done (team decision 2026-12-06). Extraction uses a real browser, as itself.
- **In ST5's ICSARAs, observations mostly do not say which agency raised it** *(our inference,
  ST5 only)*. The SEA consolidates and writes in its own voice ("Se solicita al Titular...").
  *(Recommendation)* To attribute an observation, match it against the agencies'
  pronouncement oficios in the same index.
- **The index loads only after "Buscar"**, and the keyword filter did not find the ICSARA by
  "ICSARA": the row's link is labelled "Documento digital". Read the table, not the search.
- **Deadlines on the Plazos view are "solamente referenciales"** (the page says so); the legal
  count is in días hábiles (`procedure.md`).

## How e-SEIA serves an expediente (verified by direct experiment, 2026-12-06)

The document tables are **server-rendered HTML: no JavaScript execution is needed** to read
them.

- **Ficha shell:** `/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=<id>` —
  a shell; the evaluation table is the iframe it loads.
- **Evaluation table:** `/expediente/xhr_expediente2.php?id_expediente=<id>` — a plain
  `<table id='tbldocumentos'>` with every row.
- **Appeals (recursos):** the shell links a tab
  `/expediente/expedientesRecursos.php?modo=ficha&id_expediente=<id>` only when the expediente
  has recursos. That tab loads `/recursos/xhr_principal.php?modo=ficha&id_expediente=<id>`,
  which lists each appeal as its own expediente id; each appeal's table is
  `/expediente/xhr_documentos.php?id_expediente=<appeal id>&volver=1`.

**Row anatomy** (one row per document, oldest first): Nº; numero oficial (resolution or oficio
number when it has one, e.g. `202413103279`; empty for letters); folio `<year>-<region>-<n>-<row>`
(e.g. `2024-13-105-40`); document type as a link; sender (`Remitido por`); recipient
(`Destinado A`, or "N destinatarios" / "Según distribución"); timestamp to the second
(`Fecha de Generación / Of. Partes`); Acciones. Link types: `documentos/documento.php?idDocumento=<id>`
(document pages), `enviados.php?id_documento=<id>` (attachment lists), and direct files at
`seia.sea.gob.cl/archivos/<yyyy>/<mm>/<dd>/...` or `firma.sea.gob.cl/publicaciones/<yyyy>/<mm>/<dd>/...`.

**Two table templates.** Current expedientes: `<table id='tbldocumentos'>`, 8 columns, the
last one Acciones. 2021-2022 expedientes: `<table class='tabla_datos_linea'>`, 7 columns, no
Acciones column. The first seven columns are in the same order in both.

## UA discrimination and the extraction policy (verified by direct experiment, 2026-12-06)

- Every endpoint above returns **HTTP 500 when the User-Agent honestly names a script**;
  tested with and without browser-like Accept headers — the UA string alone decides.
- **Chromium headless is also rejected**: its genuine UA says `HeadlessChrome`. **Real
  Firefox 159 headless (Playwright) gets HTTP 200 as itself** — no UA disguise anywhere.
- **Policy:** extraction drives a real browser, never a disguised script, and never works
  around a challenge: if the anti-bot challenge (`eval(function(p,a,c,k,e,d)`) ever appears,
  the run stops and reports. Spacing: at least ~1 req/s (`fetch.py`/`manifest.py`); the
  browser driver waits ≥4 s between page loads, does one expediente at a time and requests
  only the page documents (never images/css/js: one server request per page).
- The challenge never appeared during the spike (10 requests, ≥3.5 s apart).

## Hosts and downloading

| Host / path | Serves | To an honest script (verified 2026-12-06) |
|---|---|---|
| `firma.sea.gob.cl/publicaciones/...` | Signed PDFs (ICE, RCA, ICSARA) | HTTP 200 — `fetch.py` downloads these directly |
| `seia.sea.gob.cl/archivos/...` | ICSARA round 1, DIA chapter PDFs and annex ZIPs | HTTP 500 → row falls to the human queue |
| `seia.sea.gob.cl/documentos/documento.php?idDocumento=<id>` | HTML document page; the DIA redirects to `infofirma.sea.gob.cl/DocumentosSEA/MostrarDocumento?docId=...` with one link per chapter PDF and annex ZIP | HTTP 500 → human queue |
| `seia.sea.gob.cl` `enviados.php` | Attachment lists | HTTP 500 → human queue |
| `infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=...` | DIA form XML ("Descargar XML"; 40 KB, ISO-8859-1, for ST5) | HTTP 200 on 2026-12-05 |

The human queue is the `manual.py` walk in the private repo. The PDFs are text PDFs
(`pdftotext -layout` works). Downloaded copies stay out of the public repo; they live in the
private data submodule (ADR-0014). **Not verified:** whether an XML export of the index
itself exists.

## The document index is an event log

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
index parses into a timeline.

## Tier 1: the benchmark's ground truth, and the validation result

Tier 1 rows are the procedural backbone of each benchmark expediente: the **DIA/EIA, the
ICSARAs (and complementarios), the adendas, the agency pronunciamientos, the ICE, the RCA and
resolutions, and the PAC documents** — 193 rows across the six benchmark expedientes; Tier 2
(notifications, publications, invitations) can wait. Validation of the spike (2026-12-06):
the browser extraction reproduced **all 116/116 rows of expediente 2161802015 byte-exact**
against the hand-written manifest; appeal rows reproduce byte-exact too, except the
hand-written annotations in the `## ` group headers (e.g. "(against Resolución de NO Inicio
de PAC)"), which the parser replaces with the appeal's type, filing date and state.

## The Plazos view

Button "Plazos" on the ficha (`newPlazos.php?modo=ficha&id_expediente=<id>`): dates of
Presentación, Fin Participación Ciudadana and Plazo Evaluación; Días transcurridos Totales and
Legales; for the Evaluation and Suspension periods the count and percentage of días hábiles
and inhábiles; and a month-by-month calendar (presentation date, today, evaluation deadline,
closing date, suspension days, PAC period).

## The PAC tab

Button "Participación Ciudadana": a separate document table with the same columns. In ST5:
publications, PAC start requests from natural persons, the resolution opening PAC, "Estrategia
PAC", citizen observations, a "Resuelve lo que indica" resolution and the "Informe final PAC".

## The ICSARA

**Template:** title "Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones y/o
Ampliaciones...", titular and representative, the answer deadline, the right to ask for more
time in writing, an SEA contact, then the observations. Each page carries an e-signature
block; a footer gives a `validador.sea.gob.cl/validar/<id>` link.

**Observations are grouped by DIA chapter** (Descripción de proyecto; Normativa; PAS;
art. 11 antecedentes; Plan de contingencias; Ficha resumen; planes comunales; políticas
regionales; Compatibilidad territorial; Compromisos Voluntarios; Otras consideraciones). The
complementary ICSARA adds Participación Ciudadana and planes evaluados estratégicamente.
**Numbering:** round 1 consecutive across chapters (125 in ST5), lettered sub-items; round 2
per chapter as `N.M`. **Round 2 links back:** observations "complement", "reformulate" or
"reiterate" earlier ones, and the PAC chapter threads citizen observations. The catchability
of each round-1 observation: [gold-st5-icsara1.md](gold-st5-icsara1.md).

## Tools (private repo `seia-benchmark-data`, named not linked — it is private)

- `scripts/manifest.py` — stdlib parser + honest-UA fetcher for the endpoints above; stops
  cleanly on HTTP 500.
- `scripts/manifest_browser.py` — drives real headless Firefox (Playwright) through the same
  pages; the spike's working extractor.
- `scripts/fetch.py` — downloads the files hosts serve to scripts (today: `firma.sea.gob.cl`),
  one request per second.
- `scripts/manual.py` — the human queue (`walk`, `ingest`, `checklist`) for everything else.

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
