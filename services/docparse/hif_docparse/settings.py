"""Settings from ``DOCPARSE_*`` environment variables. The ones that change a parse's output form its config hash."""

import hashlib
import json

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DOCPARSE_", frozen=True)

    host: str = "127.0.0.1"  # the image sets 0.0.0.0
    port: int = 8090
    engine: str = "hif_docparse.docling_engine:build"  # "module:factory"; tests swap in a scripted engine
    max_bytes: int = 200 * 1024 * 1024  # the largest e-SEIA file seen is 162 MB
    max_pages: int = 500  # longer PDFs are parsed up to here and flagged ``truncated``
    timeout_s: float = 900.0  # wall clock for one parse; then the child process is killed and restarted
    ready_timeout_s: float = 900.0  # loading and warming the models
    max_waiting: int = 4  # requests admitted besides the one running (uploading or queued); more get 503
    upload_timeout_s: float = 120.0  # a client that sends its body slower than this gets 408
    retry_after_s: int = 30
    max_restarts: int = 5  # consecutive failed starts before the service reports itself failed
    ocr_langs: tuple[str, ...] = ("spa", "eng")
    osd_min_confidence: float = 2.0  # below it, Tesseract's orientation guess is ignored (tesseract-osd-guard)
    table_structure: bool = True
    num_threads: int = 4
    work_dir: str = ""  # where each child gets its own scratch directory; empty means the system temp directory
    artifacts_path: str = ""  # prefetched models; empty means docling's own cache (development only)
    unpack_max_total_bytes: int = 2 * 1024**3  # an archive expanding past this is 413 (a zip bomb)
    unpack_max_entries: int = 5000
    unpack_max_depth: int = 3  # archives inside archives are unpacked down to this depth
    unpack_timeout_s: float = 600.0

    def output_config(self) -> dict[str, object]:
        """The settings that change what a parse returns, as opposed to how it runs."""
        return {
            "ocr_langs": list(self.ocr_langs),
            "osd_min_confidence": self.osd_min_confidence,
            "table_structure": self.table_structure,
            "unpack_max_depth": self.unpack_max_depth,
        }

    def config_sha256(self) -> str:
        canonical = json.dumps(self.output_config(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()
