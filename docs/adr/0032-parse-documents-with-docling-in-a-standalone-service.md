# 0032. Parse documents with docling, in a standalone service with its own lock and image
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-107 (under HIF-104)

- Accepted 2026-12-06 (HIF-186): implemented in `services/docparse/`.
## Context
The platform, the checker and the ICSARA miner (HIF-85) need the text of e-SEIA documents, by page.
HIF-104 planned `pdftotext -layout` plus `tesseract -l spa`, the tools the corpus gold sets were built
with. Facts that shaped this decision:

- **OCR is the normal case.** Of 544 readable PDFs in `data/seia`, 266 have under 200 characters in
  their first three pages. The longest has 1,676 pages. The files also include HTML acts, Office files
  and archives, and many e-SEIA links have no file extension (measured 2026-12-06).
- **docling** 2.156.0 (2 Dec 2026, MIT) adds layout detection, reading order, tables (TableFormer) and
  Tesseract OCR, for PDF, images, DOCX, XLSX, PPTX and HTML. It needs torch, about 670 MB of models and
  seconds to minutes of CPU per document
  ([installation](https://docling-project.github.io/docling/getting_started/installation/),
  [OCR](https://docling-project.github.io/docling/concepts/OCR/), read 2026-12-06).
- **The API task is small.** It runs with 256 CPU units and 512 MiB (`infra/variables.tf`). Its image
  installs only the uv workspace, and four CI jobs run `uv sync --locked` on the root lock.
- **docling's OCR can turn pages upside down.** It runs Tesseract's orientation detection on every
  region it OCRs and rotates by the result whatever its confidence. On a sparse synthetic page,
  Tesseract reported 180° at confidence 0.36. On a dense page it reported 0° at 8.67 (measured).
- **A team member's other project already runs a sidecar of the same shape** in production: a parse
  process that holds the models and is killed and restarted on a timeout or crash, one heavy slot,
  503 with `Retry-After` when busy, and models baked into the image.
- The infrastructure for a new service (compose, ECS, S3) waits on the infra owner's and the payer's
  approval (HIF-104).

## Decision
We will parse documents with **docling**, in a **standalone HTTP service**, `services/docparse/`.

1. **Its own uv project, lock and image**, outside the workspace. torch and the models never reach the
   root lock, the API image or the existing CI jobs.
2. **Contract.** `POST /parse` takes the file's bytes. The type is detected from the bytes, never from a
   name. The response is a versioned `ParseResult`: source sha256, media type, engine fingerprint,
   config sha256, and text plus markdown per page. A failure is never an empty 200: 400, 413 and 415
   are final; 503 with `Retry-After`, 504 and 502 may succeed later.
3. **Isolation.** The engine lives in one spawned child process that keeps the models loaded. A timeout
   or a crash kills the child's process group, Tesseract included, and starts a new one; the server
   survives. One heavy parse runs at a time.
4. **OCR.** Tesseract `spa+eng` through docling's CLI integration, behind `tesseract-osd-guard`. The
   guard reports 0° when orientation confidence is below 2.0, so sparse pages stay upright and confident
   rotations stand.
5. **Identity, not byte equality.** A parse is identified by `(source sha256, engine fingerprint,
   config sha256)`. The text is stable on one image but can differ across machines, model files or
   Tesseract data. Store it once; do not re-derive it.
6. **Offline at run time.** The models are downloaded when the image is built (`HF_HUB_OFFLINE=1`).

## Alternatives considered
- **`pdftotext` and `tesseract` directly** (HIF-104's plan): light and fast, and the gold sets were built
  on it. But it gives no layout, no tables, no reading order and no Office or HTML support. It stays the
  baseline to compare against before HIF-85 switches parsers.
- **docling as a library inside the platform API**: one process, but torch would enter the API image and
  the root lock. One bad PDF could take the API down, and 512 MiB cannot hold the models.
- **`docling-serve`**: an official container with an HTTP API. It does not give us our result contract,
  our status codes, process isolation per parse or the OSD guard.
- **A child process per document**: the strongest isolation, but it reloads the models (tens of seconds)
  for every file.
- **RapidOCR or EasyOCR**: RapidOCR's default models are Chinese and English, and EasyOCR is slow on CPU.
  Tesseract has maintained Spanish data and matches the gold-set pipeline.

## Consequences
- **Easier:** any consumer (the platform, HIF-85, the benchmark) gets text by page over HTTP, or through
  `python -m hif_docparse parse FILE` without a server. Swapping or upgrading the engine touches one
  module (`docling_engine.py`) and one lock.
- **Harder:**
  - The image is large: torch, about 670 MB of models, and Tesseract.
  - It needs its own deploy target (compose service, ECS task), which waits on infra approval (HIF-104).
  - docling upgrades can change the text, which shows up in the engine fingerprint.
- **Fits ADR-0025 and ADR-0027:**
  - The similarity runtime still never parses a PDF (ADR-0025).
  - docparse is called offline: by the artifact builders (HIF-85) and by the HIF-104 storage worker.
  - The worker keeps the bytes in object storage and the parsed text in Postgres (ADR-0027).
- **Watch:**
  - One call parses at most `max_pages` (500) pages and flags `truncated`; a client walks a longer PDF in
    windows (`first_page`), as the HIF-104 worker does.
  - Signed e-SEIA acts, KML and KMZ are read as one page each (HIF-152), with nothing from an act's signature
    envelope; archives are rejected with 415 until HIF-153.
  - Tesseract on some sparse pages may still misread; the threshold is a setting
    (`DOCPARSE_OSD_MIN_CONFIDENCE`).
- **Enforced by:**
  - `.github/workflows/docparse.yml` runs lint, types and the model-free tests on every change under
    `services/docparse/`.
  - `tests/test_docling_engine.py` runs the real engine where the models are present.
