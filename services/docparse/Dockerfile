# docparse image (ADR-0032). Build context is this directory: docker build -t hif-docparse services/docparse
# CPU only, linux/arm64 or amd64. The models are baked in; the container never downloads anything at run time.
FROM python:3.12-slim

# The user first, so no later layer needs a recursive chown (which would copy every model file into a new layer).
RUN useradd --system --uid 10001 --create-home app

# Tesseract with Spanish, English and orientation data (docling runs `-l osd` on every OCR region).
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-spa tesseract-ocr-eng tesseract-ocr-osd libarchive-tools \
    libglib2.0-0 \
 && apt-get clean && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.11.17 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/app/.venv PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra engine
ENV PATH="/app/.venv/bin:$PATH"

# The layout model and TableFormer, pinned by the docling version in uv.lock. Readable by the app user.
ENV DOCPARSE_ARTIFACTS_PATH=/opt/docling-models
RUN docling-tools models download layout tableformer -o "$DOCPARSE_ARTIFACTS_PATH" \
 && chmod -R a+rX "$DOCPARSE_ARTIFACTS_PATH"

COPY hif_docparse hif_docparse
ENV HF_HUB_OFFLINE=1 \
    DOCPARSE_HOST=0.0.0.0 \
    DOCPARSE_PORT=8090
USER app
EXPOSE 8090
HEALTHCHECK --interval=15s --timeout=5s --start-period=300s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8090/health', timeout=4)"
CMD ["python", "-m", "hif_docparse", "serve"]
