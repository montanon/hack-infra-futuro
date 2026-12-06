# 0025. Commit mined expediente artifacts; never parse PDFs at runtime
- Status: Accepted
- Date: 2026-12-06
- Linear: HIF-37

- Accepted 2026-12-06 (HIF-186): implemented in `packages/similares/hif_similares/data/` (`expedientes/`, `problems/`).
## Context

The similares service (HIF-37) answers with the complete, ordered actuaciones of each
similar expediente plus a catalog of mined problems. The raw inputs live in the private
data submodule (ADR-0014): manifest tables copy-pasted or scraped from e-SEIA, and PDF
documents (ICSARAs, oficios, RCAs) downloaded politely. PDF parsing is slow and fragile —
the ST5 ICSARA hides observations 124 and 125 at a smaller indent — and the private
submodule is not present in CI or in every clone. A runtime path that parsed PDFs or read
the submodule would be slow, unreproducible and untestable.

## Decision

We will mine offline and commit the results. A builder (`scripts/expediente_pack`, run via
`make expediente-pack`) converts the private manifests and the team's gold CSVs into JSON
artifacts under `packages/similares/hif_similares/data/` — one `expedientes/<id>.json` and
one `problems/<id>.json` per expediente — and those artifacts are committed to the public
repo. The runtime reader (`hif_similares.expediente.load_expediente`) only reads those JSON
files; it never opens the submodule and never parses a PDF. The artifacts carry no free-text
sender and no recipient: an `emisor_kind` plus an allow-listed agency name only — data
minimisation by design, independent of the personal-data rule change (HIF-69). Every
artifact reports its own coverage: rows without date, senders unclassified, observation
rounds not yet mined (`problems_coverage.not_mined_rows`), so absence of evidence is always
declared rather than silent. A mechanical check (`make check-expediente-data`, in
`make contracts`) validates the committed artifacts against the contract; the builder is a
clean no-op when the private data is absent, so CI and forks regenerate nothing yet pass.

## Alternatives considered

- **Parse PDFs in the request path**: rejected — slow, fragile, untestable, and needs the
  private submodule at runtime.
- **Store artifacts in Postgres**: rejected — the corpus grows offline and per-case; rows in
  a database are invisible to review, unlike committed JSON that a PR diff shows.
- **Commit nothing, regenerate everywhere**: rejected — CI and forks lack the private data;
  the artifacts must exist without it.

## Consequences

Regeneration requires the private submodule (or `SEIA_DATA_DIR` pointing at a copy) and a
human re-running `make expediente-pack` when the corpus grows; the diff of the artifacts is
the review surface for data quality. New expedientes appear in the service only after a
rebuild — deliberate: mining quality is reviewed before it ships. Enforced by
`tests/similares/test_expediente_artifact.py` (contract + privacy + coverage pins) and
`scripts/checks/expediente_data_check.py` in `make contracts`.
