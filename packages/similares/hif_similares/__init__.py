"""Similar SEIA projects: matching, unified timelines, problem catalogues and cited predictions.

Runtime reads only the committed artifacts under ``hif_similares/data``; it never touches the
private data submodule and never parses a PDF (ADR-0014). The artifacts are rebuilt offline
with ``make expediente-pack``.
"""
