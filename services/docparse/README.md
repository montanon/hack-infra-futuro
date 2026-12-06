# docparse

A standalone service that turns a document's bytes into text by page, with
[docling](https://docling-project.github.io/docling/) and Tesseract (`spa`, `eng`). Why it is built this way:
[ADR-0032](../../docs/adr/0032-parse-documents-with-docling-in-a-standalone-service.md).

It is its own uv project, with its own `uv.lock` and image, outside the root workspace, so torch and the models
never reach the platform API or the root CI jobs.

## Run it

```bash
# Image (models baked in, runs offline):
docker build -t hif-docparse services/docparse
docker run --rm -p 8090:8090 hif-docparse
curl --data-binary @some.pdf http://localhost:8090/parse | jq '.pages[0].text'

# Locally (needs Tesseract with spa: brew install tesseract tesseract-lang):
cd services/docparse
uv sync --extra engine
uv run docling-tools models download layout tableformer -o models   # once, about 670 MB
DOCPARSE_ARTIFACTS_PATH=models HF_HUB_OFFLINE=1 uv run python -m hif_docparse serve
DOCPARSE_ARTIFACTS_PATH=models HF_HUB_OFFLINE=1 uv run python -m hif_docparse parse some.pdf  # one file, no server
```

`models/` is git-ignored.

Production: ECS service `docparse` (`infra/docparse.tf`), image built by `scripts/deploy.sh`; import and parse
procedure in [infra/README.md](../../infra/README.md#documents-import-and-parse-hif-244).

## API

| Endpoint | What |
|---|---|
| `POST /parse` | The file as the raw body. Query: `first_page` (default 1) and `max_pages` (up to the setting) select a window, so a huge PDF can be parsed in parts; `include_document` adds the lossless DoclingDocument. Optional header `X-Content-SHA256` is checked against the body. Returns a `ParseResult` |
| `POST /unpack` | An archive (ZIP, RAR, 7z) as the raw body. Returns a stored ZIP: `manifest.json` first (every entry: normalized path, bytes, sha256, media type, `parseable`, `included`, `skipped_reason`; plus `source`, `docparse_output`, `config_sha256`, `complete`), then `members/<sha256>` for each member `/parse` supports. Nested archives are unpacked to depth 3. 413 past 2 GiB expanded or 5,000 entries; 400 `encrypted` or `unparseable`; 415 for anything that is not an archive; 503 while another unpack runs (ADR-0034) |
| `GET /health` | Liveness. 503 only when the engine cannot start at all |
| `GET /ready` | 200 once the models are loaded and warm |
| `GET /version` | The engine fingerprint and config hash |

A failure is never an empty 200. Every error body is `{"error": code, "detail": text}`:

| Status | `error` | Retry? |
|---|---|---|
| 400 | `empty`, `unparseable` (damaged), `encrypted`, `page_out_of_range`, `sha256_mismatch`, `client_disconnected` | no |
| 408 | `upload_timeout`: the body arrived slower than `UPLOAD_TIMEOUT_S` | yes |
| 413 | `too_large` | no |
| 415 | `unsupported_format` (archives on `/parse`: use `/unpack`; XML other than a signed e-SEIA act or KML; plain text; legacy or password-protected Office) | no |
| 500 | `internal` | once |
| 502 | `engine_died`: the engine was restarted | once |
| 503 | `starting`, `busy`, `engine_failed`, with `Retry-After` | yes, after the delay |
| 504 | `timeout`: the engine was restarted | once, maybe with a lower `max_pages` |
| 507 | `memory` | no |

Each page carries `text`, `markdown`, `ocr` (some of its text came from OCR) and `ocr_confidence` (the mean, 0-1, or
`null`). `page_count` is the whole file's, whatever window was parsed; `truncated` says pages follow the window.
`engine.docparse_output` is a revision bumped whenever docparse's own code changes what a parse returns for the same
input, so a client keying parses on the engine fingerprint re-parses after such a change.
Formats: PDF, images (PNG, JPEG, TIFF, WEBP), DOCX, XLSX, PPTX, HTML, signed e-SEIA XML acts, KML and KMZ, all
detected from the bytes. A signed act keeps only the act: nothing from its signature envelope (signers, issuer,
attributes, signature) reaches the output; its own text is kept as published. KML and KMZ give names,
descriptions and data fields, never coordinates. These three come out as one page. XML is read with `defusedxml`
(no DTD, no entities).

A paragraph that runs across a page break is split, so each page carries only its own words. Blank pages
are kept, with empty text.

A `ParseResult` is identified by `(source.sha256, engine, config_sha256)`. Store it; do not expect byte-identical
text from another machine or engine version.

## Settings

Environment variables with the `DOCPARSE_` prefix (`hif_docparse/settings.py`):

| Variable | Default |
|---|---|
| `MAX_BYTES` | 200 MiB (the largest e-SEIA file seen is 162 MB) |
| `MAX_PAGES` | 500 (longer PDFs are cut and flagged `truncated`) |
| `TIMEOUT_S` | 900 |
| `MAX_WAITING` | 4 (requests admitted besides the running one, uploads included) |
| `UPLOAD_TIMEOUT_S` | 120 |
| `WORK_DIR` | the system temp directory (uploads and each engine process's scratch) |
| `OCR_LANGS` | `["spa","eng"]` |
| `OSD_MIN_CONFIDENCE` | 2.0 |
| `TABLE_STRUCTURE` | true |
| `NUM_THREADS` | 4 |
| `ARTIFACTS_PATH` | the models directory |

## Privacy

Logs carry the sha256, the media type, the page counts and the timings, never text or file names. The service
never receives a file name. Error details are the service's own words or an exception's class name.

## Tests

```bash
uv run pytest                      # the server, the child process and the guard, on a scripted engine (CI)
DOCPARSE_ARTIFACTS_PATH=models HF_HUB_OFFLINE=1 uv run pytest -m docling   # the real engine
```
